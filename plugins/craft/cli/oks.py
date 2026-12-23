# Copyright (C) 2026 Theo van Oostrum
"""`craft oks` and `craft unwait`: the tickets that wait for the owner's OK.

A waiting ticket has the label `waits-for-ok`. The waiting tickets of one
milestone are one group, and those without a milestone are another. The tickets
to try of a group are the tickets of its milestone that block a waiting ticket
and do not have the label. The owner can say OK when none of them is open.
"""

import argparse
from typing import Any

import config
from command import (
    CANCELED_TYPE,
    DONE_TYPE,
    WAITING_LABEL,
    WAITS,
    CliError,
    Issue,
    by_number,
    comments,
    elsewhere,
    known,
    milestone,
    open_blockers,
    out,
    read_pages,
    same_name,
    show,
    state_id,
    update_issue,
    waits,
    where,
)
from linear import gql

BACKLOG = "Backlog"
TODO = "Todo"
ASKED = "🤖 ok: asked"
# The state types of a ticket that nobody will build.
DROPPED_TYPES = (CANCELED_TYPE, "duplicate")
CLOSED_TYPES = (DONE_TYPE, *DROPPED_TYPES)
TICKET = (
    "id identifier title url state { name type } projectMilestone { name } "
    f"project {{ name }} {WAITS} "
    "inverseRelations(first: 50) { nodes { id type issue { identifier title url "
    f"completedAt state {{ name type }} projectMilestone {{ name }} {WAITS} }} }} }}"
)
WAITING = (
    "query Waiting($team: String!, $project: String!, $label: String!, "
    "$closed: [String!]!, $first: Int!, $after: String) { "
    "issues(first: $first, after: $after, filter: { "
    "team: { key: { eq: $team } }, project: { name: { eq: $project } }, "
    "labels: { some: { name: { eqIgnoreCase: $label } } }, "
    "state: { type: { nin: $closed } } }) "
    f"{{ nodes {{ {TICKET} }} pageInfo {{ hasNextPage endCursor }} }} }}"
)
WAITING_TICKET = (
    "query WaitingTicket($id: String!) { issue(id: $id) "
    f"{{ {TICKET} team {{ key states(first: 50) {{ nodes {{ id name }} }} }} }} }}"
)
# Tickets per page of `Waiting`, within Linear's complexity limit of 10,000.
WAITING_PAGE = 25


def blockers(ticket: Issue) -> dict[str, Issue]:
    """Return the tickets of the same milestone that block a ticket.

    The key of each one is the id of its relation.
    """
    return {
        r["id"]: r["issue"]
        for r in ticket["inverseRelations"]["nodes"]
        if r["type"] == "blocks" and milestone(r["issue"]) == milestone(ticket)
    }


def summaries(tickets: list[Issue]) -> list[dict[str, str]]:
    """Return the key, title, and URL of each ticket."""
    return [
        {"key": t["identifier"], "title": t["title"], "url": t["url"]} for t in tickets
    ]


def asked_since(waiting: list[Issue], since: str) -> bool:
    """Return whether a waiting ticket has a newer `🤖 ok: asked` comment."""
    return any(
        c["body"].startswith(ASKED) and c["createdAt"] > since
        for ticket in waiting
        for c in comments(ticket["identifier"])
    )


def to_try(waiting: list[Issue]) -> list[Issue]:
    """Return the tickets to try of a group, by number."""
    held = {b["identifier"]: b for t in waiting for b in blockers(t).values()}
    return sorted((b for b in held.values() if not waits(b)), key=by_number)


def group(name: str | None, waiting: list[Issue]) -> dict[str, Any]:
    """Return what `craft oks` prints for the waiting tickets of a milestone."""
    held = to_try(waiting)
    waits_for = [b for b in held if b["state"]["type"] not in CLOSED_TYPES]
    tried = [b for b in held if b["state"]["type"] == DONE_TYPE]
    since = max((b["completedAt"] for b in tried), default=None)
    return {
        "milestone": name,
        "waiting": summaries(waiting),
        "waits_for": summaries(waits_for),
        "tried": summaries(tried),
        "pending": bool(tried) and not waits_for,
        "since": since,
        "asked": since is not None and asked_since(waiting, since),
    }


def cmd_oks(_: argparse.Namespace) -> None:
    """Print each group of tickets that waits for the owner's OK."""
    team, project = where(config.read())
    variables = {
        "team": team,
        "project": project,
        "label": WAITING_LABEL,
        "closed": CLOSED_TYPES,
    }
    held = read_pages(WAITING, variables, WAITING_PAGE, ("issues",))
    groups: dict[str | None, list[Issue]] = {}
    for ticket in sorted(held, key=by_number):
        groups.setdefault(milestone(ticket), []).append(ticket)
    show([group(name, waiting) for name, waiting in groups.items()])


def releasable(key: str) -> Issue:
    """Return a ticket of the project, or refuse one that cannot go to Todo."""
    ticket = known(key, "ticket", WAITING_TICKET)
    reason = elsewhere(ticket, where(config.read())[1])
    state = ticket["state"]["name"]
    if reason is None and waits(ticket) and state not in {BACKLOG, TODO}:
        reason = f"{ticket['identifier']} is in {state}, not {BACKLOG} or {TODO}"
    if reason is not None:
        raise CliError(reason)
    return ticket


def cmd_unwait(args: argparse.Namespace) -> None:
    """Move a waiting ticket to Todo, without its label and its dropped blockers.

    The line names each blocker that is not Done. A ticket without the label
    gets no write.
    """
    ticket = releasable(args.key)
    state = ticket["state"]["name"]
    if waits(ticket):
        state = TODO
        change = {
            "removedLabelIds": [
                label["id"]
                for label in ticket["labels"]["nodes"]
                if same_name(label["name"], WAITING_LABEL)
            ],
            "stateId": state_id(ticket, state),
        }
        dropped = [
            relation
            for relation, blocker in blockers(ticket).items()
            if blocker["state"]["type"] in DROPPED_TYPES
        ]
        for relation in dropped:
            gql(
                "mutation DeleteRelation($id: String!) "
                "{ issueRelationDelete(id: $id) { success } }",
                {"id": relation},
            )
        nodes = ticket["inverseRelations"]["nodes"]
        ticket["inverseRelations"]["nodes"] = [
            r for r in nodes if r["id"] not in dropped
        ]
        update_issue(ticket, change)
    left = open_blockers(ticket)
    blocked = f", blocked by {', '.join(left)}" if left else ""
    out(f"{ticket['identifier']}: {state}{blocked}")
