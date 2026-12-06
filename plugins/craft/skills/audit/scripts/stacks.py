#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""The stacks of the audited tickets, and the stack tables of the audit report.

Usage:
    stacks.py of <craft.md> <files.json>
    stacks.py table [--rubrics <rubrics dir>] <audit.json>
    stacks.py tickets <issues.json> <window start> <window end>

`of` prints the stacks of a ticket as a JSON list: the profile of each changed
file, by the longest `Stacks` path in `craft.md` that holds it, each stack
once. A file under no path is `none`, and so is every file when `Stacks` is
`none` or missing. `files.json` is a JSON list of the PR's changed paths.

`table` prints the **Per stack** table of the Review rubric: one row per stack,
with the tickets that the rubric judged and each value of its measures over
that stack's tickets with data. A value is the mean when the item's
`Aggregate:` line names it, else the median. A ticket counts in the row of each
of its stacks. Each ticket in `audit.json`, as `scores.py` reads it, has
`stacks`, the output of `of`.

`tickets` prints the **Rule change tickets** table. `issues.json` is a JSON list
of the tickets of the `CRAFT` team in every state, each with `title`, `state`,
`createdAt`, and `project`. A ticket counts by its title, in one of four kinds:

- `Change profiles/<stack>.md rule **<name>**`: `profile rule`, per stack;
- `Write the <stack> profile`: `new profile`, per stack;
- `Change engineering.md rule **<name>**`: `shared rule`;
- `Change docs/engineering.md rule **<name>**`: `project rule`, per project.

Each row shows the tickets created in the window, and the tickets open now: in
any state but Done and Canceled. The window times are ISO 8601 in UTC.
"""

import importlib.util
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

from rubric import RUBRICS, Rubric, RubricError, find, parse
from scores import DASH, NOT_IN_PHASE, measure_cells

NONE = "none"
REVIEW = "review"
# The codebase review reads `Stacks` the same way: one parser for both.
MODULES = Path(__file__).resolve().parents[2] / "review/scripts/codebase_modules.py"
KINDS = (
    ("profile rule", re.compile(r"^Change profiles/(\S+)\.md rule \*\*.+\*\*$")),
    ("new profile", re.compile(r"^Write the (\S+) profile$")),
    ("shared rule", re.compile(r"^Change engineering\.md rule \*\*.+\*\*$")),
    ("project rule", re.compile(r"^Change docs/engineering\.md rule \*\*.+\*\*$")),
)
CLOSED = ("Done", "Canceled")

type Json = dict[str, Any]
type Column = tuple[str, str]  # A measure item and one of its values.


def codebase_modules() -> ModuleType:
    """Return the module script of the codebase review, which parses `Stacks`."""
    spec = importlib.util.spec_from_file_location("codebase_modules", MODULES)
    if spec is None or spec.loader is None:
        message = f"cannot load {MODULES}"
        raise ImportError(message)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stacks_of(craft_md: str, files: list[str]) -> list[str]:
    """Return the stacks of a ticket's changed files, each once, sorted."""
    modules = codebase_modules()
    paths = modules.parse_stacks(craft_md)
    return sorted({str(modules.file_profile(path, paths)) for path in files})


def row(cells: list[str]) -> str:
    """Return one table line."""
    return "| " + " | ".join(cells) + " |"


def header(names: list[str]) -> list[str]:
    """Return the heading line and the separator line of a table."""
    return [row(names), "|" + "|".join(" --- " for _ in names) + "|"]


def judged_per_stack(audit: Json) -> dict[str, list[Json]]:
    """Return the measures of each ticket that the Review rubric judged, per stack."""
    judged: dict[str, list[Json]] = {}
    for ticket in audit["tickets"]:
        results = ticket["rubrics"].get(REVIEW, NOT_IN_PHASE)
        if results == NOT_IN_PHASE:
            continue
        if "stacks" not in ticket:
            message = f"{ticket['ticket']} has no stacks: run `stacks.py of`"
            raise KeyError(message)
        for stack in ticket["stacks"]:
            judged.setdefault(stack, []).append(results.get("measures", {}))
    return judged


def value_columns(rubric: Rubric, judged: dict[str, list[Json]]) -> list[Column]:
    """Return each measure value of the judged tickets, in rubric item order."""
    every = [measures for found in judged.values() for measures in found]
    columns = (
        (item.name, value)
        for item in rubric.items
        for measures in every
        for value in measures.get(item.name, {})
    )
    return list(dict.fromkeys(columns))


def stack_cells(found: list[Json], columns: list[Column], rubric: Rubric) -> list[str]:
    """Return the value cells of one stack: a mean or a median per value."""
    means = {item.name: item.means for item in rubric.items}
    cells: list[str] = []
    for name, value in columns:
        values = [measures.get(name, {}).get(value) for measures in found]
        known = [None if v is None else float(v) for v in values]
        cells.append(measure_cells(known, mean=value in means[name])[1])
    return cells


def per_stack(audit: Json, rubrics: Path) -> str:
    """Return the **Per stack** table of the Review rubric."""
    rubric = parse(find(REVIEW, rubrics))
    judged = judged_per_stack(audit)
    columns = value_columns(rubric, judged)
    lines = header(["Stack", "Tickets", *(f"{i}: {v}" for i, v in columns)])
    for stack in sorted(judged):
        found = judged[stack]
        lines.append(
            row([stack, str(len(found)), *stack_cells(found, columns, rubric)])
        )
    if not judged:
        lines += ["", "No tickets judged."]
    return "\n".join(lines) + "\n"


def when(stamp: str) -> datetime:
    """Return an ISO 8601 time, with `Z` read as UTC."""
    return datetime.fromisoformat(stamp)


def kind_of(issue: Json) -> tuple[str, str] | None:
    """Return the kind of a rule change ticket and its stack or project."""
    for kind, title in KINDS:
        match = title.match(issue["title"])
        if match and kind == "project rule":
            return kind, str(issue.get("project") or NONE)
        if match:
            return kind, str(match.group(1)) if match.groups() else DASH
    return None


def rule_change_tickets(issues: list[Json], start: str, end: str) -> str:
    """Return the **Rule change tickets** table."""
    begin, finish = when(start), when(end)
    counts: dict[tuple[str, str], list[int]] = {}
    for issue in issues:
        found = kind_of(issue)
        if found is None:
            continue
        count = counts.setdefault(found, [0, 0])
        count[0] += begin <= when(issue["createdAt"]) <= finish
        count[1] += issue["state"] not in CLOSED
    order = [kind for kind, _ in KINDS]
    lines = header(["Kind", "Stack or project", "Created in window", "Open"])
    for kind, where in sorted(counts, key=lambda k: (order.index(k[0]), k[1])):
        created, open_now = counts[kind, where]
        lines.append(row([kind, where, str(created), str(open_now)]))
    if not counts:
        lines += ["", "No rule change tickets."]
    return "\n".join(lines) + "\n"


def read(path: str) -> Any:  # noqa: ANN401 - parsed JSON of any shape.
    """Return the parsed JSON of a file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def of(args: list[str]) -> int:
    """Print the stacks of a ticket."""
    if len(args) != 2:  # noqa: PLR2004 - craft.md and the files.
        return usage()
    craft_md = Path(args[0]).read_text(encoding="utf-8")
    sys.stdout.write(json.dumps(stacks_of(craft_md, read(args[1]))) + "\n")
    return 0


def table(args: list[str]) -> int:
    """Print the **Per stack** table, or an error and exit 2."""
    rubrics = RUBRICS
    if args[:1] == ["--rubrics"] and len(args) > 1:
        rubrics, args = Path(args[1]), args[2:]
    if len(args) != 1:
        return usage()
    try:
        sys.stdout.write(per_stack(read(args[0]), rubrics))
    except (RubricError, KeyError) as error:
        sys.stderr.write(f"stacks.py: {error}\n")
        return 2
    return 0


def tickets(args: list[str]) -> int:
    """Print the **Rule change tickets** table."""
    if len(args) != 3:  # noqa: PLR2004 - the issues and the window.
        return usage()
    sys.stdout.write(rule_change_tickets(read(args[0]), args[1], args[2]))
    return 0


def usage() -> int:
    """Print the usage and exit 2."""
    sys.stderr.write(f"{__doc__}\n")
    return 2


COMMANDS = {"of": of, "table": table, "tickets": tickets}


def main(argv: list[str]) -> int:
    """Run one command, or print the usage and exit 2."""
    command = COMMANDS.get(argv[1]) if len(argv) > 1 else None
    return command(argv[2:]) if command else usage()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
