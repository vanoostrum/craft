#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Read and check the rubric files of `craft:audit`.

Usage:
    rubric.py names [<rubrics dir>]   the rubrics a run judges, one per line
    rubric.py find <name> [<rubrics dir>]   the path of one rubric
    rubric.py check <file>...   check that each file follows the format

The rubrics dir defaults to `rubrics/` next to this script's folder. A rubric
is a `*.md` file in it or in its `custom/` folder. A file whose name starts
with `_` is a template: `names` and `find` skip it. `find` on an unknown name
exits 2 and lists the rubric names.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

RUBRICS = Path(__file__).resolve().parents[1] / "rubrics"
KINDS = ("Check", "Measure", "Escape")
APPLIES_TO = "tickets with a spec"
PER_VERSION = "craft version"
CHECK_LINES = ("Pass", "Partial", "Fail")
TITLE = re.compile(r"\A# (.+) rubric\n")
FIELD = re.compile(r"^([A-Z][a-z ]*): (.+)$", re.MULTILINE)
SCRIPT = re.compile(r"`scripts/[a-z_]+\.py`")
MEAN = " mean"


class RubricError(Exception):
    """A rubric file does not follow the format."""


@dataclass(frozen=True)
class Item:
    """One rubric item."""

    name: str
    kind: str
    per_version: bool
    means: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rubric:
    """One rubric file, parsed."""

    name: str
    title: str
    version: str
    phase: str
    applies_to: str | None
    items: tuple[Item, ...]


def fields(text: str) -> dict[str, str]:
    """Return the `Key: value` lines of a block of text."""
    return {key: value.strip() for key, value in FIELD.findall(text)}


def require(ok: object, message: str) -> None:
    """Raise `RubricError` with `message` unless `ok`."""
    if not ok:
        raise RubricError(message)


def parse_item(block: str) -> Item:
    """Return one item from its `### <name>` block."""
    name, _, body = block.partition("\n")
    name = name.strip()
    lines = fields(body)
    kind = lines.get("Kind", "")
    require(kind in KINDS, f"item {name!r}: Kind must be one of {', '.join(KINDS)}")
    for key in ("Reads", "Score"):
        require(key in lines, f"item {name!r}: no {key}: line")
    per = lines.get("Per")
    require(
        per is None or (kind == "Check" and per == PER_VERSION),
        f"item {name!r}: Per: {PER_VERSION} is only for a Check",
    )
    for key in CHECK_LINES if kind == "Check" else ():
        require(key in lines, f"item {name!r}: a Check needs a {key}: line")
    require(
        kind != "Measure" or SCRIPT.search(lines["Score"]),
        f"item {name!r}: a Measure names its script in Score:",
    )
    means = parse_aggregate(name, kind, lines)
    return Item(name, kind, per_version=per is not None, means=means)


def parse_aggregate(name: str, kind: str, lines: dict[str, str]) -> tuple[str, ...]:
    """Return the values that an item's `Aggregate:` line names as means."""
    aggregate = lines.get("Aggregate")
    if aggregate is None:
        return ()
    if kind != "Measure":
        message = f"item {name!r}: Aggregate: is only for a Measure"
        raise RubricError(message)
    means: list[str] = []
    for part in aggregate.split(", "):
        value = part.removesuffix(MEAN)
        if value == part or not value:
            message = f"item {name!r}: Aggregate: names each value with `mean`"
            raise RubricError(message)
        if not re.search(rf"(?:: |, |; |and ){re.escape(value)}[,;.]", lines["Score"]):
            message = f"item {name!r}: Aggregate: names {value!r}, not in Score:"
            raise RubricError(message)
        means.append(value)
    return tuple(means)


def parse_items(items: str, phase: str) -> tuple[Item, ...]:
    """Return the items of the `## Items` section, with at most one Escape."""
    blocks = items.split("\n## ", 1)[0].split("\n### ")[1:]
    require(blocks, "no items under `## Items`")
    parsed = tuple(parse_item(block) for block in blocks)
    escapes = [item.name for item in parsed if item.kind == "Escape"]
    require(
        len(escapes) <= 1,
        f"a rubric has at most one Escape item, not {', '.join(escapes)}",
    )
    require(
        not (escapes and phase == "custom"),
        "a custom rubric has no Escape item: an escape traces to a phase",
    )
    return parsed


def parse(path: Path) -> Rubric:
    """Return the rubric in a file, or raise `RubricError`."""
    text = path.read_text(encoding="utf-8")
    title = TITLE.match(text)
    if title is None:
        message = "no title line `# <Name> rubric`"
        raise RubricError(message)
    head, found, items = text.partition("\n## Items\n")
    require(found, "no `## Items` section")
    lines = fields(head)
    version = lines.get("Rubric version", "")
    require(version.isdigit(), "no Rubric version: line with a whole number")
    phase = lines.get("Phase", "")
    require(
        re.fullmatch(r"[a-z]+", phase),
        "no Phase: line with a phase, such as review, or custom",
    )
    applies_to = lines.get("Applies to")
    require(applies_to in (None, APPLIES_TO), f"Applies to: can only be {APPLIES_TO!r}")
    return Rubric(
        name=path.stem,
        title=title.group(1),
        version=version,
        phase=phase,
        applies_to=applies_to,
        items=parse_items(items, phase),
    )


def paths(rubrics: Path = RUBRICS) -> list[Path]:
    """Return the rubric files that a run judges: phase rubrics, then custom."""
    found = sorted(rubrics.glob("*.md")) + sorted((rubrics / "custom").glob("*.md"))
    return [path for path in found if not path.name.startswith("_")]


def find(name: str, rubrics: Path = RUBRICS) -> Path:
    """Return the file of one rubric, or raise `RubricError` with the names."""
    for path in paths(rubrics):
        if path.stem == name:
            return path
    names = ", ".join(path.stem for path in paths(rubrics))
    message = f"unknown rubric {name!r}; the rubrics are: {names}"
    raise RubricError(message)


def names(args: list[str]) -> int:
    """Print the rubrics a run judges, one per line."""
    if len(args) > 1:
        return usage()
    for path in paths(*map(Path, args)):
        sys.stdout.write(f"{path.stem}\n")
    return 0


def find_command(args: list[str]) -> int:
    """Print the path of one rubric, or an error and exit 2."""
    if len(args) not in (1, 2):
        return usage()
    try:
        sys.stdout.write(f"{find(args[0], *map(Path, args[1:]))}\n")
    except RubricError as error:
        sys.stderr.write(f"rubric.py: {error}\n")
        return 2
    return 0


def check(args: list[str]) -> int:
    """Check each file; print each error, and exit 1 when one fails."""
    if not args:
        return usage()
    failed = 0
    for arg in args:
        try:
            parse(Path(arg))
        except RubricError as error:
            sys.stdout.write(f"{arg}: {error}\n")
            failed = 1
    return failed


def usage() -> int:
    """Print the usage and exit 2."""
    sys.stderr.write(f"{__doc__}\n")
    return 2


COMMANDS = {"names": names, "find": find_command, "check": check}


def main(argv: list[str]) -> int:
    """Run one command, or print the usage and exit 2."""
    command = COMMANDS.get(argv[1]) if len(argv) > 1 else None
    return command(argv[2:]) if command else usage()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
