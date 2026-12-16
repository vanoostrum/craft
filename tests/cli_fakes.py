# Copyright (C) 2026 Theo van Oostrum
"""The fake Linear and its server, for the `craft` CLI and `linear_team.py` tests.

The fake keeps teams, workflow states, labels, projects, issues, relations,
comments, and documents in memory, and answers each GraphQL operation by its
name with a method `op_<Name>`. A test reads what a script sent from the fake.
`tests/conftest.py` registers this module, so its `linear` fixture serves a fake
on a local port, and its `board` fixture adds the team of the CLI tests.
"""

import json
import re
import threading
from collections.abc import Callable, Iterator
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, override

import pytest

from tests.skill_text import CLI_PROJECT, CLI_TEAM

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
        self.auth: list[str] = []
        self.http_status = 200
        self.next_id = 0
        # Each runs after a document write, with the written document.
        self.after_document_write: list[Callable[[Json], None]] = []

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
        }
        self.issues[key] = issue
        return issue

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

    def handle(self, operation: str, variables: Json) -> Reply:
        """Run one named operation and return its GraphQL response."""
        if operation.startswith(("Create", "Update")):
            self.mutations.append(operation)
        handler = getattr(self, f"op_{operation}", None)
        if handler is None:
            return {"errors": [{"message": f"unknown operation {operation}"}]}
        return handler(variables)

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
        """Add a label to a team."""
        given = variables["input"]
        self.teams[given["teamId"]]["labels"].append(given["name"])
        return {"data": {"issueLabelCreate": {"success": True}}}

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
            "url": f"https://linear.example/issue/{issue['identifier']}",
            "priority": issue["priority"],
            "priorityLabel": PRIORITY_LABELS[issue["priority"]],
            "state": {"name": state["name"], "type": state["type"]},
            "team": {
                "key": team["key"],
                "states": {"nodes": states},
            },
            "project": {"name": issue["project"]} if issue["project"] else None,
            "inverseRelations": {"nodes": relations},
        }

    def op_Issue(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return one issue by its key, or Linear's error for an unknown key."""
        issue = self.issues.get(variables["id"])
        if issue is None:
            return {"errors": [{"message": "Entity not found: Issue"}]}
        return {"data": {"issue": self.issue_node(issue)}}

    def op_Ready(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Return the issues of a team and a project in a named state."""
        nodes = [
            self.issue_node(issue)
            for issue in self.issues.values()
            if self.teams[issue["team"]]["key"] == variables["team"]
            and issue["project"] == variables["project"]
            and self.state(issue["state"])["name"] == variables["state"]
        ]
        return {"data": {"issues": {"nodes": nodes}}}

    def op_UpdateIssue(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Move an issue, given by its id, to a state."""
        issue = next(i for i in self.issues.values() if i["id"] == variables["id"])
        issue["state"] = variables["input"]["stateId"]
        return {"data": {"issueUpdate": {"success": True}}}

    def op_CreateComment(self, variables: Json) -> Reply:  # noqa: N802 - named after the GraphQL operation.
        """Add a comment to an issue, given by its id."""
        given = variables["input"]
        self.comments.append({"issue": given["issueId"], "body": given["body"]})
        return {"data": {"commentCreate": {"success": True}}}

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


@pytest.fixture
def linear() -> Iterator[tuple[FakeLinear, str]]:
    """Serve a fake Linear on a local port, and return it with its URL."""
    fake = FakeLinear()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fake.auth.append(self.headers.get("Authorization", ""))
            name = body["query"].split("(", 1)[0].split("{", 1)[0].split()[-1]
            if fake.http_status == HTTPStatus.OK:
                reply = fake.handle(name, body.get("variables") or {})
            else:
                reply = {"errors": [{"message": "Query too complex"}]}
            out = json.dumps(reply).encode()
            self.send_response(fake.http_status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        @override
        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield fake, f"http://127.0.0.1:{server.server_port}/graphql"
    server.shutdown()


@pytest.fixture
def board(linear: tuple[FakeLinear, str]) -> tuple[FakeLinear, str]:
    """Return a fake Linear with the craft team, its project, and another project."""
    fake, url = linear
    team = fake.add_team(CLI_TEAM, list(CRAFT_STATES.items()))
    team["projects"] += [CLI_PROJECT, "Other app"]
    return fake, url
