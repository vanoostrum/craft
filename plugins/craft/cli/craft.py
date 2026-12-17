#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""The `craft` CLI: the work of a craft step that has one right answer.

Usage: craft.py <command> [options]; `craft.py --help` lists the commands.

Every command reads `.claude/craft.md` at the root of the git checkout. A read
prints JSON on stdout, a write prints one line, and an error goes to stderr.
Exit 0 is done, 1 is refused or a Linear or GitHub error, and 2 is a usage error that
`argparse` finds: an unknown command, an unknown option, or a missing argument.
The CLI checks every value itself, after parsing, and exits 1 on a bad one.
"""

import argparse
import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import config
import github
import logs
from linear import LinearError, gql
from repo import GitError, git, has_ref

TODO = "Todo"
BACKLOG = "Backlog"
BUILDING = "Building"
DONE_TYPE = "completed"
NO_PRIORITY = 0
SLUG_LENGTH = 50
RELATIONS = (
    "inverseRelations(first: 50) { nodes { type issue { identifier "
    "state { name type } } } }"
)
ISSUE = (
    "query Issue($id: String!) { issue(id: $id) { id identifier title url "
    "state { name type } team { key states(first: 50) { nodes { id name } } } "
    f"project {{ name }} {RELATIONS} }} }}"
)
READY = (
    "query Ready($team: String!, $project: String!, $state: String!) { "
    "issues(first: 100, filter: { team: { key: { eq: $team } }, "
    "project: { name: { eq: $project } }, state: { name: { eq: $state } } }) "
    f"{{ nodes {{ identifier title url priority priorityLabel {RELATIONS} }} }} }}"
)

SETUP = (
    "query TicketSetup($team: String!, $project: String!) { "
    "teams(filter: { key: { eq: $team } }) { nodes { id "
    "states(first: 50) { nodes { id name } } "
    "labels(first: 250) { nodes { id name } } "
    "projects(first: 1, filter: { name: { eq: $project } }) { nodes { id "
    "projectMilestones(first: 250) { nodes { id name } } } } } } }"
)
CHILD = (
    "id identifier title url projectMilestone { name } "
    f"labels(first: 50) {{ nodes {{ name }} }} {RELATIONS}"
)
PARENT = (
    "query Parent($id: String!) { issue(id: $id) { id identifier "
    f"children(first: 250) {{ nodes {{ {CHILD} }} }} }} }}"
)
# Linear's priority numbers, by the names that Linear shows.
PRIORITIES = {"No priority": 0, "Urgent": 1, "High": 2, "Medium": 3, "Low": 4}
TICKET_HEADINGS = ["## Intent", "## Acceptance criteria"]
COMMENTS = (
    "query Comments($id: String!, $first: Int!, $after: String) { issue(id: $id) "
    "{ comments(first: $first, after: $after) { nodes { body createdAt } "
    "pageInfo { hasNextPage endCursor } } } }"
)
COMMENT_PAGE = 100
RETRY = re.compile(r"^🤖 build: retry (\d+) of 4\b")
# A comment after which the failed attempts count from 0 again.
RESETS = ("🤖 build: escalated — spec approach", "🤖 resume:")
NONE_YET = "none yet"

type Issue = dict[str, Any]


class CliError(Exception):
    """The CLI refused a command."""


class UnmetChecksError(Exception):
    """`craft merge` found checks that do not hold; one line per check."""

    def __init__(self, lines: list[str]) -> None:
        """Keep the lines `<keyword>: <why>`."""
        super().__init__("; ".join(lines))
        self.lines = lines


def out(line: str) -> None:
    """Print one line on stdout."""
    sys.stdout.write(line + "\n")


def show(data: object) -> None:
    """Print data as JSON on stdout."""
    out(json.dumps(data, indent=2, ensure_ascii=False))


def where(cfg: config.Config) -> tuple[str, str]:
    """Return the Linear team key and the Linear project of the config."""
    return config.value(cfg, "Linear team"), config.value(cfg, "Linear project")


def issue(key: str) -> Issue:
    """Return a ticket with its state, team states, project, and blockers."""
    return gql(ISSUE, {"id": key})["issue"]


def open_blockers(ticket: Issue) -> list[str]:
    """Return each ticket that blocks this one and is not Done, with its state."""
    return [
        f"{r['issue']['identifier']} ({r['issue']['state']['name']})"
        for r in ticket["inverseRelations"]["nodes"]
        if r["type"] == "blocks" and r["issue"]["state"]["type"] != DONE_TYPE
    ]


def move(ticket: Issue, state: str) -> None:
    """Move a ticket to a state of its team, by the state's exact name."""
    states = {s["name"]: s["id"] for s in ticket["team"]["states"]["nodes"]}
    if state not in states:
        names = ", ".join(sorted(states))
        message = f"team {ticket['team']['key']} has no state {state!r}: {names}"
        raise CliError(message)
    update_issue(ticket, {"stateId": states[state]})


def update_issue(ticket: Issue, change: dict[str, Any]) -> None:
    """Change the fields of a ticket, such as its state, labels, or milestone."""
    gql(
        "mutation UpdateIssue($id: String!, $input: IssueUpdateInput!) "
        "{ issueUpdate(id: $id, input: $input) { success } }",
        {"id": ticket["id"], "input": change},
    )


def slug(title: str) -> str:
    """Return the branch slug of a title: lowercase words joined by `-`."""
    words = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return words[:SLUG_LENGTH].strip("-") or "ticket"


def check_out(branch: str, base: str) -> None:
    """Check out the ticket branch, or create it from the latest base branch."""
    git("fetch", "origin")
    if has_ref(f"refs/heads/{branch}"):
        git("checkout", branch)
    elif has_ref(f"refs/remotes/origin/{branch}"):
        git("checkout", "--track", f"origin/{branch}")
    else:
        git("checkout", "--no-track", "-b", branch, f"origin/{base}")


def cmd_config(_: argparse.Namespace) -> None:
    """Print the config as JSON."""
    show(config.read())


def priority_order(ticket: Issue) -> tuple[int, int]:
    """Sort by priority, Urgent first and No priority last, then by number."""
    rank = int(ticket["priority"]) or 5
    return rank, int(ticket["identifier"].rsplit("-", 1)[1])


def cmd_next(_: argparse.Namespace) -> None:
    """Print the Todo tickets of the project whose blockers are all Done."""
    team, project = where(config.read())
    variables = {"team": team, "project": project, "state": TODO}
    tickets = gql(READY, variables)["issues"]["nodes"]
    ready = sorted((t for t in tickets if not open_blockers(t)), key=priority_order)
    show(
        [
            {
                "key": t["identifier"],
                "title": t["title"],
                "priority": t["priorityLabel"],
                "url": t["url"],
            }
            for t in ready
        ]
    )


def refusal(ticket: Issue, project: str) -> str | None:
    """Return why `craft start` refuses a ticket, or None."""
    key, state = ticket["identifier"], ticket["state"]["name"]
    if state != TODO:
        return f"{key} is in {state}, not {TODO}"
    held = (ticket["project"] or {}).get("name")
    if held != project:
        return f"{key} is in Linear project {held or 'none'}, not {project}"
    blockers = open_blockers(ticket)
    if blockers:
        return f"{key} is blocked by {', '.join(blockers)}, not Done"
    return None


def cmd_start(args: argparse.Namespace) -> None:
    """Move a ready Todo ticket to Building, and check out its branch."""
    cfg = config.read()
    ticket = issue(args.key)
    reason = refusal(ticket, where(cfg)[1])
    if reason is not None:
        raise CliError(reason)
    move(ticket, BUILDING)
    branch = f"{ticket['identifier'].lower()}/{slug(ticket['title'])}"
    try:
        check_out(branch, config.value(cfg, "Base branch"))
    except GitError as error:
        move(ticket, TODO)
        message = f"{ticket['identifier']} is back in {TODO}: {error}"
        raise CliError(message) from error
    out(branch)


def cmd_state(args: argparse.Namespace) -> None:
    """Move a ticket to the named state of its team."""
    ticket = issue(args.key)
    move(ticket, args.state)
    out(f"{ticket['identifier']}: {args.state}")


def read_body(path: str) -> str:
    """Return the comment body from a file, or from stdin for `-`."""
    try:
        body = sys.stdin.read() if path == "-" else Path(path).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        message = f"cannot read the body file {path}: {error}"
        raise CliError(message) from error
    if not body.strip():
        message = f"the body file {path} is empty"
        raise CliError(message)
    return str(body).rstrip("\n")


def cmd_comment(args: argparse.Namespace) -> None:
    """Post `🤖 <step>: <result>`, with ` — <line>` when a line is given.

    An optional body goes below it.
    """
    head = {"step": args.step, "result": args.result}
    if args.line is not None:
        head["line"] = args.line
    for name, text in head.items():
        one_line(f"<{name}>", text)
    comment = f"🤖 {args.step}: {args.result}"
    if args.line is not None:
        comment += f" — {args.line}"
    if args.body_file is not None:
        comment += "\n\n" + read_body(args.body_file)
    ticket = issue(args.key)
    gql(
        "mutation CreateComment($input: CommentCreateInput!) "
        "{ commentCreate(input: $input) { success } }",
        {"input": {"issueId": ticket["id"], "body": comment}},
    )
    out(f"Commented on {ticket['identifier']}")


@dataclass
class NewTicket:
    """The checked values of `craft ticket create`, read before any write."""

    title: str
    body: str
    priority: int
    labels: list[str]
    milestone: str | None
    team: Issue
    project: Issue
    blockers: list[Issue]
    parent: Issue | None


def body_refusal(body: str) -> str | None:
    """Return why a ticket body breaks the ticket format, or None."""
    lines = [line.rstrip() for line in body.split("\n")]
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if [lines[i] for i in starts] != TICKET_HEADINGS:
        return (
            "the body needs `## Intent`, then `## Acceptance criteria`, "
            "once each, and no other `## ` heading"
        )
    if has_text(lines[: starts[0]]):
        return "the body has text before `## Intent`"
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        if not has_text(lines[start + 1 : end]):
            return f"the section `{lines[start]}` has no text"
    return None


def has_text(lines: list[str]) -> bool:
    """Return whether any of the lines holds text."""
    return any(line.strip() for line in lines)


def known(key: str, role: str, query: str = ISSUE) -> Issue:
    """Return a ticket by key, or refuse an unknown key."""
    try:
        return gql(query, {"id": key})["issue"]
    except LinearError as error:
        if "not found" not in str(error).lower():
            raise
        message = f"unknown {role} {key}"
        raise CliError(message) from error


def ticket_place(team_key: str, project: str) -> tuple[Issue, Issue]:
    """Return the team and the project of the config, with their parts."""
    teams = gql(SETUP, {"team": team_key, "project": project})["teams"]["nodes"]
    if not teams:
        message = f"Linear has no team {team_key}"
        raise CliError(message)
    projects = teams[0]["projects"]["nodes"]
    if not projects:
        message = f"team {team_key} has no Linear project {project}"
        raise CliError(message)
    if not any(s["name"] == BACKLOG for s in teams[0]["states"]["nodes"]):
        message = f"team {team_key} has no state {BACKLOG}"
        raise CliError(message)
    return teams[0], projects[0]


def one_line(name: str, value: str) -> str:
    """Return a value with text on one line, or refuse it, naming it as `name`."""
    if not value.strip() or "\n" in value or "\r" in value:
        message = f"{name} is empty or holds a newline"
        raise CliError(message)
    return value.strip()


def new_ticket(args: argparse.Namespace) -> NewTicket:
    """Check every value of `craft ticket create`, and return them."""
    title = one_line("--title", args.title)
    body = read_body(args.body_file)
    reason = body_refusal(body)
    if reason is not None:
        raise CliError(reason)
    priority = choice("priority", args.priority or "No priority", tuple(PRIORITIES))
    labels = [one_line("--label", n) for n in dict.fromkeys(args.label)]
    milestone = (
        None if args.milestone is None else one_line("--milestone", args.milestone)
    )
    team, project = ticket_place(*where(config.read()))
    blockers = [known(k, "blocker") for k in dict.fromkeys(args.blocked_by)]
    parent = None if args.parent is None else known(args.parent, "parent", PARENT)
    return NewTicket(
        title,
        body,
        PRIORITIES[priority],
        labels,
        milestone,
        team,
        project,
        blockers,
        parent,
    )


def create_issue(new: NewTicket) -> Issue:
    """Create the ticket in Backlog, and return it with no labels or relations."""
    backlog = next(s for s in new.team["states"]["nodes"] if s["name"] == BACKLOG)
    given = {
        "teamId": new.team["id"],
        "projectId": new.project["id"],
        "title": new.title,
        "description": new.body,
        "stateId": backlog["id"],
        "priority": new.priority,
    }
    if new.parent is not None:
        given["parentId"] = new.parent["id"]
    data = gql(
        "mutation CreateIssue($input: IssueCreateInput!) "
        "{ issueCreate(input: $input) { issue { id identifier url } } }",
        {"input": given},
    )
    empty = {"nodes": []}
    return {
        **data["issueCreate"]["issue"],
        "projectMilestone": None,
        "labels": empty,
        "inverseRelations": empty,
    }


def label_id(new: NewTicket, name: str) -> str:
    """Return the id of a team label, created when the team has none."""
    for label in new.team["labels"]["nodes"]:
        if label["name"] == name:
            return str(label["id"])
    data = gql(
        "mutation CreateLabel($input: IssueLabelCreateInput!) "
        "{ issueLabelCreate(input: $input) { issueLabel { id } } }",
        {"input": {"teamId": new.team["id"], "name": name}},
    )
    return str(data["issueLabelCreate"]["issueLabel"]["id"])


def milestone_id(new: NewTicket, name: str) -> str:
    """Return the id of a project milestone, created when the project has none."""
    for milestone in new.project["projectMilestones"]["nodes"]:
        if milestone["name"] == name:
            return str(milestone["id"])
    data = gql(
        "mutation CreateMilestone($input: ProjectMilestoneCreateInput!) "
        "{ projectMilestoneCreate(input: $input) { projectMilestone { id } } }",
        {"input": {"projectId": new.project["id"], "name": name}},
    )
    return str(data["projectMilestoneCreate"]["projectMilestone"]["id"])


def add_blockers(ticket: Issue, new: NewTicket) -> None:
    """Add each "blocked by" relation that the ticket does not have yet."""
    held = {
        r["issue"]["identifier"]
        for r in ticket["inverseRelations"]["nodes"]
        if r["type"] == "blocks"
    }
    for blocker in new.blockers:
        if blocker["identifier"] in held:
            continue
        gql(
            "mutation CreateRelation($input: IssueRelationCreateInput!) "
            "{ issueRelationCreate(input: $input) { success } }",
            {
                "input": {
                    "issueId": blocker["id"],
                    "relatedIssueId": ticket["id"],
                    "type": "blocks",
                }
            },
        )


def add_labels_and_milestone(ticket: Issue, new: NewTicket) -> None:
    """Add the labels and the milestone that the ticket does not have yet."""
    held = {label["name"] for label in ticket["labels"]["nodes"]}
    change: dict[str, Any] = {}
    missing = [label_id(new, n) for n in new.labels if n not in held]
    if missing:
        change["addedLabelIds"] = missing
    current = (ticket["projectMilestone"] or {}).get("name")
    if new.milestone is not None and current != new.milestone:
        change["projectMilestoneId"] = milestone_id(new, new.milestone)
    if change:
        update_issue(ticket, change)


def cmd_ticket_create(args: argparse.Namespace) -> None:
    """Create a ticket in Backlog, or complete the sub-issue of the same title."""
    new = new_ticket(args)
    children = [] if new.parent is None else new.parent["children"]["nodes"]
    ticket = next((c for c in children if c["title"] == new.title), None)
    if ticket is None:
        ticket = create_issue(new)
    add_blockers(ticket, new)
    add_labels_and_milestone(ticket, new)
    out(f"{ticket['identifier']} {ticket['url']}")


def choice(name: str, value: str | None, allowed: tuple[str, ...]) -> str:
    """Return a value that is one of the allowed ones, or refuse it."""
    if value not in allowed:
        message = f"--{name} must be one of {', '.join(allowed)}, not {value!r}"
        raise CliError(message)
    return str(value)


def decision_values(args: argparse.Namespace) -> dict[str, str]:
    """Return the fields of a decision entry, checked."""
    kind = choice("kind", args.kind, logs.KINDS)
    if kind == logs.MERGE_APPROVAL:
        if args.confidence is not None or args.stakes is not None:
            message = "a merge approval takes no --confidence or --stakes"
            raise CliError(message)
        confidence = stakes = logs.NOT_APPLICABLE
    else:
        confidence = choice("confidence", args.confidence, logs.LEVELS)
        stakes = choice("stakes", args.stakes, logs.LEVELS)
    values = {"ticket": str(args.ticket), "kind": kind, "decision": str(args.decision)}
    logs.check_fields(values)
    return {**values, "confidence": confidence, "stakes": stakes}


def named(decision: str) -> set[int]:
    """Return the entry numbers `#<n>` that an `overturned` decision names."""
    return {int(n) for n in re.findall(r"#(\d+)", decision)}


def overturns(decision: str) -> Callable[[list[logs.Entry]], None]:
    """Return a check that an `overturned` decision names an existing entry."""

    def check(held: list[logs.Entry]) -> None:
        if not named(decision) & {e["n"] for e in held}:
            message = f"an overturned decision names no #<n> of {logs.DECISION.title}"
            raise CliError(message)

    return check


def cmd_log_decision(args: argparse.Namespace) -> None:
    """Append a decision to the Decision log."""
    values = decision_values(args)
    check = overturns(args.decision) if values["kind"] == "overturned" else None
    n = logs.append(where(config.read()), logs.DECISION, values, check)
    out(f"{logs.DECISION.title} #{n}")


def cmd_log_finding(args: argparse.Namespace) -> None:
    """Append a finding to the Findings log, or change the status of one."""
    adding = {"source": args.source, "label": args.label, "what": args.what}
    changing = {"entry": args.entry, "status": args.status}
    if any(v is not None for v in changing.values()):
        if any(v is not None for v in adding.values()) or None in changing.values():
            message = "give --entry and --status, and no --source, --label, or --what"
            raise CliError(message)
        if not str(args.entry).isdigit():
            message = f"--entry must be a number, not {args.entry!r}"
            raise CliError(message)
        status = choice("status", args.status, logs.STATUSES)
        logs.set_status(where(config.read()), int(args.entry), status)
        out(f"{logs.FINDING.title} #{int(args.entry)}: {status}")
        return
    if None in adding.values():
        message = "give --source, --label, and --what, or --entry and --status"
        raise CliError(message)
    values = {k: str(v) for k, v in adding.items()}
    logs.check_fields(values)
    values["status"] = logs.OPEN
    n = logs.append(where(config.read()), logs.FINDING, values)
    out(f"{logs.FINDING.title} #{n}")


def cmd_log_read(args: argparse.Namespace) -> None:
    """Print the entries of a log, filtered, as JSON."""
    if args.log not in logs.LOGS:
        message = f"no log {args.log!r}: decision or finding"
        raise CliError(message)
    log = logs.LOGS[args.log]
    filters = {"kind": args.kind, "status": args.status}
    for name, value in filters.items():
        if value is not None and name not in log.fields:
            message = f"--{name} does not apply to the {log.title}"
            raise CliError(message)
    third = log.fields[0]
    wanted = {third: args.ticket, **filters}
    held = logs.read(*where(config.read()), log)
    show(
        [e for e in held if all(v is None or e.get(k) == v for k, v in wanted.items())]
    )


def github_place(cfg: config.Config) -> tuple[str, str]:
    """Return the GitHub repo and the base branch of the config."""
    return config.value(cfg, "GitHub repo"), config.value(cfg, "Base branch")


def open_pull(repo: str, base: str, key: str) -> github.Pull | None:
    """Return the ticket's one open PR into the base, or None; refuse two or more."""
    pulls = github.ticket_pulls(repo, base, key, "open")
    if len(pulls) > 1:
        message = f"{len(pulls)} open PRs for {key} into {base}"
        raise CliError(message)
    return pulls[0] if pulls else None


def cmd_pr(args: argparse.Namespace) -> None:
    """Open the ticket's PR from the checked-out branch, or update it; print its URL."""
    key = args.key.upper()
    body = read_body(args.body_file)
    branch = git("branch", "--show-current")
    if not branch.startswith(f"{key.lower()}/"):
        message = f"branch {branch or '(none)'} does not start with {key.lower()}/"
        raise CliError(message)
    repo, base = github_place(config.read())
    title = f"[{key}] {issue(key)['title']}"
    found = open_pull(repo, base, key)
    if found is None:
        given = {"title": title, "head": branch, "base": base, "body": body}
        pull = github.api("POST", f"repos/{repo}/pulls", given)
    elif found["head"]["ref"] != branch:
        message = f"the open PR for {key} is from {found['head']['ref']}, not {branch}"
        raise CliError(message)
    else:
        endpoint = f"repos/{repo}/pulls/{found['number']}"
        pull = github.api("PATCH", endpoint, {"title": title, "body": body})
    out(pull["html_url"])


def comments(key: str) -> list[Issue]:
    """Return every comment of a ticket, oldest first, read 100 at a time."""
    held: list[Issue] = []
    after = None
    while True:
        variables = {"id": key, "first": COMMENT_PAGE, "after": after}
        page = gql(COMMENTS, variables)["issue"]["comments"]
        held += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return sorted(held, key=lambda c: c["createdAt"])
        after = page["pageInfo"]["endCursor"]


def cmd_attempts(args: argparse.Namespace) -> None:
    """Print the failed attempts since the last reset: the latest retry number."""
    count = 0
    for comment in comments(args.key.upper()):
        body = comment["body"]
        retry = RETRY.match(body)
        if body.startswith(RESETS):
            count = 0
        elif retry:
            count = int(retry[1])
    show(count)


def required_checks(cfg: config.Config, repo: str, sha: str) -> list[str] | None:
    """Return the required check names, from the PR head while `none yet`."""
    names = config.value(cfg, "Required CI checks")
    if names == NONE_YET:
        text = github.file_at(repo, config.CONFIG.as_posix(), sha)
        names = config.table(text).get("Required CI checks", NONE_YET)
    if names == NONE_YET:
        return None
    return [n.strip() for n in names.split(",") if n.strip()]


def unmet_approval(cfg: config.Config) -> str | None:
    """Return why the Decision log has no standing merge approval, or None."""
    team, project = where(cfg)
    held = logs.read(team, project, logs.DECISION)
    # An `overturned` entry revokes each earlier entry that it names.
    revoked = {
        n
        for e in held
        if e["kind"] == "overturned"
        for n in named(e["decision"])
        if n < e["n"]
    }
    approvals = [
        e
        for e in held
        if e["kind"] == logs.MERGE_APPROVAL
        and e["ticket"] == project
        and e["n"] not in revoked
    ]
    if approvals:
        return None
    return f"the {logs.DECISION.title} has no merge approval for {project}"


def unmet(cfg: config.Config, repo: str, base: str, pull: github.Pull) -> list[str]:
    """Return a line `<keyword>: <why>` for each of the four checks that fails."""
    sha = pull["head"]["sha"]
    names = required_checks(cfg, repo, sha)
    found = {
        "checks": (
            "Required CI checks is `none yet` at the PR head"
            if names is None
            else github.unmet_checks(repo, sha, names)
        ),
        "review": github.unmet_review(repo, pull),
        "approval": unmet_approval(cfg),
        "base": github.unmet_base(repo, base, sha),
    }
    return [f"{k}: {why}" for k, why in found.items() if why is not None]


def cmd_merge(args: argparse.Namespace) -> None:
    """Squash-merge the ticket's PR when its four checks hold; print the commit."""
    key = args.key.upper()
    cfg = config.read()
    repo, base = github_place(cfg)
    pull = open_pull(repo, base, key)
    if pull is None:
        merged = github.merged_commit(repo, base, key)
        if merged is None:
            message = f"no open or merged PR for {key} into {base}"
            raise CliError(message)
        out(merged)
        return
    lines = unmet(cfg, repo, base, pull)
    if lines:
        raise UnmetChecksError(lines)
    try:
        out(github.squash(repo, pull, key))
    except github.GitHubError as error:
        message = f"refused: {error}"
        raise CliError(message) from error


def parser() -> argparse.ArgumentParser:
    """Return the command line parser."""
    top = argparse.ArgumentParser(prog="craft", description=__doc__.split("\n")[0])
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("config").set_defaults(run=cmd_config)
    commands.add_parser("next").set_defaults(run=cmd_next)
    start = commands.add_parser("start")
    start.add_argument("key")
    start.set_defaults(run=cmd_start)
    state = commands.add_parser("state")
    state.add_argument("key")
    state.add_argument("state")
    state.set_defaults(run=cmd_state)
    comment = commands.add_parser("comment")
    for name in ("key", "step", "result"):
        comment.add_argument(name)
    comment.add_argument("line", nargs="?")
    comment.add_argument("--body-file")
    comment.set_defaults(run=cmd_comment)
    pr = commands.add_parser("pr")
    pr.add_argument("key")
    pr.add_argument("--body-file", required=True)
    pr.set_defaults(run=cmd_pr)
    for name, run in (("attempts", cmd_attempts), ("merge", cmd_merge)):
        command = commands.add_parser(name)
        command.add_argument("key")
        command.set_defaults(run=run)
    ticket = commands.add_parser("ticket").add_subparsers(
        dest="ticket_command", required=True
    )
    create = ticket.add_parser("create")
    create.add_argument("--title", required=True)
    create.add_argument("--body-file", required=True)
    create.add_argument("--parent")
    create.add_argument("--blocked-by", action="append", default=[])
    create.add_argument("--label", action="append", default=[])
    create.add_argument("--milestone")
    create.add_argument("--priority")
    create.set_defaults(run=cmd_ticket_create)
    log = commands.add_parser("log").add_subparsers(dest="log_command", required=True)
    decision = log.add_parser("decision")
    for name in ("--ticket", "--kind", "--decision"):
        decision.add_argument(name, required=True)
    decision.add_argument("--confidence")
    decision.add_argument("--stakes")
    decision.set_defaults(run=cmd_log_decision)
    finding = log.add_parser("finding")
    for name in ("--source", "--label", "--what", "--entry", "--status"):
        finding.add_argument(name)
    finding.set_defaults(run=cmd_log_finding)
    read = log.add_parser("read")
    read.add_argument("log")
    for name in ("--ticket", "--kind", "--status"):
        read.add_argument(name)
    read.set_defaults(run=cmd_log_read)
    return top


def main() -> int:
    """Run one command; return the exit code."""
    args = parser().parse_args()
    try:
        args.run(args)
    except (CliError, config.ConfigError, logs.LogError) as error:
        sys.stderr.write(f"craft: {error}\n")
        return 1
    except UnmetChecksError as error:
        sys.stderr.writelines(f"craft: {line}\n" for line in error.lines)
        return 1
    except LinearError as error:
        sys.stderr.write(f"craft: Linear refused: {error}\n")
        return 1
    except github.GitHubError as error:
        sys.stderr.write(f"craft: GitHub refused: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
