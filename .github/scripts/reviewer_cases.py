# Copyright (C) 2026 Theo van Oostrum
"""Decide, score, and compare runs of the reviewer set (`docs/adr/0015`).

Run it with `python3 .github/scripts/reviewer_cases.py <subcommand>` from the
repo root. Every path below is relative to it.

- `gate <base sha>`: decide whether the `reviewer-cases` job runs. On a PR to
  `main` it compares the highest `vX.Y.Z` tag with the head, and runs every
  case when a watched path changed. On any other PR it compares `<base sha>`
  with the head, and runs only the case folders that the PR changes. It writes
  `run`, `reason`, and `cases` to `$GITHUB_OUTPUT`, and the line
  `run=<true|false> — <reason>` to its output and the job summary. The highest
  tag comes from `release_prep.py`, so it reads the tags on `origin`. It fails
  when the secret `ANTHROPIC_API_KEY` is empty and a run is due.
- `score --expected <a,b> [--rerun] <result.json> ...`: print the `## Reviewer cases`
  section from the files that `claude plugin eval --json` writes. A case passes
  when any of its runs passes. It is `error` when every run ended in an error,
  or when no file holds it. A case's kind comes from the table in
  **Reviewer cases** of the `verify` skill. With `--rerun`, it prints only the
  name of each case that is `missed`, `blocked`, or `error`, one per line. The
  job runs these cases once more.
- `budget <results folder>`: print the dollars that the job may still spend:
  its cap of $3 minus the `costUsd` of every result file in the folder. It
  exits 1 when nothing is left, so no further run starts.
- `compare <current.md> --notes <folder>`: compare a `score` section with the
  `## Reviewer cases` section of the last scored release note in the folder:
  the note `craft-v<version>.md` with the highest version below the version in
  `plugin.json` whose section has case lines. It exits 1 on a regression or an
  `error`.
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from ci_helpers import case_runs, changed_files, key_missing, write_lines
from reviewer_section import (
    CASE_LINE,
    COUNT_LINE,
    ERROR,
    FAILED,
    HEADING,
    NEW,
    PASSED,
    case_line,
    count_line,
)

# The release script owns the lookup of the last release tag.
sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / ".claude/skills/release/scripts")
)
import release_prep

CASES = Path("plugins/craft/reviewer-evals")
RESULTS = "results"
VERIFY = Path(".claude/skills/verify/SKILL.md")
WATCHED = (
    "plugins/craft/skills/review/",
    "plugins/craft/skills/rules/SKILL.md",
    "plugins/craft/skills/rules/findings.md",
    "plugins/craft/skills/rules/engineering.md",
    "plugins/craft/skills/rules/profiles/",
    "plugins/craft/skills/rules/models.md",
    f"{CASES}/",
)
# A row of the case table in the `verify` skill: | `<case>` | <kind> | ...
KIND_ROW = re.compile(r"^\| `([^`]+)` \| (escape|clean) \|", re.MULTILINE)
DASH = "—"
# Decision 2: one job spends at most this, over all its runs.
CAP = 3


def case_folders(root: Path = Path()) -> list[str]:
    """Return the names of the case folders of the set under `root`, sorted."""
    folder = root / CASES
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name != RESULTS)


def last_tag() -> str | None:
    """Return the highest `vX.Y.Z` tag on `origin`, as the release script finds it."""
    try:
        return release_prep.last_tag().tag
    except release_prep.ReleaseStopError:
        return None


def release_decision() -> tuple[bool, str, list[str]]:
    """Decide the run of a PR to `main`: every case, after a watched change."""
    tag = last_tag()
    cases = case_folders()
    if tag is None:
        reason = "no release tag yet"
    elif any(path.startswith(WATCHED) for path in changed_files(tag)):
        reason = f"a watched path changed since {tag}"
    else:
        return False, f"no reviewer change since {tag}", []
    if not cases:
        return False, "the reviewer set has no cases", []
    return True, reason, cases


def pr_decision(base: str) -> tuple[bool, str, list[str]]:
    """Decide the run of a PR to `dev`: only the live case folders it changes."""
    prefix = f"{CASES}/"
    touched = {
        path.removeprefix(prefix).split("/", 1)[0]
        for path in changed_files(base)
        if path.startswith(prefix) and "/" in path.removeprefix(prefix)
    }
    cases = [name for name in case_folders() if name in touched]
    if not cases:
        return False, "the PR changes no case folder", []
    return True, f"the PR changes the cases {', '.join(cases)}", cases


def gate(base: str) -> int:
    """Write whether the job runs, why, and which cases."""
    on_main = os.environ.get("GITHUB_BASE_REF") == "main"
    run, reason, cases = release_decision() if on_main else pr_decision(base)
    if run and key_missing():
        return 1
    flag = str(run).lower()
    write_lines(
        "GITHUB_OUTPUT", [f"run={flag}", f"reason={reason}", f"cases={','.join(cases)}"]
    )
    line = f"run={flag} — {reason}"
    write_lines("GITHUB_STEP_SUMMARY", [line])
    print(line)  # noqa: T201 - the gate line is the job log.
    return 0


@dataclass
class Runs:
    """What the runs of one case did."""

    passed: bool = False
    failed: bool = False


def collect(files: list[str]) -> dict[str, Runs]:
    """Return what each case's runs did, over every result file that exists."""
    runs: dict[str, Runs] = {}
    for file in files:
        path = Path(file)
        if not path.is_file():
            continue  # A run that crashed wrote no file; its cases stay `error`.
        for name, run in case_runs(json.loads(path.read_text(encoding="utf-8"))):
            seen = runs.setdefault(name, Runs())
            if run.get("error"):
                continue
            if run["score"] >= 1:
                seen.passed = True
            else:
                seen.failed = True
    return runs


def kinds() -> dict[str, str]:
    """Return each case's kind from the case table of the `verify` skill."""
    return dict(KIND_ROW.findall(VERIFY.read_text(encoding="utf-8")))


def status(kind: str, runs: Runs | None) -> str:
    """Return the status word of one case."""
    if runs is not None and runs.passed:
        return PASSED[kind]
    if runs is not None and runs.failed:
        return FAILED[kind]
    return ERROR


def statuses(
    table: dict[str, str], expected: list[str], files: list[str]
) -> dict[str, tuple[str, str]]:
    """Return each expected case's kind and status word, sorted by name."""
    runs = collect(files)
    return {
        name: (table[name], status(table[name], runs.get(name)))
        for name in sorted(expected)
    }


def section_lines(found: dict[str, tuple[str, str]]) -> list[str]:
    """Return the `## Reviewer cases` section: a line per case, then the counts."""
    totals = {"escape": [0, 0], "clean": [0, 0]}
    for kind, word in found.values():
        totals[kind][0] += word == PASSED[kind]
        totals[kind][1] += 1
    return [
        HEADING,
        "",
        *(case_line(name, word) for name, (_, word) in found.items()),
        "",
        *(
            count_line(kind, f"{done} of {total}")
            for kind, (done, total) in totals.items()
        ),
    ]


def score(expected: list[str], files: list[str], *, rerun: bool = False) -> int:
    """Print the section, or with `rerun` the cases that did not pass."""
    table = kinds()
    unknown = [name for name in expected if name not in table]
    if unknown:
        print(f"No row in the verify table for: {', '.join(unknown)}", file=sys.stderr)  # noqa: T201 - the reason for the job log.
        return 2
    found = statuses(table, expected, files)
    if rerun:
        lines = [n for n, (kind, word) in found.items() if word != PASSED[kind]]
    else:
        lines = section_lines(found)
    for line in lines:
        print(line)  # noqa: T201 - the section or the rerun list is the output.
    return 0


def budget(folder: Path) -> int:
    """Print what is left of the job's cap; exit 1 when nothing is left."""
    files = sorted(folder.glob("*.json")) if folder.is_dir() else []
    spent = sum(
        json.loads(path.read_text(encoding="utf-8")).get("costUsd") or 0
        for path in files
    )
    left = CAP - spent
    if left <= 0:
        print(f"No budget left: the runs spent ${spent:.2f} of ${CAP}.")  # noqa: T201 - the reason for the job log.
        return 1
    print(f"{left:.2f}")  # noqa: T201 - the budget is the output.
    return 0


def reviewer_section(text: str) -> str:
    """Return the `## Reviewer cases` section of `text`, or all of it."""
    heading = f"{HEADING}\n"
    if heading not in text:
        return text
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def last_scored_section(notes: Path) -> str:
    """Return the section of the last scored release note in `notes`, or nothing.

    The last scored note is the note `craft-v<version>.md` with the highest
    version below the version in `plugin.json` whose section has case lines.
    """
    manifest = json.loads(release_prep.PLUGIN_JSON.read_text(encoding="utf-8"))
    current = release_prep.Version.parse(manifest["version"])
    files = notes.glob("craft-v*.md") if notes.is_dir() else []
    older = {
        version: path
        for path in files
        if (version := release_prep.Version.from_tag(path.stem.removeprefix("craft-")))
        and (current is None or version < current)
    }
    for version in sorted(older, reverse=True):
        section = reviewer_section(older[version].read_text(encoding="utf-8"))
        if CASE_LINE.search(section):
            return section
    return ""


def case_lines(now: dict[str, str], before: dict[str, str]) -> list[str]:
    """Return a line per current case, with ` (new)` on a new case that fails."""
    passing = set(PASSED.values())
    return [
        case_line(name, word)
        + (NEW if name not in before and word not in passing else "")
        for name, word in now.items()
    ]


def stop_lines(now: dict[str, str], before: dict[str, str]) -> list[str]:
    """Return the `Regression:` and `Error:` lines that stop a release."""
    passing = set(PASSED.values())
    failing = set(FAILED.values())
    regressions = [
        f"Regression: {name}"
        for name, word in now.items()
        if before.get(name) in passing and word in failing
    ]
    return regressions + [f"Error: {n}" for n, w in now.items() if w == ERROR]


def count_lines(current: str, previous: str, before: dict[str, str]) -> list[str]:
    """Return the current count lines, each with the count of the last release."""
    last = dict(COUNT_LINE.findall(previous)) if before else {}
    return [
        f"{label}: {value} (last: {last.get(label, DASH)})"
        for label, value in COUNT_LINE.findall(current)
    ]


def compare(current_file: Path, notes: Path) -> int:
    """Print the release note section, and exit 1 on a regression or an error."""
    current = reviewer_section(current_file.read_text(encoding="utf-8"))
    previous = last_scored_section(notes)
    now = dict(CASE_LINE.findall(current))
    before = dict(CASE_LINE.findall(previous))
    stops = stop_lines(now, before)
    removed = [name for name in before if name not in set(case_folders())]
    blocks = [
        case_lines(now, before),
        stops,
        [f"Removed: {', '.join(removed)}"] if removed else [],
        count_lines(current, previous, before),
    ]
    print("\n\n".join("\n".join(block) for block in blocks if block))  # noqa: T201 - the section is the output.
    return 1 if stops else 0


def main() -> int:
    """Run the subcommand."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate").add_argument("base")
    scoring = commands.add_parser("score")
    scoring.add_argument("--expected", required=True)
    scoring.add_argument("--rerun", action="store_true")
    scoring.add_argument("results", nargs="+")
    commands.add_parser("budget").add_argument("folder", type=Path)
    comparing = commands.add_parser("compare")
    comparing.add_argument("current", type=Path)
    comparing.add_argument("--notes", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "gate":
        return gate(args.base)
    if args.command == "score":
        expected = [name for name in args.expected.split(",") if name]
        return score(expected, args.results, rerun=args.rerun)
    if args.command == "budget":
        return budget(args.folder)
    return compare(args.current, args.notes)


if __name__ == "__main__":
    sys.exit(main())
