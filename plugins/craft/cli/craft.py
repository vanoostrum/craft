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
import re
import sys
from collections.abc import Callable

import config
import github
import logs
import shipped
import sweep
import tickets
import uploads
from command import (
    DONE_TYPE,
    RELATIONS,
    CliError,
    Issue,
    choice,
    comments,
    elsewhere,
    github_place,
    has_label,
    issue,
    misplaced,
    one_line,
    out,
    post_comment,
    read_body,
    read_pages,
    show,
    update_issue,
    where,
)
from linear import LinearError
from repo import GitError, git, has_ref

TODO = "Todo"
BUILDING = "Building"
NO_PRIORITY = 0
SLUG_LENGTH = 50
READY = (
    "query Ready($team: String!, $project: String!, $state: String!, "
    "$first: Int!, $after: String) { issues(first: $first, after: $after, "
    "filter: { team: { key: { eq: $team } }, "
    "project: { name: { eq: $project } }, state: { name: { eq: $state } } }) "
    "{ nodes { identifier title description url priority priorityLabel "
    f"{RELATIONS} }} pageInfo {{ hasNextPage endCursor }} }} }}"
)
# Tickets per page of `Ready`: one page of 50 costs 8582 of Linear's complexity limit
# of 10,000.
READY_PAGE = 50

RETRY = re.compile(r"^🤖 build: retry (\d+) of 4\b")
# A comment after which the failed attempts count from 0 again.
RESETS = ("🤖 build: escalated — spec approach", "🤖 resume:")
NONE_YET = "none yet"
HARD_GATE = "hard-gate"
# The Linear project of craft's shared and profile rules, as `craft:rules` says.
RULES_PROJECT = "Craft"


class UnmetChecksError(Exception):
    """`craft merge` found checks that do not hold; one line per check."""

    def __init__(self, lines: list[str]) -> None:
        """Keep the lines `<keyword>: <why>`."""
        super().__init__("; ".join(lines))
        self.lines = lines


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
    todo = read_pages(READY, variables, READY_PAGE, ("issues",))
    ready = sorted((t for t in todo if not open_blockers(t)), key=priority_order)
    show(
        [
            {
                "key": t["identifier"],
                "title": t["title"],
                "priority": t["priorityLabel"],
                "url": t["url"],
                "criteria": tickets.has_criteria(t["description"]),
            }
            for t in ready
        ]
    )


def refusal(ticket: Issue, project: str) -> str | None:
    """Return why `craft start` refuses a ticket, or None."""
    reason = misplaced(ticket, TODO, project)
    if reason is not None:
        return reason
    blockers = open_blockers(ticket)
    if blockers:
        return f"{ticket['identifier']} is blocked by {', '.join(blockers)}, not Done"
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
    post_comment(ticket, comment)
    out(f"Commented on {ticket['identifier']}")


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
        if not logs.named(decision) & {e["n"] for e in held}:
            message = f"an overturned decision names no #<n> of {logs.DECISION.title}"
            raise CliError(message)

    return check


def cmd_log_decision(args: argparse.Namespace) -> None:
    """Append a decision to the Decision log."""
    values = decision_values(args)
    check = overturns(args.decision) if values["kind"] == "overturned" else None
    n = logs.append(where(config.read()), logs.DECISION, values, check)
    out(f"{logs.DECISION.title} #{n}")


def fix_check(key: str, cfg: config.Config) -> Callable[[logs.Entry], None]:
    """Return a check that a fix key may go into an entry.

    The key must name a ticket of the config's Linear project or of the Linear
    project `Craft`, and the entry must be `open`, with no other fix key.
    """
    project = where(cfg)[1]
    reason = elsewhere(issue(key), project)
    if reason is not None and elsewhere(issue(key), RULES_PROJECT) is not None:
        message = f"{reason} or {RULES_PROJECT}"
        raise CliError(message)

    def check(entry: logs.Entry) -> None:
        n = entry["n"]
        if entry["status"] != logs.OPEN:
            message = f"{logs.FINDING.title} #{n} is {entry['status']}, not open"
            raise CliError(message)
        if entry["fix"] not in {None, key}:
            message = f"{logs.FINDING.title} #{n} already has fix {entry['fix']}"
            raise CliError(message)

    return check


def change_finding(args: argparse.Namespace) -> None:
    """Change the status or the fix key of a Findings log entry, or both."""
    if args.status is None and args.fix is None:
        message = "give --status or --fix with --entry"
        raise CliError(message)
    if not str(args.entry).isdigit():
        message = f"--entry must be a number, not {args.entry!r}"
        raise CliError(message)
    n = int(args.entry)
    values: dict[str, str] = {}
    if args.status is not None:
        values["status"] = choice("status", args.status, logs.STATUSES)
    cfg = config.read()
    check = None
    if args.fix is not None:
        key = one_line("--fix", str(args.fix)).upper()
        check = fix_check(key, cfg)
        held = logs.finding(logs.find(*where(cfg), logs.FINDING).lines, n)[1]
        check(held)
        if held["fix"] == key and "status" not in values:
            out(f"{logs.FINDING.title} #{n}: fix {key}")
            return
        values["fix"] = key
    logs.change(where(cfg), n, values, check)
    out(
        f"{logs.FINDING.title} #{n}: "
        + ", ".join(
            values["status"] if k == "status" else f"fix {v}" for k, v in values.items()
        )
    )


def cmd_log_finding(args: argparse.Namespace) -> None:
    """Append a finding to the Findings log, or change one."""
    adding = {"source": args.source, "label": args.label, "what": args.what}
    changing = (args.entry, args.status, args.fix)
    if any(v is not None for v in changing):
        if any(v is not None for v in adding.values()) or args.entry is None:
            message = (
                "give --entry with --status or --fix, "
                "and no --source, --label, or --what"
            )
            raise CliError(message)
        change_finding(args)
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
    filters = {"kind": args.kind, "status": args.status, "fix": args.fix}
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
    project = where(cfg)[1]
    if logs.project_approved(where(cfg)):
        return None
    return f"the {logs.DECISION.title} has no merge approval for {project}"


def unmet_hard_gate(cfg: config.Config, key: str) -> str | None:
    """Return why the Decision log has no merge approval for the ticket, or None."""
    if any(e["ticket"].upper() == key for e in logs.approvals(where(cfg))):
        return None
    return (
        f"{key} has the {HARD_GATE} label "
        f"and the {logs.DECISION.title} has no merge approval for {key}"
    )


def unmet(cfg: config.Config, key: str, pull: github.Pull) -> list[str]:
    """Return a line `<keyword>: <why>` for each of the four checks that fails.

    A ticket with the `hard-gate` label gets the `hard gate` check in place of
    the `approval` check.
    """
    repo, base = github_place(cfg)
    sha = pull["head"]["sha"]
    names = required_checks(cfg, repo, sha)
    found = {
        "checks": (
            "Required CI checks is `none yet` at the PR head"
            if names is None
            else github.unmet_checks(repo, sha, names)
        ),
        "review": github.unmet_review(repo, pull),
    }
    if has_label(issue(key), HARD_GATE):
        found["hard gate"] = unmet_hard_gate(cfg, key)
    else:
        found["approval"] = unmet_approval(cfg)
    found["base"] = github.unmet_base(repo, base, sha, config.parts(cfg))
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
    lines = unmet(cfg, key, pull)
    if lines:
        raise UnmetChecksError(lines)
    try:
        out(github.squash(repo, pull, key))
    except github.GitHubError as error:
        message = f"refused: {error}"
        raise CliError(message) from error


def add_ticket_commands(top: argparse.ArgumentParser) -> None:
    """Add `create` and `update` to the parser of `craft ticket`."""
    ticket = top.add_subparsers(dest="ticket_command", required=True)
    create = ticket.add_parser("create")
    create.add_argument("--title", required=True)
    create.add_argument("--body-file", required=True)
    create.add_argument("--parent")
    create.add_argument("--blocked-by", action="append", default=[])
    create.add_argument("--label", action="append", default=[])
    create.add_argument("--milestone")
    create.add_argument("--priority")
    create.set_defaults(run=tickets.cmd_ticket_create)
    rewrite = ticket.add_parser("update")
    rewrite.add_argument("key")
    rewrite.add_argument("--body-file", required=True)
    rewrite.set_defaults(run=tickets.cmd_ticket_update)


def parser() -> argparse.ArgumentParser:
    """Return the command line parser."""
    top = argparse.ArgumentParser(prog="craft", description=__doc__.split("\n")[0])
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("config").set_defaults(run=cmd_config)
    commands.add_parser("next").set_defaults(run=cmd_next)
    commands.add_parser("sweep").set_defaults(run=sweep.cmd_sweep)
    check = commands.add_parser("uploads").add_subparsers(
        dest="uploads_command", required=True
    )
    check.add_parser("check").set_defaults(run=uploads.cmd_uploads_check)
    check.choices["check"].add_argument("--day")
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
    for name, run in (("pr", cmd_pr), ("shipped", shipped.cmd_shipped)):
        command = commands.add_parser(name)
        command.add_argument("key")
        command.add_argument("--body-file", required=True)
        command.set_defaults(run=run)
    for name, run in (("attempts", cmd_attempts), ("merge", cmd_merge)):
        command = commands.add_parser(name)
        command.add_argument("key")
        command.set_defaults(run=run)
    add_label = commands.add_parser("label")
    add_label.add_argument("key")
    add_label.add_argument("name")
    add_label.set_defaults(run=tickets.cmd_label)
    add_ticket_commands(commands.add_parser("ticket"))
    log = commands.add_parser("log").add_subparsers(dest="log_command", required=True)
    decision = log.add_parser("decision")
    for name in ("--ticket", "--kind", "--decision"):
        decision.add_argument(name, required=True)
    decision.add_argument("--confidence")
    decision.add_argument("--stakes")
    decision.set_defaults(run=cmd_log_decision)
    finding = log.add_parser("finding")
    for name in ("--source", "--label", "--what", "--entry", "--status", "--fix"):
        finding.add_argument(name)
    finding.set_defaults(run=cmd_log_finding)
    read = log.add_parser("read")
    read.add_argument("log")
    for name in ("--ticket", "--kind", "--status", "--fix"):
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
