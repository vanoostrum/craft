#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""The `craft` CLI: the work of a craft step that has one right answer.

Usage: craft.py <command> [options]; `craft.py --help` lists the commands.

Every command reads `.claude/craft.md` at the root of the git checkout. A read
prints JSON on stdout, a write prints one line, and an error goes to stderr.
Exit 0 is done, 1 is refused or a Linear error, and 2 is a usage error that
`argparse` finds: an unknown command, an unknown option, or a missing argument.
The CLI checks every value itself, after parsing, and exits 1 on a bad one.
"""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import config
import logs
from linear import LinearError, gql

TODO = "Todo"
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

type Issue = dict[str, Any]


class CliError(Exception):
    """The CLI refused a command."""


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
    gql(
        "mutation UpdateIssue($id: String!, $input: IssueUpdateInput!) "
        "{ issueUpdate(id: $id, input: $input) { success } }",
        {"id": ticket["id"], "input": {"stateId": states[state]}},
    )


def slug(title: str) -> str:
    """Return the branch slug of a title: lowercase words joined by `-`."""
    words = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return words[:SLUG_LENGTH].strip("-") or "ticket"


def git(*args: str) -> str:
    """Run git here; return its output, or fail with git's message."""
    done = subprocess.run(  # noqa: S603 - git with the CLI's own arguments.
        ["git", *args],  # noqa: S607 - git is on PATH in every session.
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise CliError(done.stderr.strip() or f"git {args[0]} failed")
    return done.stdout.strip()


def has_ref(ref: str) -> bool:
    """Return whether the checkout has this ref."""
    try:
        git("rev-parse", "--verify", "--quiet", ref)
    except CliError:
        return False
    return True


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
    except CliError as error:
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
    """Post `🤖 <step>: <result> — <line>`, with an optional body below it."""
    head = {"step": args.step, "result": args.result, "line": args.line}
    for name, text in head.items():
        if not text.strip() or "\n" in text or "\r" in text:
            message = f"<{name}> is empty or holds a newline"
            raise CliError(message)
    comment = f"🤖 {args.step}: {args.result} — {args.line}"
    if args.body_file is not None:
        comment += "\n\n" + read_body(args.body_file)
    ticket = issue(args.key)
    gql(
        "mutation CreateComment($input: CommentCreateInput!) "
        "{ commentCreate(input: $input) { success } }",
        {"input": {"issueId": ticket["id"], "body": comment}},
    )
    out(f"Commented on {ticket['identifier']}")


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


def overturns(decision: str) -> Callable[[list[logs.Entry]], None]:
    """Return a check that an `overturned` decision names an existing entry."""

    def check(held: list[logs.Entry]) -> None:
        named = {int(n) for n in re.findall(r"#(\d+)", decision)}
        if not named & {e["n"] for e in held}:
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
    for name in ("key", "step", "result", "line"):
        comment.add_argument(name)
    comment.add_argument("--body-file")
    comment.set_defaults(run=cmd_comment)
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
    except LinearError as error:
        sys.stderr.write(f"craft: Linear refused: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
