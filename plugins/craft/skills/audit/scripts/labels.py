#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Score the Finding labels and Blocking outcomes measures from a PR's comments.

Usage:
    labels.py labels <comments.json>     the Finding labels values
    labels.py outcomes <comments.json>   the Blocking outcomes values

`comments.json` is the PR's issue comments, as
`gh api repos/<repo>/issues/<n>/comments` returns them. A build review is a
comment with a verdict line, as `rounds.py` reads it. Its lists start at a
heading line, `**Blocking**` or `### Blocking`, and the same for
`Non-blocking` and `Earlier blocking findings`, and end at the next heading or
bold line. A list that says "None." holds no finding. A finding is a numbered
line with its label in backticks, such as ``3. `rule` — ...``. A `lesson` adds
its kind, such as ``4. `lesson` (stack) — ...``. An outcome line of
**Earlier blocking findings** adds its outcome after the label, such as
``2. `rule` `still open` — ...``.

`labels` counts each finding once:

- a blocking finding at its `fixed` or `dropped` line in a follow-up review,
  or in the **Blocking** list of the latest review when that review is a FAIL,
  such as a PR that merged without a PASS. A `still open` or `kept` line counts
  no label: the finding is in **Blocking** again, and comes back later;
- a non-blocking finding from the **Non-blocking** list of the latest review
  only, because a build follow-up review copies each one forward. A `gone`
  finding is in no list, so it counts nowhere.

`outcomes` counts the outcome lines of every follow-up review: a finding that
is `still open` twice counts twice.

Prints JSON: `{"status": ..., "values": {...}}`, with the status of
`rounds.py`. With no verdict line, the status is `no data` and each value is
`null`.
"""

import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

from rounds import VERDICT, score, verdicts

LABELS = (
    "spec",
    "rule",
    "lens",
    "lesson (project)",
    "lesson (stack)",
    "lesson (shared)",
)
OUTCOMES = {
    "fixed": "Fixed",
    "dropped": "Dropped",
    "kept": "Kept",
    "still open": "Still open",
}
COUNTED = ("fixed", "dropped")
EARLIER = "Earlier blocking findings"
BLOCKING = "Blocking"
NON_BLOCKING = "Non-blocking"
HEADING = re.compile(r"^(?:#{1,6} +(.+?)|\*\*(.+?)\*\*:?)\s*$")
FINDING = re.compile(
    r"^\s*\d+\.\s+`(spec|rule|lens|lesson)`(?:\s+\((project|stack|shared)\))?"
    r"(?:\s+`(fixed|dropped|kept|still open)`)?"
)

type Finding = tuple[str, str | None]  # Label, and outcome on an outcome line.
type Lists = dict[str, list[Finding]]  # Findings per list heading.
type Review = tuple[str, Lists]  # Verdict, PASS or FAIL, and the lists.


def label_of(match: re.Match[str]) -> str:
    """Return the label of a finding line, with the kind of a `lesson`."""
    label, kind = str(match.group(1)), match.group(2)
    return f"{label} ({kind})" if label == "lesson" and kind else label


def lists(body: str) -> Lists:
    """Return the findings of each list of one review comment."""
    found: Lists = {}
    current: list[Finding] | None = None
    for line in body.splitlines():
        heading = HEADING.match(line.strip())
        if heading or VERDICT.match(line.strip()):
            name = (heading.group(1) or heading.group(2)).strip() if heading else ""
            current = found.setdefault(name, []) if heading else None
            continue
        finding = FINDING.match(line)
        if current is not None and finding:
            current.append((label_of(finding), finding.group(3)))
    return found


def reviews(comments: list[dict[str, str]]) -> list[Review]:
    """Return the lists of each review comment, in order."""
    ordered = sorted(comments, key=lambda comment: comment["created_at"])
    bodies = [comment.get("body") or "" for comment in ordered]
    return [
        (VERDICT.findall(body)[-1][0], lists(body))
        for body in bodies
        if VERDICT.search(body)
    ]


def count_labels(found: list[Review]) -> dict[str, int]:
    """Return the Finding labels values: each finding counted once."""
    counts = dict.fromkeys(LABELS, 0)
    verdict, latest = found[-1]
    counted = [
        label
        for _, review in found
        for label, outcome in review.get(EARLIER, [])
        if outcome in COUNTED
    ]
    counted += [label for label, _ in latest.get(NON_BLOCKING, [])]
    if verdict == "FAIL":
        counted += [label for label, _ in latest.get(BLOCKING, [])]
    for label in counted:
        if label in counts:
            counts[label] += 1
    return counts


def count_outcomes(found: list[Review]) -> dict[str, int]:
    """Return the Blocking outcomes values: each outcome line counted."""
    counts = dict.fromkeys(OUTCOMES.values(), 0)
    for _, review in found:
        for _, outcome in review.get(EARLIER, []):
            if outcome is not None:
                counts[OUTCOMES[outcome]] += 1
    return counts


type Counter = Callable[[list[Review]], dict[str, int]]

COMMANDS: dict[str, tuple[tuple[str, ...], Counter]] = {
    "labels": (LABELS, count_labels),
    "outcomes": (tuple(OUTCOMES.values()), count_outcomes),
}


def main(argv: list[str]) -> int:
    """Print the values of one command, or the usage and exit 2."""
    if len(argv) != 3 or argv[1] not in COMMANDS:  # noqa: PLR2004 - command and file.
        sys.stderr.write(f"{__doc__}\n")
        return 2
    names, count = COMMANDS[argv[1]]
    comments = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    status = score(verdicts(comments))["status"]
    found = reviews(comments)
    values = count(found) if found else dict.fromkeys(names)
    result = {"status": status, "values": values}
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
