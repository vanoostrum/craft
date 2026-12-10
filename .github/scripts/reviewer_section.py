# Copyright (C) 2026 Theo van Oostrum
"""The format of the `## Reviewer cases` section.

The format of the `## Reviewer cases` section: its heading, status words, case
lines, and count lines. `reviewer_cases.py` writes and reads it.
`release_prep.py` copies it from the job log into the release note.
"""

import re

HEADING = "## Reviewer cases"
# The status word of a case, by its kind: a run passed, or every run failed.
PASSED = {"escape": "caught", "clean": "passed"}
FAILED = {"escape": "missed", "clean": "blocked"}
# Every run of the case ended in an error, or no result file holds it.
ERROR = "error"
ESCAPE_COUNT = "Escape cases caught"
CLEAN_COUNT = "Clean cases passed"
COUNT_LABEL = {"escape": ESCAPE_COUNT, "clean": CLEAN_COUNT}
NEW = " (new)"

_WORDS = "|".join([*PASSED.values(), *FAILED.values(), ERROR])
CASE_LINE = re.compile(rf"^- (\S+): ({_WORDS})(?:{re.escape(NEW)})?$", re.MULTILINE)
COUNT_LINE = re.compile(
    rf"^({re.escape(ESCAPE_COUNT)}|{re.escape(CLEAN_COUNT)}): (\d+ of \d+)",
    re.MULTILINE,
)


def case_line(name: str, word: str) -> str:
    """Return the line of one case."""
    return f"- {name}: {word}"


def count_line(kind: str, value: str) -> str:
    """Return the count line of one kind, such as `Escape cases caught: 1 of 2`."""
    return f"{COUNT_LABEL[kind]}: {value}"
