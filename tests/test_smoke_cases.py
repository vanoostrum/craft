# Copyright (C) 2026 Theo van Oostrum
"""The prompts and regex graders of the smoke cases."""

import re

from tests.helpers import EVALS, FRONTMATTER, frontmatter


def grader_passes(case: str, grader: str, message: str) -> bool:
    """Return whether regex grader `grader` of smoke case `case` passes on `message`.

    The CLI runs each `regex` grader's pattern on the last message; this does
    the same with Python `re`.
    """
    path = EVALS / case / "graders" / f"{grader}.md"
    meta = frontmatter(path)
    assert meta["type"] == "regex"
    assert meta["target"] == "last_message"
    pattern = FRONTMATTER.sub("", path.read_text(encoding="utf-8")).strip()
    flags = re.IGNORECASE if "i" in meta.get("flags", "") else 0
    flags |= re.DOTALL if "s" in meta.get("flags", "") else 0
    found = re.search(pattern, message, flags) is not None
    return not found if meta.get("match") == "not_contains" else found


# The smoke case of the codebase review.

CODEBASE_CASE = "codebase-review-flags-excess"
CODEBASE_REVIEW = """### Technical part

Rule files read: `engineering.md`. Duplicate search: none found.
Metric report: Head a1b2c3d.

**Findings**

1. `rule` — `engineering.md` **Keep a function to one read**: \
`src/billing/invoice.py:total_due` complexity 13, crap 13, threshold 10 and 12 — \
split it along its steps.

**Files read**
- `src/billing/invoice.py`: read in full."""


def test_smoke_case_prompt_holds_an_untouched_excess() -> None:
    """The codebase form shows a function over its threshold."""
    prompt = (EVALS / CODEBASE_CASE / "prompt.md").read_text(encoding="utf-8")
    assert prompt.splitlines()[6] == "Run craft:review scope=codebase."
    assert "| Metric | Where | Value |" in prompt
    assert "| complexity | src/billing/invoice.py:total_due | 13 |" in prompt
    assert "No PR touched `total_due`" in prompt
    assert "Linear, GitHub, Bash, and subagents are not reachable" in prompt


def test_graders_pass_a_module_review_with_the_finding() -> None:
    """A `rule` finding, no verdict line, no `lesson`."""
    for grader in ("flags-the-function", "no-verdict-line", "no-lesson"):
        assert grader_passes(CODEBASE_CASE, grader, CODEBASE_REVIEW), grader


def test_graders_fail_a_review_with_a_verdict_line() -> None:
    """A verdict line fails the case."""
    review = f"{CODEBASE_REVIEW}\n\nFAIL — 1 blocking, 0 non-blocking"
    assert not grader_passes(CODEBASE_CASE, "no-verdict-line", review)
    assert not grader_passes(CODEBASE_CASE, "no-verdict-line", "**PASS** — 0 blocking")


def test_graders_fail_a_review_with_a_lesson() -> None:
    """A `lesson` finding fails the case."""
    lesson = "2. `lesson` (shared) — **Split long totals**: split. — from 1"
    review = f"{CODEBASE_REVIEW}\n{lesson}"
    assert not grader_passes(CODEBASE_CASE, "no-lesson", review)


def test_graders_fail_a_review_without_the_finding() -> None:
    """A review with no `rule` finding for the function fails."""
    assert not grader_passes(
        CODEBASE_CASE, "flags-the-function", "No technical findings"
    )
    mid_line = "Not 1. `rule` — **Keep a function to one read** for `total_due`."
    assert not grader_passes(CODEBASE_CASE, "flags-the-function", mid_line)


# The smoke case of a metric over its threshold.

METRIC_CASE = "review-flags-metric-over-threshold"


def test_smoke_case_prompt_holds_the_state() -> None:
    """The prompt gives a crossing from 9 to 13 and a file already over at base."""
    prompt = (EVALS / METRIC_CASE / "prompt.md").read_text(encoding="utf-8")
    assert "craft:review" in prompt
    assert "| complexity | src/tasks/schedule.py:plan_week | 9 | 13 |" in prompt
    assert "| file length | src/tasks/report.py | 840 | 843 |" in prompt
    assert "Linear, GitHub, and subagents are not reachable" in prompt
    assert "no `craft:build`" in prompt


FLAGGED = """### Technical part

Metric report: Head a1b2c3d.

1. `rule` — engineering.md **Keep a function to one read**: \
`src/tasks/schedule.py:plan_week` complexity 9 → 13, threshold 10 — split it.

`src/tasks/report.py` was 840 lines at the base, already over the \
`file length` threshold, so it gives no metric finding \
(engineering.md **Keep a file to one read**).

FAIL — 1 blocking, 0 non-blocking"""

BOTH_FLAGGED = FLAGGED.replace(
    "FAIL — 1",
    "2. `rule` — engineering.md **Keep a file to one read**: `src/tasks/report.py` "
    "file length 840 → 843, threshold 800 — split it.\n\nFAIL — 2",
)


def test_graders_pass_a_review_that_flags_only_the_crossing() -> None:
    """Naming the file rule in prose to explain no finding is fine."""
    assert grader_passes(METRIC_CASE, "flags-the-function", FLAGGED)
    assert grader_passes(METRIC_CASE, "leaves-old-excess", FLAGGED)


def test_graders_fail_a_review_that_flags_old_excess() -> None:
    """A `rule` finding for the file that was already over fails."""
    assert not grader_passes(METRIC_CASE, "leaves-old-excess", BOTH_FLAGGED)


def test_graders_need_the_finding_at_the_start_of_a_line() -> None:
    """A `rule` label in the middle of a line is not a finding line."""
    mid_line = (
        "No finding: see 2. `rule` — **Keep a function to one read** "
        "for `plan_week` in the last review."
    )
    assert not grader_passes(METRIC_CASE, "flags-the-function", mid_line)
    old_excess = "Not like 2. `rule` — **Keep a file to one read** for report.py."
    assert grader_passes(METRIC_CASE, "leaves-old-excess", old_excess)


def test_graders_fail_a_review_without_the_crossing() -> None:
    """A review with no `rule` finding for the function fails."""
    assert not grader_passes(METRIC_CASE, "flags-the-function", "PASS — 0 blocking")
