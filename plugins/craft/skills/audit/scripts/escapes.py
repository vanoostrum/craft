#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Find the fix PR candidates and the gate spans with feedback, for the escape judge.

Usage:
    escapes.py candidates <prs.json> <searched.txt> <window start> <window end>
    escapes.py gates <linear comments.json> <pr comments.json> <merged_at>
        [--after <time>]
    escapes.py listed <ticket> <report.md>...

`candidates` reads the merged PRs of one project from `prs.json`, a list of
`{"number", "title", "merged_at", "files"}` with `files` the changed paths, and
the PR numbers of the searched tickets from `searched.txt`, one per line. A fix
PR candidate of a searched PR is another PR that merged in the window (from its
start, up to but not at its end), after the searched PR and at most 14 days
after it, and changes at least one of its files. Any title counts. It prints
one line per candidate, `<ticket PR> <candidate PR> <shared paths>`, with the
shared paths comma-separated, in the order of `searched.txt`, then by merge
time. A searched PR that is not in `prs.json` gets no candidate.

`gates` reads the ticket's Linear comments (`createdAt`, `body`) and the PR's
issue comments, as `gh api repos/<repo>/issues/<n>/comments` returns them. A
gate span runs from a `🤖 Gate: <gate>` comment, or an old `🤖 Pass: <gate>`,
to the next `🤖 Approved: <gate>`, the next gate comment for the same gate, or
`<merged_at>`, whichever comes first. Its feedback is each owner comment (no
`🤖`) that is not only "approve", each `🤖 fix:` comment, and each PR comment
in the span. It prints each span with feedback, after a line
`== <gate> gate: <start> to <end> ==`, with each comment after a line
`-- <time> <source> --`. A span with no feedback is not printed. Each comment
counts once: in the latest span that is open at its time. With `--after
<time>`, the merge of the ticket's PR that an earlier audit report lists, only
feedback from after that time counts, because the earlier audit counted the
rest. The PR comments may come from every PR of the ticket.

`listed` reads earlier audit reports, as Markdown, and prints
`<repository> <PR>` for each row of a `## Tickets` table that lists the ticket
as "audited" or "not in this phase", once each, in the order of the reports.
It prints nothing for a ticket that no report lists that way.
"""

import json
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

LOOK_BACK = timedelta(days=14)
GATE = re.compile(r"\A🤖 (?:Gate|Pass): (\w+)")
APPROVED = re.compile(r"\A🤖 Approved: (\w+)")
FIX = "🤖 fix:"
CRAFT = "🤖"
APPROVE = re.compile(r"\A\s*approve[.!]?\s*\Z", re.IGNORECASE)

type Json = dict[str, Any]  # Parsed JSON from GitHub, Linear, or the audit.


def usage(doc: str | None) -> int:
    """Print `doc`, the usage of a script, and exit 2."""
    sys.stderr.write(f"{doc}\n")
    return 2


def run_command(
    commands: Mapping[str, Callable[[list[str]], int]], argv: list[str], doc: str | None
) -> int:
    """Run the command that `argv[1]` names, or print the usage `doc` and exit 2."""
    command = commands.get(argv[1]) if len(argv) > 1 else None
    return command(argv[2:]) if command else usage(doc)


def when(text: str) -> datetime:
    """Return an ISO 8601 time, such as `2026-03-11T10:00:00Z`."""
    return datetime.fromisoformat(text)


def candidates(prs: list[Json], searched: list[int], start: str, end: str) -> str:
    """Return the candidate lines of the searched PRs."""
    window = (when(start), when(end))
    by_number = {int(str(pr["number"])): pr for pr in prs}
    merged = sorted(prs, key=lambda pr: (when(str(pr["merged_at"])), pr["number"]))
    lines = []
    for number in searched:
        ticket = by_number.get(number)
        if ticket is None:
            continue
        ticket_at = when(str(ticket["merged_at"]))
        ticket_files = set(map(str, ticket["files"]))
        for pr in merged:
            at = when(str(pr["merged_at"]))
            shared = sorted(ticket_files & set(map(str, pr["files"])))
            if (
                pr["number"] != number
                and window[0] <= at < window[1]
                and ticket_at < at <= ticket_at + LOOK_BACK
                and shared
            ):
                lines.append(f"{number} {pr['number']} {','.join(shared)}\n")
    return "".join(lines)


@dataclass(frozen=True)
class Comment:
    """One comment on the ticket or the PR, in time order."""

    at: datetime
    time: str
    source: str
    body: str


def comments(linear: list[Json], github: list[Json]) -> list[Comment]:
    """Return the Linear and PR comments in time order."""
    found = [
        Comment(
            when(str(c["createdAt"])), str(c["createdAt"]), "Linear", str(c["body"])
        )
        for c in linear
    ]
    for c in github:
        user = c.get("user")
        login = user.get("login", "?") if isinstance(user, dict) else "?"
        time = str(c["created_at"])
        found.append(
            Comment(when(time), time, f"PR comment by {login}", str(c["body"]))
        )
    return sorted(found, key=lambda c: c.at)


def is_feedback(comment: Comment) -> bool:
    """Return whether a comment in a span is feedback."""
    if comment.source != "Linear":
        return True
    if comment.body.startswith(CRAFT):
        return comment.body.startswith(FIX)
    return not APPROVE.match(comment.body)


def span_end(rest: list[Comment], gate: str, merged: Comment) -> Comment:
    """Return the comment that ends a span: approval, re-post, or the merge."""
    for comment in rest:
        if comment.at >= merged.at:
            break
        if comment.source != "Linear":
            continue
        for pattern in (APPROVED, GATE):
            found = pattern.match(comment.body)
            if found and found.group(1) == gate:
                return comment
    return merged


@dataclass(frozen=True)
class Span:
    """One gate span: its gate comment, its position, and the comment that ends it."""

    gate: str
    start: Comment
    index: int
    end: Comment


def spans(ordered: list[Comment], merged: Comment) -> list[Span]:
    """Return the gate spans that start before the merge, in time order."""
    found = []
    for index, comment in enumerate(ordered):
        gate = GATE.match(comment.body) if comment.source == "Linear" else None
        if gate is not None and comment.at < merged.at:
            end = span_end(ordered[index + 1 :], gate.group(1), merged)
            found.append(Span(gate.group(1), comment, index, end))
    return found


def holder(found: list[Span], ordered: list[Comment], index: int) -> Span | None:
    """Return the latest span open at `ordered[index]`, so an item counts once."""
    comment = ordered[index]
    open_spans = [
        span
        for span in found
        if span.index < index and comment.at < span.end.at and comment is not span.end
    ]
    return open_spans[-1] if open_spans else None


def span_feedback(
    found: list[Span], ordered: list[Comment], since: datetime | None
) -> dict[int, list[Comment]]:
    """Return the feedback of each span by its position, from after `since`."""
    feedback: dict[int, list[Comment]] = {}
    for index, comment in enumerate(ordered):
        if not is_feedback(comment) or (since is not None and comment.at <= since):
            continue
        span = holder(found, ordered, index)
        if span is not None:
            feedback.setdefault(span.index, []).append(comment)
    return feedback


def gates(
    linear: list[Json], github: list[Json], merged_at: str, after: str | None = None
) -> str:
    """Return each gate span with feedback, and its comments.

    With `after`, the merge of the ticket's PR that an earlier audit report
    lists, only feedback from after that time counts: the earlier audit counted
    the rest.
    """
    merged = Comment(when(merged_at), merged_at, "merge", "")
    ordered = comments(linear, github)
    found = spans(ordered, merged)
    feedback = span_feedback(found, ordered, None if after is None else when(after))
    lines = []
    for span in found:
        items = feedback.get(span.index, [])
        if items:
            lines.append(
                f"== {span.gate} gate: {span.start.time} to {span.end.time} ==\n"
            )
            lines.extend(f"-- {c.time} {c.source} --\n{c.body}\n" for c in items)
    return "".join(lines)


NOT_IN_PHASE = "not in this phase"
COUNTED = frozenset({"audited", NOT_IN_PHASE})
NUMBER = re.compile(r"\d+")
ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")
SEPARATOR = re.compile(r"^\|(\s*:?-+:?\s*\|)+$")


def cells(line: str) -> list[str]:
    """Return the cells of a table line, with Linear's escapes undone."""
    return [ESCAPED.sub(r"\1", cell).strip() for cell in line.strip()[1:-1].split("|")]


def section(text: str, heading: str) -> str | None:
    """Return the body of the report's `## <heading>` section, or None without it."""
    marker = f"\n## {heading}\n"
    if marker not in f"\n{text}":
        return None
    return f"\n{text}".split(marker, 1)[1].split("\n## ", 1)[0]


def table_rows(text: str) -> list[dict[str, str]]:
    """Return the rows of the Markdown table in `text`, keyed by column."""
    lines = [line.strip() for line in text.splitlines()]
    table = [
        cells(line)
        for line in lines
        if line.startswith("|") and not SEPARATOR.match(line)
    ]
    return [dict(zip(table[0], row, strict=False)) for row in table[1:]]


def listed(ticket: str, reports: list[str]) -> str:
    """Return `<repository> <PR>` for each `## Tickets` row that counted the ticket."""
    key = re.compile(rf"(?<![\w-]){re.escape(ticket)}(?!\d)")
    found: list[str] = []
    for text in reports:
        for row in table_rows(section(text, "Tickets") or ""):
            number = NUMBER.search(row.get("PR", ""))
            if row.get("Status") not in COUNTED or number is None:
                continue
            entry = f"{row.get('Repository')} {number.group()}\n"
            if key.search(row.get("Ticket", "")) is not None and entry not in found:
                found.append(entry)
    return "".join(found)


def read(path: str | Path) -> Any:  # noqa: ANN401 - any JSON value.
    """Return the JSON value of a file. The audit scripts read JSON with it."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def candidates_command(args: list[str]) -> int:
    """Print the fix PR candidates: `<prs.json> <searched.txt> <start> <end>`."""
    if len(args) != 4:  # noqa: PLR2004 - its inputs.
        return usage(__doc__)
    searched = [
        int(line)
        for line in Path(args[1]).read_text(encoding="utf-8").split()
        if line.strip()
    ]
    sys.stdout.write(candidates(read(args[0]), searched, args[2], args[3]))
    return 0


def gates_command(args: list[str]) -> int:
    """Print the gate spans: `<linear> <pr comments> <merged_at> [--after <time>]`."""
    inputs, option = args[:3], args[3:]
    if len(inputs) != 3 or (option and (len(option) != 2 or option[0] != "--after")):  # noqa: PLR2004 - its inputs, and `--after <time>`.
        return usage(__doc__)
    after = option[1] if option else None
    sys.stdout.write(gates(read(inputs[0]), read(inputs[1]), inputs[2], after))
    return 0


def listed_command(args: list[str]) -> int:
    """Print the PRs that earlier reports list: `<ticket> <report.md>...`."""
    if len(args) < 2:  # noqa: PLR2004 - a ticket and a report.
        return usage(__doc__)
    texts = [Path(path).read_text(encoding="utf-8") for path in args[1:]]
    sys.stdout.write(listed(args[0], texts))
    return 0


COMMANDS = {
    "candidates": candidates_command,
    "gates": gates_command,
    "listed": listed_command,
}


def main(argv: list[str]) -> int:
    """Run one command, or print the usage and exit 2."""
    return run_command(COMMANDS, argv, __doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
