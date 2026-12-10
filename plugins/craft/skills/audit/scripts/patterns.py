#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Find the patterns of an audit, and how the measures of earlier proposals moved.

Usage:
  patterns.py find <scores.md> [<previous report>]
  patterns.py moved --ran <rubric names, comma-separated> <proposals.json> <scores.md>

`scores.md` is the `## Scores` section that `scores.py` printed. The previous
report is the previous audit report's Markdown, as printed or as Linear returns
it.

`find` prints one line per pattern, in the kind order `process logic`, `check`,
`trend`, and within a kind in table order:

    <kind> | <rubric> | <rubric version> | <craft version> | <item> | <value> | <why>

- `process logic`: a check judged once per craft version, with the result
  fail or partial, at any craft version. It gives one line per rubric, rubric
  version, and item: the line names the newest craft version with fail or
  partial and its result, and keeps that row's place in table order. Its why
  lists each failing craft version, newest first, separated by `; `, such as
  `partial at craft version 2.9.1; fail at craft version 2.8.0`.
- `check`: a per-ticket check whose audit-wide row (craft version `all`) has 3
  or more tickets with fail or partial.
- `trend`: an audit-wide measure value or escape row that is higher than at the
  last audit, when the previous report's same row was also higher than its own
  last audit. This row and the previous report's row each need Judged of at
  least 3, and all three values must be numbers. The Phase score and check rows
  give no trend, and neither does a value that does not judge the craft
  process: `Finding labels: pre-existing`.

It prints nothing when there is no pattern.

`moved` reads the earlier proposals, a JSON list with one entry per proposal:

    [{"ticket": "CRAFT-101", "title": "Make craft:review read the callers",
      "state": "Backlog", "released": null, "rubric": "Review",
      "rubric_version": "2", "item": "Design and maintainability",
      "value_at_proposal": "0.40"}]

`released` is the craft version of the first release that holds the proposal's
change, or null. It may have a leading `v`, such as `v2.10.0`: `moved` drops one
leading `v` before it compares versions, and shows `released` as written.
`--ran` names the rubric titles of `## Scores` that ran, such as
`Review,Build`; `No rubric` always counts as run. It prints a table with one
row per proposal: Ticket, Title, State, Released in, Measure, Value at
proposal, Value now, and Moved. Value now is this audit's audit-wide row, or for
a check judged once per craft version the row of the newest craft version. For
a released proposal of such a check, only craft versions at or after
`released` count, by version order, so 2.10.0 is after 2.9.2; with none, Value
now is `no data (no result since release)` and Moved is `no data`. Else
`no data (rubric not run)`, `no data (rubric version changed)`, or `no data`.
Moved is `not released` before a release, else `better`, `worse`, or `same`
(higher is worse for a measure or an escape rate, lower is worse for a check,
and fail is worse than partial, partial worse than pass), or `no data` when a
value is not a number or a result, or does not judge the craft process.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from escapes import read
from scores import (
    ALL,
    DASH,
    NO_RUBRIC,
    score_rows,
    table_header,
    table_row,
    version_order,
)

MIN_FAILING = 3
MIN_JUDGED = 3
RANK = {"fail": 0, "partial": 1, "pass": 2}
COUNTS = re.compile(r"^(\d+)/(\d+)/(\d+)$")
NO_DATA = "no data"
COLUMNS = (
    "Ticket",
    "Title",
    "State",
    "Released in",
    "Measure",
    "Value at proposal",
    "Value now",
    "Moved",
)


# Measure values that count something other than the craft process, so a rise
# is neither better nor worse: the Review rubric's pre-existing bugs.
UNJUDGED = ("Finding labels: pre-existing",)


@dataclass(frozen=True)
class Row:
    """One row of a `## Scores` table."""

    rubric: str
    rubric_version: str
    craft_version: str
    item: str
    judged: str
    value: str
    counts: str
    last: str

    @property
    def per_version(self) -> bool:
        """A check judged once per craft version, such as Process logic."""
        return self.judged == DASH

    @property
    def check(self) -> bool:
        """A per-ticket check or the Phase score: it has pass/partial/fail counts."""
        return COUNTS.match(self.counts) is not None

    @property
    def key(self) -> tuple[str, str, str, str]:
        """The rubric, rubric version, craft version, and item."""
        return (self.rubric, self.rubric_version, self.craft_version, self.item)

    def line(self, kind: str, why: str) -> str:
        """Return the pattern line of this row."""
        return " | ".join((kind, *self.key, self.value, why))


def rows(text: str) -> list[Row]:
    """Return the rows of the `## Scores` table in `text`, in table order."""
    found: list[Row] = []
    for row in score_rows(text):
        try:
            found.append(
                Row(
                    row["Rubric"],
                    row["Rubric version"],
                    row["Craft version"],
                    row["Item"],
                    row["Judged"],
                    row["Value"],
                    row["Pass/partial/fail"],
                    row["At last audit"],
                )
            )
        except KeyError:
            # A report in another format, such as CRAFT-85's, has no such rows.
            return []
    return found


def value(text: object) -> float | None:
    """Return a cell as a number, or None for a dash, no data, or a result."""
    try:
        return float(str(text))
    except ValueError:
        return None


def judged(row: Row) -> bool:
    """Whether a row's Judged is at least 3."""
    count = value(row.judged)
    return count is not None and count >= MIN_JUDGED


def failing(row: Row) -> bool:
    """Whether a check judged once per craft version fails or is partial."""
    return row.per_version and row.value in ("fail", "partial")


def process_logic(now: list[Row]) -> list[str]:
    """Return one Process logic line per rubric, rubric version, and item.

    The line names the newest craft version with fail or partial and keeps its
    place in table order; Why lists each failing version, newest first.
    """
    groups: dict[tuple[str, str, str], list[Row]] = {}
    for row in filter(failing, now):
        groups.setdefault((row.rubric, row.rubric_version, row.item), []).append(row)
    newest: dict[Row, list[Row]] = {}
    for group in groups.values():
        ordered = sorted(
            group, key=lambda row: version_order(row.craft_version), reverse=True
        )
        newest[ordered[0]] = ordered
    return [
        row.line(
            "process logic",
            "; ".join(
                f"{each.value} at craft version {each.craft_version}"
                for each in newest[row]
            ),
        )
        for row in now
        if row in newest
    ]


def check(row: Row) -> str | None:
    """Return the why of a check pattern, or None."""
    match = COUNTS.match(row.counts)
    if row.craft_version != ALL or row.item == "Phase score" or match is None:
        return None
    failing = int(match[2]) + int(match[3])
    if failing < MIN_FAILING:
        return None
    return f"{failing} of {row.judged} tickets fail or partial"


def can_trend(row: Row) -> bool:
    """Whether a row can give a trend: an audit-wide measure or escape row."""
    audit_wide = row.craft_version == ALL and not row.per_version
    return audit_wide and not row.check and row.item not in UNJUDGED


def trend(row: Row, previous: dict[tuple[str, str, str, str], Row]) -> str | None:
    """Return the why of a trend pattern, or None."""
    if not can_trend(row):
        return None
    before = previous.get(row.key)
    if before is None or not judged(row) or not judged(before):
        return None
    oldest, last, now = value(before.last), value(before.value), value(row.value)
    if oldest is None or last is None or now is None or not oldest < last < now:
        return None
    return f"worse two audits in a row: {before.last}, {before.value}, {row.value}"


def find(now: list[Row], previous: list[Row]) -> list[str]:
    """Return the pattern lines, in kind order, then table order."""
    earlier = {row.key: row for row in previous}
    finders = (
        ("check", check),
        ("trend", lambda row: trend(row, earlier)),
    )
    return process_logic(now) + [
        row.line(kind, why)
        for kind, finder in finders
        for row in now
        if (why := finder(row)) is not None
    ]


def release_version(released: object) -> str:
    """Return a release's craft version with one leading `v` dropped."""
    return str(released).removeprefix("v")


def at_or_after(version: str, release: str) -> bool:
    """Whether a craft version is the release or newer, by number."""
    return max((version, release), key=version_order) == version


def per_version_value(per_version: list[Row], released: object) -> str:
    """Return the newest per-version value, at or after the release when released."""
    if released is not None:
        release = release_version(released)
        per_version = [
            row for row in per_version if at_or_after(row.craft_version, release)
        ]
        if not per_version:
            return f"{NO_DATA} (no result since release)"
    newest = max(per_version, key=lambda row: version_order(row.craft_version))
    return newest.value


def version_rows(now: list[Row], rubric: str, version: str) -> list[Row] | None:
    """Return the rows of a rubric version, or None when the rubric changed version."""
    of_rubric = [row for row in now if row.rubric == rubric]
    same = [row for row in of_rubric if row.rubric_version == version]
    return None if of_rubric and not same else same


def item_value(matching: list[Row], released: object) -> str:
    """Return the value of an item's rows: per craft version, else audit-wide."""
    per_version = [row for row in matching if row.per_version]
    if per_version:
        return per_version_value(per_version, released)
    audit_wide = [row for row in matching if row.craft_version == ALL]
    return audit_wide[0].value if audit_wide else NO_DATA


def value_now(proposal: dict[str, object], now: list[Row], ran: set[str]) -> str:
    """Return the Value now of one earlier proposal."""
    rubric, version, item = (
        str(proposal["rubric"]),
        str(proposal["rubric_version"]),
        str(proposal["item"]),
    )
    if rubric != NO_RUBRIC and rubric not in ran:
        return "no data (rubric not run)"
    same = version_rows(now, rubric, version)
    if same is None:
        return "no data (rubric version changed)"
    return item_value([row for row in same if row.item == item], proposal["released"])


def moved_value(before: object, now: str, *, check: bool) -> str:
    """Return better, worse, same, or no data: higher is worse unless a check."""
    if str(before) in RANK and now in RANK:
        old, new = RANK[str(before)], RANK[now]
    else:
        old_number, new_number = value(before), value(now)
        if old_number is None or new_number is None:
            return NO_DATA
        old, new = (old_number, new_number) if check else (-old_number, -new_number)
    if new == old:
        return "same"
    return "better" if new > old else "worse"


def moved(proposals: list[dict[str, object]], now: list[Row], ran: set[str]) -> str:
    """Return the table of the earlier proposals."""
    lines = table_header(list(COLUMNS))
    for proposal in proposals:
        current = value_now(proposal, now, ran)
        rubric, version = str(proposal["rubric"]), str(proposal["rubric_version"])
        measure = f"{rubric}: " if version == DASH else f"{rubric} {version}: "
        is_check = any(
            row.check
            for row in now
            if (row.rubric, row.rubric_version, row.item)
            == (rubric, version, proposal["item"])
        )
        released = proposal["released"]
        if released is None:
            movement = "not released"
        elif proposal["item"] in UNJUDGED:
            movement = NO_DATA
        else:
            movement = moved_value(
                proposal["value_at_proposal"], current, check=is_check
            )
        cells_ = (
            str(proposal["ticket"]),
            str(proposal["title"]),
            str(proposal["state"]),
            DASH if released is None else str(released),
            f"{measure}{proposal['item']}",
            str(proposal["value_at_proposal"]),
            current,
            movement,
        )
        lines.append(table_row(list(cells_)))
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    """Run a command, or print the usage text and exit 2."""
    args = argv[1:]
    if args[:1] == ["find"] and len(args) in (2, 3):
        now = rows(Path(args[1]).read_text(encoding="utf-8"))
        previous = (
            rows(Path(args[2]).read_text(encoding="utf-8")) if len(args) == 3 else []  # noqa: PLR2004 - find, scores, previous.
        )
        lines = find(now, previous)
        sys.stdout.write("".join(f"{line}\n" for line in lines))
        return 0
    if args[:2] == ["moved", "--ran"] and len(args) == 5:  # noqa: PLR2004 - the usage.
        ran = {name.strip() for name in args[2].split(",") if name.strip()}
        proposals = read(args[3])
        now = rows(Path(args[4]).read_text(encoding="utf-8"))
        sys.stdout.write(moved(proposals, now, ran))
        return 0
    sys.stderr.write(f"{__doc__}\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
