# Copyright (C) 2026 Theo van Oostrum
"""The fake Linear, the `craft` runner, and the CLI test values.

The `craft` CLI tests and the `linear_team.py` tests share them.

The fake keeps teams, workflow states, labels, projects, milestones, issues,
relations, comments, and documents in memory, and answers each GraphQL operation by its
name with a method `op_<Name>`. A test reads what a script sent from the fake.
`tests/conftest.py` registers this module, so its `linear` fixture serves a fake
on a local port, its `board` fixture adds the team of the CLI tests, and its
`craft_checkout` fixture gives a checkout with a craft config.
"""

import json
import os
import re
import subprocess
import threading
from collections.abc import Callable, Generator, Iterator, Mapping
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, override

import pytest

from tests.helpers import ROOT, git, run_python
from tests.transcripts import git_repo

CRAFT_CLI = ROOT / "plugins" / "craft" / "cli" / "craft.py"
# The Linear team, the Linear project, and the base branch of the CLI tests.
CLI_TEAM = "ABC"
CLI_PROJECT = "Abc app"
CLI_BASE = "dev"
# Linear comments per page that the CLI reads.
COMMENT_PAGE = 100
# A craft 2 ticket: its criteria sit one level down, under `## Spec`.
CRAFT_2_TICKET = "## Spec\n\n### Acceptance criteria\n\n1. It works."
# The error of a fake Linear operation whose reply is lost.
LOST_REPLY = "Linear did not answer"
# A ticket body in the ticket format of `craft ticket create` and update.
TICKET_BODY = (
    "## Intent\n\nThe owner sees the version.\n\n"
    "## Acceptance criteria\n\n1. Asking for the version returns it.\n"
)
# When the logs that a test adds to the fake Linear were created.
OLD = "2026-12-01T00:00:00Z"
# The levels of a Decision log entry: those of a decision, and of a merge approval.
HIGH = "confidence high · stakes high"
NO_LEVELS = "confidence n/a · stakes n/a"
CLI_CONFIG = f"""# Craft config

| Key | Value |
|---|---|
| Linear team | `{CLI_TEAM}` |
| Linear project | `{CLI_PROJECT}` |
| GitHub repo | `owner/abc` |
| Base branch | `{CLI_BASE}` |
| Required CI checks | `checks`, `e2e` |
| Stacks | `/` → `python-fastapi`, `web/` → `nextjs` |

## Standing notes

- Run the checks before each push.
- The cloud agents run on Linux.
"""

type Json = dict[str, Any]
type Reply = dict[str, Any]

LINEAR_DEFAULT_STATES = [
    ("Backlog", "backlog"),
    ("Todo", "unstarted"),
    ("In Progress", "started"),
    ("In Review", "started"),
    ("Done", "completed"),
    ("Canceled", "canceled"),
    ("Duplicate", "duplicate"),
]
CRAFT_STATES = {
    "Backlog": "backlog",
    "Todo": "unstarted",
    "Specifying": "started",
    "Ready to build": "started",
    "Building": "started",
    "In Review": "started",
    "Needs human": "started",
    "Done": "completed",
    "Canceled": "canceled",
    "Duplicate": "duplicate",
}
# Linear turns a URL, or a word that looks like a host such as `a.py`, into a
# link when it stores a document.
LINKED = re.compile(
    r"(?<![\[<(/\w.])(https?://[^\s)>\]]+|[\w-]+\.(?:py|md|com)\b)(?![\]>(])"
)
EMPHASIS = re.compile(r"(?<!\w)_([^_\s][^_]*?)_(?!\w)")
UNESCAPED_TICK = re.compile(r"(?<!\\)`")
# Linear's names of the priority numbers.
PRIORITY_LABELS = {0: "No priority", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}
# Linear's complexity rule, in tenths: an object costs 1, a scalar field 0.1, and
# a connection counts its `nodes` `first` times, 50 times when `first` is missing.
OBJECT, SCALAR, DEFAULT_FIRST = 10, 1, 50
# The most complexity that Linear allows in one request.
COMPLEXITY_LIMIT = 10_000
GRAPHQL_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|\$?\w+|[{}():]')

type Field = tuple[str, int | None, list[Any] | None]


def first_argument(parts: Iterator[str], variables: Json) -> int | None:
    """Read an argument list up to its `)`, and return its `first`, if any."""
    level, before, first = 0, ["", ""], None
    for part in parts:
        if part in {"(", "{"}:
            level += 1
        elif part in {")", "}"}:
            if level == 0:
                return first
            level -= 1
        elif level == 0 and before[-2:] == ["first", ":"]:
            value = variables[part[1:]] if part.startswith("$") else part
            first = int(value)
        before.append(part)
    return first


def selection(parts: Iterator[str], variables: Json) -> list[Field]:
    """Read a selection set up to its `}`: each field, its `first`, and its fields."""
    fields: list[Field] = []
    for part in parts:
        if part == "}":
            break
        if part == "(":
            name, _, sub = fields[-1]
            fields[-1] = (name, first_argument(parts, variables), sub)
        elif part == "{":
            name, first, _ = fields[-1]
            fields[-1] = (name, first, selection(parts, variables))
        else:
            fields.append((part, None, None))
    return fields


def cost(fields: list[Field]) -> int:
    """Return the complexity of fields in tenths, by Linear's rule."""
    total = 0
    for _, first, sub in fields:
        if sub is None:
            total += SCALAR
        elif any(name == "nodes" for name, _, _ in sub):
            total += connection_cost(first, sub)
        else:
            total += OBJECT + cost(sub)
    return total


def connection_cost(first: int | None, fields: list[Field]) -> int:
    """Return the complexity of a connection in tenths: its nodes `first` times."""
    nodes = sum(OBJECT + cost(sub or []) for name, _, sub in fields if name == "nodes")
    rest = [field for field in fields if field[0] != "nodes"]
    return (DEFAULT_FIRST if first is None else first) * nodes + cost(rest)


def complexity(query: str, variables: Json) -> int:
    """Return the complexity that Linear's documented rule gives a request."""
    parts = iter(GRAPHQL_TOKEN.findall(query))
    for part in parts:
        if part == "(":
            first_argument(parts, variables)
        elif part == "{":
            return -(-cost(selection(parts, variables)) // 10)
    return 0


class FakeLinear:
    """Linear's data, changed by GraphQL operations by name."""

    def __init__(self, team_limit: int = 5) -> None:
        """Start with no teams."""
        self.team_limit = team_limit
        self.teams: dict[str, Json] = {}
        self.issues: dict[str, Json] = {}
        self.comments: list[Json] = []
        self.documents: list[Json] = []
        self.mutations: list[str] = []
        # The milestone names of each project, by project name.
        self.milestones: dict[str, list[str]] = {}
        # The state of the blocked issue at each relation write.
        self.relation_write_states: list[str] = []
        self.auth: list[str] = []
        self.http_status = 200
        # Linear refuses a request over this complexity; a test can lower it.
        self.complexity_limit = COMPLEXITY_LIMIT
        # The estimated complexity of each request, in order.
        self.complexities: list[int] = []
        # A page of comments after this many comments fails, when it is set.
        self.comments_fail_after: int | None = None
        # The operations that return a Linear error, by name: the message, and
        # whether the operation runs first, as when Linear's reply is lost.
        self.failing: dict[str, tuple[str, bool]] = {}
        self.next_id = 0
        # Each runs after a document write, with the written document.
        self.after_document_write: list[Callable[[Json], None]] = []

    def fail(self, operation: str, message: str, *, after_run: bool = False) -> None:
        """Make a named operation return a Linear error, after it runs if asked."""
        self.failing[operation] = (message, after_run)

    def new_id(self) -> str:
        """Return a fresh id."""
        self.next_id += 1
        return f"id-{self.next_id}"

    def add_team(self, key: str, states: list[tuple[str, str]]) -> Json:
        """Add a team with these states and no labels."""
        team = {
            "id": self.new_id(),
            "key": key,
            "states": [],
            "labels": [],
            "projects": [],
        }
        for position, (name, kind) in enumerate(states):
            team["states"].append(
                {"id": self.new_id(), "name": name, "type": kind, "position": position}
            )
        self.teams[team["id"]] = team
        return team

    def team(self, key: str) -> Json:
        """Return the team with this key."""
        return next(t for t in self.teams.values() if t["key"] == key)

    def state(self, state_id: str) -> Json:
        """Return the state with this id."""
        return next(
            s for t in self.teams.values() for s in t["states"] if s["id"] == state_id
        )

    def add_issue(  # noqa: PLR0913 - one argument per field a test sets.
        self,
        key: str,
        title: str,
        *,
        state: str = "Todo",
        project: str | None = None,
        priority: int = 0,
        blocked_by: tuple[str, ...] = (),
        parent: str | None = None,
        description: str = "",
        labels: tuple[str, ...] = (),
    ) -> Json:
        """Add an issue `<TEAM>-<n>` of an existing team, in the named state."""
        team = self.team(key.split("-", maxsplit=1)[0])
        issue = {
            "id": self.new_id(),
            "identifier": key,
            "title": title,
            "team": team["id"],
            "state": next(s["id"] for s in team["states"] if s["name"] == state),
            "project": project,
            "priority": priority,
            "blocked_by": list(blocked_by),
            "parent": parent,
            "description": description,
            "labels": list(labels),
            "milestone": None,
        }
        self.issues[key] = issue
        return issue

    def issue_by_id(self, issue_id: str) -> Json:
        """Return the issue with this id."""
        return next(i for i in self.issues.values() if i["id"] == issue_id)

    def issue_state(self, key: str) -> str:
        """Return the state name of the issue with this key."""
        return str(self.state(self.issues[key]["state"])["name"])

    def add_document(
        self, title: str, content: str, project: str, created: str
    ) -> Json:
        """Add a document to a project, created at an ISO time."""
        document = {
            "id": self.new_id(),
            "title": title,
            "content": content,
            "project": project,
            "createdAt": created,
        }
        self.documents.append(document)
        return document

    def log(self, title: str) -> str:
        """Return the content of the oldest document with this title."""
        held = sorted(
            (d for d in self.documents if d["title"] == title),
            key=lambda d: d["createdAt"],
        )
        return str(held[0]["content"])

    @staticmethod
    def stored(content: str) -> str:
        """Return content as Linear stores it, with the rewrites seen in real logs.

        `- ` bullets become `* `, URLs and host-like words become links, `_x_`
        becomes `*x*`, and a line with an odd number of backticks gets them
        escaped. A second store changes nothing more.
        """
        lines = []
        for line in content.split("\n"):
            text = re.sub(r"^(\s*)- ", r"\1* ", line)
            text = LINKED.sub(
                lambda m: f"[{m[1]}](<{m[1] if '://' in m[1] else 'http://' + m[1]}>)",
                text,
            )
            text = EMPHASIS.sub(r"*\1*", text)
            if len(UNESCAPED_TICK.findall(text)) % 2:
                text = UNESCAPED_TICK.sub(r"\`", text)
            lines.append(text)
        return "\n".join(lines)

    def too_complex(self, query: str, variables: Json) -> Reply | None:
        """Return Linear's refusal of a request over the limit, or None."""
        estimate = complexity(query, variables)
        self.complexities.append(estimate)
        if estimate <= self.complexity_limit:
            return None
        message = (
            f"The query is too complex. Complexity: {estimate}. "
            f"Maximum allowed complexity: {self.complexity_limit}."
        )
        error = {"extensions": {"userPresentableMessage": message}}
        return {"errors": [{"message": "Query too complex", **error}]}

    def handle(self, operation: str, variables: Json) -> Reply:
        """Run one named operation and return its GraphQL response."""
        if operation.startswith(("Create", "Update")):
            self.mutations.append(operation)
        handler = getattr(self, f"op_{operation}", None)
        if handler is None:
            return {"errors": [{"message": f"unknown operation {operation}"}]}
        if operation not in self.failing:
            return handler(variables)
        message, after_run = self.failing[operation]
        if after_run:
            handler(variables)
        return {"errors": [{"message": message}]}

    def op_Teams(self, _: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """List the teams."""
        nodes = [{"id": t["id"], "key": t["key"]} for t in self.teams.values()]
        return {"data": {"teams": {"nodes": nodes}}}

    def op_CreateTeam(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Create a team with Linear's default states, within the plan limit."""
        if len(self.teams) >= self.team_limit:
            message = "You have reached the limit of teams allowed in your plan."
            error = {"extensions": {"userPresentableMessage": message}}
            return {"errors": [{"message": "Access denied", **error}]}
        team = self.add_team(variables["input"]["key"], LINEAR_DEFAULT_STATES)
        return {"data": {"teamCreate": {"team": {"id": team["id"]}}}}

    def op_TeamSetup(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return a team's states and labels."""
        team = self.teams[variables["id"]]
        labels = [{"name": n} for n in team["labels"]]
        projects = [{"name": n} for n in team["projects"]]
        data = {
            "states": {"nodes": team["states"]},
            "labels": {"nodes": labels},
            "projects": {"nodes": projects},
        }
        return {"data": {"team": data}}

    def op_UpdateState(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Change a state; Linear refuses changes to its reserved states."""
        if self.state(variables["id"])["type"] in {"duplicate", "triage"}:
            return {"errors": [{"message": "unable to update reserved state"}]}
        self.state(variables["id"]).update(variables["input"])
        return {"data": {"workflowStateUpdate": {"success": True}}}

    def op_CreateState(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a state to a team."""
        given = variables["input"]
        self.teams[given["teamId"]]["states"].append(
            {
                "id": self.new_id(),
                "name": given["name"],
                "type": given["type"],
                "position": given["position"],
            }
        )
        return {"data": {"workflowStateCreate": {"success": True}}}

    def op_CreateProject(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a project to the given teams."""
        given = variables["input"]
        for team_id in given["teamIds"]:
            self.teams[team_id]["projects"].append(given["name"])
        return {"data": {"projectCreate": {"success": True}}}

    def op_CreateLabel(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a label to a team; its id is `label-<name>`."""
        given = variables["input"]
        self.teams[given["teamId"]]["labels"].append(given["name"])
        label = {"id": f"label-{given['name']}"}
        return {"data": {"issueLabelCreate": {"success": True, "issueLabel": label}}}

    def op_CreateMilestone(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a milestone to a project; its id is `milestone-<name>`."""
        given = variables["input"]
        project = given["projectId"].removeprefix("project-")
        self.milestones.setdefault(project, []).append(given["name"])
        milestone = {"id": f"milestone-{given['name']}"}
        return {"data": {"projectMilestoneCreate": {"projectMilestone": milestone}}}

    def op_TicketSetup(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return a team by key, with its states, labels, and its project by name."""
        teams = [t for t in self.teams.values() if t["key"] == variables["team"]]
        nodes = []
        for team in teams:
            milestones = [
                {"id": f"milestone-{n}", "name": n}
                for n in self.milestones.get(variables["project"], [])
            ]
            projects = [
                {
                    "id": self.project_id(name),
                    "projectMilestones": {"nodes": milestones},
                }
                for name in team["projects"]
                if name == variables["project"]
            ]
            nodes.append(
                {
                    "id": team["id"],
                    "states": {
                        "nodes": [
                            {"id": s["id"], "name": s["name"]} for s in team["states"]
                        ]
                    },
                    "labels": {
                        "nodes": [
                            {"id": f"label-{n}", "name": n} for n in team["labels"]
                        ]
                    },
                    "projects": {"nodes": projects},
                }
            )
        return {"data": {"teams": {"nodes": nodes}}}

    def op_CreateIssue(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Create an issue with the next number of its team."""
        given = variables["input"]
        team = self.teams[given["teamId"]]
        numbers = [
            int(i["identifier"].rsplit("-", 1)[1])
            for i in self.issues.values()
            if i["team"] == team["id"]
        ]
        key = f"{team['key']}-{max(numbers, default=0) + 1}"
        state = self.state(given["stateId"])["name"]
        parent = given.get("parentId")
        issue = self.add_issue(
            key,
            given["title"],
            state=state,
            project=given["projectId"].removeprefix("project-"),
            priority=given.get("priority", 0),
            parent=self.issue_by_id(parent)["identifier"] if parent else None,
        )
        issue["description"] = given["description"]
        node = {"id": issue["id"], "identifier": key, "url": self.url(key)}
        return {"data": {"issueCreate": {"issue": node}}}

    def op_CreateRelation(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a `blocks` relation: `issueId` blocks `relatedIssueId`."""
        given = variables["input"]
        blocker = self.issue_by_id(given["issueId"])
        blocked = self.issue_by_id(given["relatedIssueId"])
        if given["type"] != "blocks":
            return {"errors": [{"message": f"unknown relation {given['type']}"}]}
        self.relation_write_states.append(self.issue_state(blocked["identifier"]))
        blocked["blocked_by"].append(blocker["identifier"])
        return {"data": {"issueRelationCreate": {"success": True}}}

    def op_Parent(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return an issue by key with its sub-issues, or Linear's error."""
        parent = self.issues.get(variables["id"])
        if parent is None:
            return {"errors": [{"message": "Entity not found: Issue"}]}
        children = [
            {"id": i["id"], "title": i["title"]}
            for i in self.issues.values()
            if i["parent"] == parent["identifier"]
        ]
        node = {
            "id": parent["id"],
            "identifier": parent["identifier"],
            "children": {"nodes": children},
        }
        return {"data": {"issue": node}}

    @staticmethod
    def url(key: str) -> str:
        """Return the URL the fake gives an issue."""
        return f"https://linear.example/issue/{key}"

    def issue_node(self, issue: Json) -> Json:
        """Return an issue as Linear's `Issue` and `Ready` operations give it."""
        team = self.teams[issue["team"]]
        state = self.state(issue["state"])
        blockers = [self.issues[key] for key in issue["blocked_by"]]
        relations = [
            {
                "type": "blocks",
                "issue": {
                    "identifier": b["identifier"],
                    "state": {
                        "name": self.state(b["state"])["name"],
                        "type": self.state(b["state"])["type"],
                    },
                },
            }
            for b in blockers
        ]
        states = [{"id": s["id"], "name": s["name"]} for s in team["states"]]
        return {
            "id": issue["id"],
            "identifier": issue["identifier"],
            "title": issue["title"],
            "description": issue["description"],
            "url": self.url(issue["identifier"]),
            "priority": issue["priority"],
            "priorityLabel": PRIORITY_LABELS[issue["priority"]],
            "state": {"name": state["name"], "type": state["type"]},
            "team": {
                "key": team["key"],
                "states": {"nodes": states},
            },
            "project": {"name": issue["project"]} if issue["project"] else None,
            "projectMilestone": (
                {"name": issue["milestone"]} if issue["milestone"] else None
            ),
            "labels": {"nodes": [{"name": n} for n in issue["labels"]]},
            "inverseRelations": {"nodes": relations},
        }

    def op_Issue(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return one issue by its key, or Linear's error for an unknown key."""
        issue = self.issues.get(variables["id"])
        if issue is None:
            return {"errors": [{"message": "Entity not found: Issue"}]}
        return {"data": {"issue": self.issue_node(issue)}}

    def op_Child(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return one issue by its id, as a sub-issue of `Parent`."""
        return {"data": {"issue": self.issue_node(self.issue_by_id(variables["id"]))}}

    def op_Ready(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return a page of the issues of a team and a project in a named state."""
        nodes = [
            self.issue_node(issue)
            for issue in self.issues.values()
            if self.teams[issue["team"]]["key"] == variables["team"]
            and issue["project"] == variables["project"]
            and self.state(issue["state"])["name"] == variables["state"]
        ]
        return {"data": {"issues": self.page(nodes, variables)}}

    def op_BuildRuns(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return a page of a team's issues with a matching comment in a time span."""

        def matches(comment: Json) -> bool:
            return bool(
                comment["body"].startswith(variables["prefix"])
                and variables["from"] <= comment["createdAt"] < variables["to"]
            )

        held = {c["issue"] for c in self.comments if matches(c)}
        nodes = [
            {"identifier": issue["identifier"], "title": issue["title"]}
            for issue in self.issues.values()
            if self.teams[issue["team"]]["key"] == variables["team"]
            and issue["id"] in held
        ]
        return {"data": {"issues": self.page(nodes, variables)}}

    @staticmethod
    def page(nodes: list[Json], variables: Json) -> Json:
        """Return the page of nodes after the cursor `after`, `first` long.

        The cursor is the number of nodes before the page.
        """
        start = int(variables.get("after") or 0)
        end = start + int(variables["first"])
        more = end < len(nodes)
        return {
            "nodes": nodes[start:end],
            "pageInfo": {"hasNextPage": more, "endCursor": str(end)},
        }

    def op_UpdateIssue(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Change an issue by its id: state, description, labels, or milestone."""
        issue = self.issue_by_id(variables["id"])
        given = variables["input"]
        if "stateId" in given:
            issue["state"] = given["stateId"]
        if "description" in given:
            issue["description"] = given["description"]
        for label_id in given.get("addedLabelIds", []):
            issue["labels"].append(label_id.removeprefix("label-"))
        if "projectMilestoneId" in given:
            issue["milestone"] = given["projectMilestoneId"].removeprefix("milestone-")
        return {"data": {"issueUpdate": {"success": True}}}

    def op_CreateComment(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a comment to an issue, given by its id, and return its URL."""
        given = variables["input"]
        created = f"2026-12-31T00:00:{len(self.comments):02d}Z"
        comment = self.new_comment(given["issueId"], given["body"], created)
        url = {"url": comment["url"]}
        return {"data": {"commentCreate": {"success": True, "comment": url}}}

    def new_comment(self, issue_id: str, body: str, created: str) -> Json:
        """Add a comment to the issue with this id; its URL holds its number."""
        key = self.issue_by_id(issue_id)["identifier"]
        url = f"{self.url(key)}#comment-{len(self.comments) + 1}"
        comment = {"issue": issue_id, "body": body, "createdAt": created, "url": url}
        self.comments.append(comment)
        return comment

    def add_comment(self, key: str, body: str, created: str) -> None:
        """Add a comment to the issue with this key, created at an ISO time."""
        self.new_comment(self.issues[key]["id"], body, created)

    def op_Comments(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return a page of an issue's comments, in the order they were added."""
        issue = self.issues.get(variables["id"])
        if issue is None:
            return {"errors": [{"message": "Entity not found: Issue"}]}
        start = int(variables.get("after") or 0)
        if self.comments_fail_after is not None and start >= self.comments_fail_after:
            return {"errors": [{"message": "Rate limit exceeded"}]}
        held = [
            {"body": c["body"], "createdAt": c["createdAt"], "url": c["url"]}
            for c in self.comments
            if c["issue"] == issue["id"]
        ]
        return {"data": {"issue": {"comments": self.page(held, variables)}}}

    def project_id(self, name: str) -> str:
        """Return the id the fake gives a project name."""
        return f"project-{name}"

    def op_Log(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return the project of a team by name, with its documents of a title."""
        team = self.team(variables["team"])
        if variables["project"] not in team["projects"]:
            return {"data": {"projects": {"nodes": []}}}
        documents = [
            {k: d[k] for k in ("id", "title", "content", "createdAt")}
            for d in self.documents
            if d["project"] == variables["project"] and d["title"] == variables["title"]
        ]
        node = {
            "id": self.project_id(variables["project"]),
            "documents": {"nodes": documents},
        }
        return {"data": {"projects": {"nodes": [node]}}}

    def wrote(self, document: Json) -> None:
        """Run the hooks that follow a document write."""
        for hook in self.after_document_write:
            hook(document)

    def op_CreateDocument(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a document to a project, given by its id."""
        given = variables["input"]
        project = given["projectId"].removeprefix("project-")
        created = f"2026-12-31T00:00:{len(self.documents):02d}Z"
        content = self.stored(given["content"])
        document = self.add_document(given["title"], content, project, created)
        self.wrote(document)
        return {"data": {"documentCreate": {"success": True}}}

    def op_UpdateDocument(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Replace the content of a document, given by its id."""
        document = next(d for d in self.documents if d["id"] == variables["id"])
        document["content"] = self.stored(variables["input"]["content"])
        self.wrote(document)
        return {"data": {"documentUpdate": {"success": True}}}


class Quiet(BaseHTTPRequestHandler):
    """A request handler that logs nothing."""

    def reply(self, status: int, data: object) -> None:
        """Send data as JSON with this status."""
        out = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def json_body(self) -> Any:  # noqa: ANN401 - any JSON value.
        """Return the JSON body of the request, or None when it has none."""
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length)) if length else None

    @override
    def log_message(self, format: str, *args: Any) -> None:
        pass


@contextmanager
def serve(handler: type[Quiet]) -> Generator[str]:
    """Serve a handler on a local port, and yield its base URL."""
    server = HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()


@pytest.fixture
def linear() -> Iterator[tuple[FakeLinear, str]]:
    """Serve a fake Linear on a local port, and return it with its URL."""
    fake = FakeLinear()

    class Handler(Quiet):
        def do_POST(self) -> None:
            body = self.json_body()
            fake.auth.append(self.headers.get("Authorization", ""))
            name = body["query"].split("(", 1)[0].split("{", 1)[0].split()[-1]
            variables = body.get("variables") or {}
            if fake.http_status != HTTPStatus.OK:
                reply = {"errors": [{"message": "Query too complex"}]}
                self.reply(fake.http_status, reply)
                return
            refusal = fake.too_complex(body["query"], variables)
            if refusal is not None:
                self.reply(HTTPStatus.BAD_REQUEST, refusal)
                return
            self.reply(HTTPStatus.OK, fake.handle(name, variables))

    with serve(Handler) as url:
        yield fake, f"{url}/graphql"


@pytest.fixture
def board(linear: tuple[FakeLinear, str]) -> tuple[FakeLinear, str]:
    """Return a fake Linear with the craft team, its project, and another project."""
    fake, url = linear
    team = fake.add_team(CLI_TEAM, list(CRAFT_STATES.items()))
    team["projects"] += [CLI_PROJECT, "Other app"]
    return fake, url


def linear_env(url: str, key: str | None = None) -> dict[str, str]:
    """Return this environment pointed at the Linear at `url`, with `key` if given."""
    env = {k: v for k, v in os.environ.items() if k != "LINEAR_API_KEY"}
    env["LINEAR_API_URL"] = url
    if key is not None:
        env["LINEAR_API_KEY"] = key
    return env


def log_entry(n: int, ticket: str, kind: str, decision: str, levels: str = HIGH) -> str:
    """Return a Decision log entry as Linear stores it."""
    return f"* #{n} · 2026-12-16 · {ticket} · {kind} · {decision} · {levels}"


def run_craft(
    url: str,
    *args: str,
    cwd: Path,
    input: str | None = None,  # noqa: A002 - the name of the `subprocess.run` option.
    gh: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the `craft` CLI in `cwd` against the Linear at `url`.

    `gh` is the environment of the fake GitHub's `gh` shim, if given.
    """
    env = {**linear_env(url), **(gh or {})}
    return run_python(CRAFT_CLI, *args, cwd=cwd, env=env, input=input)


def read_log(url: str, checkout: Path, *args: str) -> list[dict[str, Any]]:
    """Run `craft log read` with `args` in `checkout`, and return its JSON."""
    result = run_craft(url, "log", "read", *args, cwd=checkout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture
def craft_checkout(tmp_path: Path) -> Path:
    """Return a checkout on the base branch with a craft config and a bare `origin`."""
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", CLI_BASE, str(origin))
    repo = git_repo(tmp_path / "checkout", CLI_BASE, str(origin))
    (repo / ".claude").mkdir()
    (repo / ".claude" / "craft.md").write_text(CLI_CONFIG, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "config")
    git(repo, "push", "-q", "-u", "origin", CLI_BASE)
    return repo
