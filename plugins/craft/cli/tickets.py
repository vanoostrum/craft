# Copyright (C) 2026 Theo van Oostrum
"""The ticket commands of the `craft` CLI: `craft ticket create`, update, and label.

A ticket body has the ticket format: `## Intent`, then `## Acceptance criteria`,
each with text. Every command checks every value before any write, and a rerun
writes only what is still missing.
"""

import argparse
from dataclasses import dataclass
from typing import Any

import config
from command import (
    ISSUE,
    RELATIONS,
    CliError,
    Issue,
    choice,
    comments,
    elsewhere,
    has_label,
    misplaced,
    one_line,
    out,
    post_comment,
    read_body,
    same_name,
    update_issue,
    where,
)
from linear import LinearError, gql

BACKLOG = "Backlog"
SAVED = "🤖 plan: old description"
SETUP = (
    "query TicketSetup($team: String!, $project: String!) { "
    "teams(first: 1, filter: { key: { eq: $team } }) { nodes { id "
    "states(first: 50) { nodes { id name } } "
    "labels(first: 250) { nodes { id name } } "
    "projects(first: 1, filter: { name: { eq: $project } }) { nodes { id "
    "projectMilestones(first: 250) { nodes { id name } } } } } } }"
)
CHILD = (
    "id identifier title url projectMilestone { name } "
    f"labels(first: 50) {{ nodes {{ name }} }} {RELATIONS}"
)
# Each child holds only its title: with the parts of `CHILD`, 250 children cost
# far more than Linear's complexity limit of 10,000.
PARENT = (
    "query Parent($id: String!) { issue(id: $id) { id identifier "
    "children(first: 250) { nodes { id title } } } }"
)
CHILD_QUERY = f"query Child($id: String!) {{ issue(id: $id) {{ {CHILD} }} }}"
# Linear's priority numbers, by the names that Linear shows.
PRIORITIES = {"No priority": 0, "Urgent": 1, "High": 2, "Medium": 3, "Low": 4}
# The label `part:<name>` names the one part that a ticket changes.
PART_LABEL = "part:"
CRITERIA_HEADING = "## Acceptance criteria"
TICKET_HEADINGS = ["## Intent", CRITERIA_HEADING]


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


def has_criteria(description: str | None) -> bool:
    """Return whether a line of the description is `## Acceptance criteria`."""
    lines = (description or "").split("\n")
    return any(line.rstrip() == CRITERIA_HEADING for line in lines)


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


def label_names(ticket: Issue) -> list[str]:
    """Return the name of each label of the ticket."""
    return [label["name"] for label in ticket["labels"]["nodes"]]


def part_labels(names: list[str]) -> list[str]:
    """Return the label names that name a part, in any case."""
    return [n for n in names if n.casefold().startswith(PART_LABEL)]


def check_part(cfg: config.Config, held: list[str], given: list[str]) -> None:
    """Refuse a label of an unknown part, or of a second part of the ticket.

    `held` holds the names of the labels that the ticket has already.
    """
    asked = part_labels(given)
    known_parts = [PART_LABEL + part["name"] for part in config.parts(cfg)]
    unknown = next((n for n in asked if n not in known_parts), None)
    if unknown is not None:
        listed = ", ".join(known_parts) or "none"
        message = f"`Parts` has no {unknown}, only {listed}"
        raise CliError(message)
    labels = asked + part_labels(held)
    other = next((n for n in labels if not same_name(n, labels[0])), None)
    if asked and other is not None:
        message = f"a ticket has one part, not both {asked[0]} and {other}"
        raise CliError(message)


def new_ticket(args: argparse.Namespace, cfg: config.Config) -> NewTicket:
    """Check every value of `craft ticket create`, and return them."""
    title = one_line("--title", args.title)
    body = checked_body(args.body_file)
    priority = choice("priority", args.priority or "No priority", tuple(PRIORITIES))
    labels = [one_line("--label", n) for n in dict.fromkeys(args.label)]
    milestone = (
        None if args.milestone is None else one_line("--milestone", args.milestone)
    )
    team, project = ticket_place(*where(cfg))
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


def label_id(team: Issue, name: str) -> str:
    """Return the id of a team label, created when the team has none."""
    for label in team["labels"]["nodes"]:
        if label["name"] == name:
            return str(label["id"])
    data = gql(
        "mutation CreateLabel($input: IssueLabelCreateInput!) "
        "{ issueLabelCreate(input: $input) { issueLabel { id } } }",
        {"input": {"teamId": team["id"], "name": name}},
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
    held = label_names(ticket)
    change: dict[str, Any] = {}
    missing = [label_id(new.team, n) for n in new.labels if n not in held]
    if missing:
        change["addedLabelIds"] = missing
    current = (ticket["projectMilestone"] or {}).get("name")
    if new.milestone is not None and current != new.milestone:
        change["projectMilestoneId"] = milestone_id(new, new.milestone)
    if change:
        update_issue(ticket, change)


def cmd_ticket_create(args: argparse.Namespace) -> None:
    """Create a ticket in Backlog, or complete the sub-issue of the same title."""
    cfg = config.read()
    new = new_ticket(args, cfg)
    children = [] if new.parent is None else new.parent["children"]["nodes"]
    same = next((c for c in children if c["title"] == new.title), None)
    ticket = None if same is None else gql(CHILD_QUERY, {"id": same["id"]})["issue"]
    check_part(cfg, [] if ticket is None else label_names(ticket), new.labels)
    if ticket is None:
        ticket = create_issue(new)
    add_blockers(ticket, new)
    add_labels_and_milestone(ticket, new)
    out(f"{ticket['identifier']} {ticket['url']}")


def checked_body(path: str) -> str:
    """Return the body of a body file, or refuse one that breaks the ticket format."""
    body = read_body(path)
    reason = body_refusal(body)
    if reason is not None:
        raise CliError(reason)
    return body


def rewritable(key: str) -> Issue:
    """Return a Backlog ticket of the project, or refuse it."""
    ticket = known(key, "ticket")
    reason = misplaced(ticket, BACKLOG, where(config.read())[1])
    if reason is not None:
        raise CliError(reason)
    return ticket


def save_old_description(ticket: Issue) -> None:
    """Post the old description once, when only a comment can restore it."""
    old = ticket["description"] or ""
    if not old.strip() or body_refusal(old) is None:
        return
    saved = f"{SAVED}\n\n{old}"
    if any(c["body"] == saved for c in comments(ticket["identifier"])):
        return
    post_comment(ticket, saved)


def cmd_ticket_update(args: argparse.Namespace) -> None:
    """Rewrite the text of a Backlog ticket, after saving a craft 2 description."""
    body = checked_body(args.body_file)
    ticket = rewritable(args.key)
    if ticket["description"] != body:
        save_old_description(ticket)
        update_issue(ticket, {"description": body})
    out(f"{ticket['identifier']} {ticket['url']}")


def cmd_label(args: argparse.Namespace) -> None:
    """Add a label to a ticket of the project in any state, names compared without case.

    A ticket that holds the label gets no write. A team label of the same name
    in any case is used; a missing one is created.
    """
    name = one_line("<name>", args.name)
    ticket = known(args.key, "ticket")
    cfg = config.read()
    team_key, project = where(cfg)
    reason = elsewhere(ticket, project)
    if reason is not None:
        raise CliError(reason)
    check_part(cfg, label_names(ticket), [name])
    if not has_label(ticket, name):
        team = ticket_place(team_key, project)[0]
        labels = team["labels"]["nodes"]
        found = next((x for x in labels if same_name(x["name"], name)), None)
        given = label_id(team, name) if found is None else str(found["id"])
        update_issue(ticket, {"addedLabelIds": [given]})
    out(f"{ticket['identifier']}: {name}")
