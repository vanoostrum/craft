# Copyright (C) 2026 Theo van Oostrum
"""What every `craft` command needs: its errors, its output, and its reads.

A command refuses with `CliError`, prints one line with `out()` or JSON with
`show()`, checks a value with `one_line()` or `choice()`, reads a body file with
`read_body()`, reads a ticket and its comments from Linear, changes a ticket or
posts a comment on it, and reads the places of the config.
"""

import json
import sys
from pathlib import Path
from typing import Any

import config
from linear import LinearError, gql

RELATIONS = (
    "inverseRelations(first: 50) { nodes { type issue { identifier "
    "state { name type } } } }"
)
ISSUE = (
    "query Issue($id: String!) { issue(id: $id) { id identifier title description url "
    "state { name type } team { key states(first: 50) { nodes { id name } } } "
    "project { name } projectMilestone { name } "
    "labels(first: 50) { nodes { name } } "
    f"{RELATIONS} }} }}"
)
COMMENTS = (
    "query Comments($id: String!, $first: Int!, $after: String) { issue(id: $id) "
    "{ comments(first: $first, after: $after) { nodes { body createdAt url } "
    "pageInfo { hasNextPage endCursor } } } }"
)
COMMENT_PAGE = 100
# The Linear states of a ticket that is planned, and of one that is ready to build.
BACKLOG = "Backlog"
TODO = "Todo"
# The Linear state type of Done.
DONE_TYPE = "completed"
# The Linear state type of Canceled.
CANCELED_TYPE = "canceled"
# The label of a ticket that waits for the owner's OK.
WAITING_LABEL = "waits-for-ok"
# The part of a query that reads only this label of a ticket, for `waits()`.
WAITS = (
    f'labels(first: 1, filter: {{ name: {{ eqIgnoreCase: "{WAITING_LABEL}" }} }}) '
    "{ nodes { id name } }"
)

type Issue = dict[str, Any]


class CliError(Exception):
    """The CLI refused a command."""


def out(line: str) -> None:
    """Print one line on stdout."""
    sys.stdout.write(line + "\n")


def show(data: object) -> None:
    """Print data as JSON on stdout."""
    out(json.dumps(data, indent=2, ensure_ascii=False))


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


def issue(key: str) -> Issue:
    """Return a ticket with its state, team states, project, labels, and blockers."""
    return gql(ISSUE, {"id": key})["issue"]


def known(key: str, role: str, query: str = ISSUE) -> Issue:
    """Return a ticket by key, or refuse an unknown key."""
    try:
        return gql(query, {"id": key})["issue"]
    except LinearError as error:
        if "not found" not in str(error).lower():
            raise
        message = f"unknown {role} {key}"
        raise CliError(message) from error


def by_number(ticket: Issue) -> int:
    """Return the number of a ticket's key, to sort by."""
    return int(ticket["identifier"].rsplit("-", 1)[1])


def open_blockers(ticket: Issue) -> list[str]:
    """Return each ticket that blocks this one and is not Done, with its state."""
    return [
        f"{r['issue']['identifier']} ({r['issue']['state']['name']})"
        for r in ticket["inverseRelations"]["nodes"]
        if r["type"] == "blocks" and r["issue"]["state"]["type"] != DONE_TYPE
    ]


def state_id(ticket: Issue, state: str) -> str:
    """Return the id of a state of the ticket's team, by its exact name."""
    states = {s["name"]: s["id"] for s in ticket["team"]["states"]["nodes"]}
    if state not in states:
        names = ", ".join(sorted(states))
        message = f"team {ticket['team']['key']} has no state {state!r}: {names}"
        raise CliError(message)
    return str(states[state])


def read_pages(
    query: str, variables: dict[str, Any], first: int, path: tuple[str, ...]
) -> list[Issue]:
    """Return the nodes of every page of the connection at `path` of the data.

    The query takes `$first` and `$after`, and the connection has `pageInfo`.
    """
    held: list[Issue] = []
    after = None
    while True:
        page = gql(query, {**variables, "first": first, "after": after})
        for key in path:
            page = page[key]
        held += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return held
        after = page["pageInfo"]["endCursor"]


def comments(key: str) -> list[Issue]:
    """Return every comment of a ticket, oldest first, read 100 at a time."""
    held = read_pages(COMMENTS, {"id": key}, COMMENT_PAGE, ("issue", "comments"))
    return sorted(held, key=lambda c: c["createdAt"])


def post_comment(ticket: Issue, body: str) -> str:
    """Post a comment on a ticket, and return the comment's URL."""
    data = gql(
        "mutation CreateComment($input: CommentCreateInput!) "
        "{ commentCreate(input: $input) { success comment { url } } }",
        {"input": {"issueId": ticket["id"], "body": body}},
    )
    return str(data["commentCreate"]["comment"]["url"])


def misplaced(ticket: Issue, state: str, project: str) -> str | None:
    """Return why a ticket is not in the state and the Linear project, or None."""
    key, held_state = ticket["identifier"], ticket["state"]["name"]
    if held_state != state:
        return f"{key} is in {held_state}, not {state}"
    return elsewhere(ticket, project)


def elsewhere(ticket: Issue, project: str) -> str | None:
    """Return why a ticket is not in the Linear project, or None."""
    held = (ticket["project"] or {}).get("name")
    if held != project:
        key = ticket["identifier"]
        return f"{key} is in Linear project {held or 'none'}, not {project}"
    return None


def milestone(ticket: Issue) -> str | None:
    """Return the name of a ticket's milestone, or None."""
    held = ticket["projectMilestone"]
    return None if held is None else str(held["name"])


def has_label(ticket: Issue, name: str) -> bool:
    """Return whether the ticket holds the label, the names compared without case."""
    return any(same_name(label["name"], name) for label in ticket["labels"]["nodes"])


def waits(ticket: Issue) -> bool:
    """Return whether the ticket has the label of a ticket that waits for an OK."""
    return has_label(ticket, WAITING_LABEL)


def same_name(one: str, other: str) -> bool:
    """Return whether two label names are the same, compared without case."""
    return one.casefold() == other.casefold()


def where(cfg: config.Config) -> tuple[str, str]:
    """Return the Linear team key and the Linear project of the config."""
    return config.value(cfg, "Linear team"), config.value(cfg, "Linear project")


def github_place(cfg: config.Config) -> tuple[str, str]:
    """Return the GitHub repo and the base branch of the config."""
    return config.value(cfg, "GitHub repo"), config.value(cfg, "Base branch")


def update_issue(ticket: Issue, change: dict[str, Any]) -> None:
    """Change the fields of a ticket, such as its state, labels, or milestone."""
    gql(
        "mutation UpdateIssue($id: String!, $input: IssueUpdateInput!) "
        "{ issueUpdate(id: $id, input: $input) { success } }",
        {"id": ticket["id"], "input": change},
    )


def one_line(name: str, value: str) -> str:
    """Return a value with text on one line, or refuse it, naming it as `name`."""
    if not value.strip() or "\n" in value or "\r" in value:
        message = f"{name} is empty or holds a newline"
        raise CliError(message)
    return value.strip()


def choice(name: str, value: str | None, allowed: tuple[str, ...]) -> str:
    """Return a value that is one of the allowed ones, or refuse it."""
    if value not in allowed:
        message = f"--{name} must be one of {', '.join(allowed)}, not {value!r}"
        raise CliError(message)
    return str(value)
