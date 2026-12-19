#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Score the Finding labels and Blocking outcomes measures from a PR's comments.

Usage:
    labels.py labels <comments.json> <findings log> <PR URL>
                                         the Finding labels values
    labels.py outcomes <comments.json>   the Blocking outcomes values

`comments.json` is the PR's issue comments, as
`gh api repos/<repo>/issues/<n>/comments` returns them. `findings log` is the
content of the project's Linear document `Findings log`, with its entries in
the format of `docs/adr/0020`. A build review is a comment with a verdict
line, as `rounds.py` reads it. Its lists start at a heading line,
`**Blocking**` or `### Blocking`, and the same for `Non-blocking`,
`Not logged`, and `Earlier blocking findings`, and end at the next heading or
bold line. A list that says "None." holds no finding. A finding is a numbered
line with its label in backticks, such as ``3. `rule` — ...``. A
`rule candidate` adds its kind, such as
``4. `rule candidate` (stack python-fastapi) — ...``, and so does a craft 2
`lesson`, such as ``4. `lesson` (stack) — ...``, which counts as a
`rule candidate`. A `pre-existing` finding ends with its ticket, such as
``5. `pre-existing` — ... — CRAFT-12``. An outcome line of
**Earlier blocking findings** adds its outcome after the label, such as
``2. `rule` `still open` — ...``.

`labels` counts each finding once:

- a blocking finding at its `fixed` or `dropped` line in a follow-up review,
  or in the **Blocking** list of the latest review when that review is a FAIL,
  such as a PR that merged without a PASS. A `still open` or `kept` line counts
  no label: the finding is in **Blocking** again, and comes back later;
- a non-blocking finding or a rule candidate, by the form of the latest
  review. Since CRAFT-323, a posted review has the one line
  `**Non-blocking:** Findings log #<n>, ...` or `**Non-blocking:** none`: each
  Findings log entry whose source is the PR's URL counts, whatever its status,
  and so does each finding of the **Not logged** list of the latest review. A
  rule candidate takes its kind from the start of the entry's what, such as
  `(stack python-fastapi)`. A review from before then lists its non-blocking
  findings: they count from the **Non-blocking** list of the latest review
  only, because a build follow-up review copied each one forward, and the log
  does not count. A `gone` finding is in no list, so it counts nowhere.

`outcomes` counts the outcome lines of every follow-up review: a finding that
is `still open` twice counts twice.

Prints JSON: `{"status": ..., "values": {...}}`, with the status of
`rounds.py`. With no verdict line, the status is `no data` and each value is
`null`.
"""

import json
import re
import sys
from pathlib import Path

from escapes import read, usage
from rounds import VERDICT, review_rounds, score, verdicts

# The `craft` CLI reads the Findings log the same way: one entry parser for both.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "cli"))
from logs import FINDING as LOG
from logs import entries

LABELS = (
    "spec",
    "rule",
    "lens",
    "rule candidate (project)",
    "rule candidate (stack)",
    "rule candidate (shared)",
    "pre-existing",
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
NOT_LOGGED = "Not logged"
CANDIDATE = "rule candidate"
# A craft 2 label that counts as CANDIDATE.
LESSON = "lesson"
HEADING = re.compile(r"^(?:#{1,6} +(.+?)[.:]?|\*\*(.+?)[.:]?\*\*[.:]?)\s*$")
# The kind of a rule candidate, such as `(stack python-fastapi)`: its first word.
KIND = r"\((project|stack|shared)\b[^)]*\)"
FINDING = re.compile(
    r"^\s*\d+\.\s+`(spec|rule|lens|rule candidate|lesson|pre-existing)`"
    rf"(?:\s+{KIND})?"
    r"(?:\s+`(fixed|dropped|kept|still open)`)?"
)
ENTRY_KIND = re.compile(rf"^{KIND}")
# The line that replaces the **Non-blocking** list of a review since CRAFT-323.
LOGGED = re.compile(r"^\*\*Non-blocking:\*\*\s+(?:none\b|Findings log\b)")
# The empty list that marks a review with that line.
LOGGED_LIST = "Logged"

type Finding = tuple[str, str | None]  # Label, and outcome on an outcome line.
type Lists = dict[str, list[Finding]]  # Findings per list heading.
type Review = tuple[str, Lists]  # Verdict, PASS or FAIL, and the lists.


def counted_label(label: str, kind: str | None) -> str:
    """Return the value a finding counts in, with the kind of a rule candidate."""
    if label == LESSON:
        label = CANDIDATE
    return f"{label} ({kind})" if label == CANDIDATE and kind is not None else label


def label_of(match: re.Match[str]) -> str:
    """Return the value a finding line counts in."""
    return counted_label(str(match.group(1)), match.group(2))


def log_labels(pr: str, lines: list[str]) -> list[str]:
    """Return the value of each Findings log entry whose source is the PR."""
    found = []
    for entry in entries(LOG, lines):
        if entry["source"] == pr:
            kind = ENTRY_KIND.match(str(entry["what"]))
            found.append(counted_label(str(entry["label"]), kind and kind.group(1)))
    return found


def lists(body: str) -> Lists:
    """Return the findings of each list of one review comment."""
    found: Lists = {}
    current: list[Finding] | None = None
    for line in body.splitlines():
        if LOGGED.match(line.strip()):
            found[LOGGED_LIST] = []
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
    """Return the verdict and the lists of each review round, in order."""
    return [(verdict, lists(body)) for verdict, _, body in review_rounds(comments)]


def non_blocking(latest: Lists, log: list[str]) -> list[str]:
    """Return the non-blocking findings and rule candidates of the latest review.

    A review since CRAFT-323 has them in the log and its **Not logged** list;
    an older review lists them under **Non-blocking**.
    """
    if LOGGED_LIST in latest:
        return log + [label for label, _ in latest.get(NOT_LOGGED, [])]
    return [label for label, _ in latest.get(NON_BLOCKING, [])]


def count_labels(found: list[Review], log: list[str]) -> dict[str, int]:
    """Return the Finding labels values: each finding counted once.

    `log` holds the value of each Findings log entry of the PR.
    """
    counts = dict.fromkeys(LABELS, 0)
    verdict, latest = found[-1]
    counted = [
        label
        for _, review in found
        for label, outcome in review.get(EARLIER, [])
        if outcome in COUNTED
    ]
    counted += non_blocking(latest, log)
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


# The arguments up to the comments: the script, the command, and the comments.
LEAD = 3
# Per command: its values, and its arguments after the comments.
COMMANDS: dict[str, tuple[tuple[str, ...], int]] = {
    "labels": (LABELS, 2),
    "outcomes": (tuple(OUTCOMES.values()), 0),
}


def main(argv: list[str]) -> int:
    """Print the values of one command, or the usage and exit 2."""
    command = argv[1] if len(argv) >= LEAD else ""
    if command not in COMMANDS or len(argv) != LEAD + COMMANDS[command][1]:
        return usage(__doc__)
    comments = read(argv[2])
    status = score(verdicts(comments))["status"]
    found = reviews(comments)
    if not found:
        values: object = dict.fromkeys(COMMANDS[command][0])
    elif command == "labels":
        lines = Path(argv[LEAD]).read_text(encoding="utf-8").splitlines()
        values = count_labels(found, log_labels(argv[LEAD + 1], lines))
    else:
        values = count_outcomes(found)
    result = {"status": status, "values": values}
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
