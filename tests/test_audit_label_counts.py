# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-120: the skill text that makes finding labels and outcomes countable.

The outcome words and the copied `spec` findings in `findings.md`, the
`craft:audit` steps that run `labels.py` and `stacks.py`, and the glossary.
"""

import re

from tests.skill_text import (
    RULES,
    findings,
    glossary_row,
    numbered_step,
    section,
    skill,
)


def follow_up() -> str:
    """Return the **Follow-up review** section of `findings.md`."""
    return section(findings(), "Follow-up review")


def audit_step(name: str) -> str:
    """Return one numbered step of `craft:audit`."""
    return numbered_step(skill("audit"), name)


# Criterion 1: the outcome words.


def test_a_build_follow_up_review_names_an_outcome_word() -> None:
    """Paragraph 6: the spec and plan reviews keep their words."""
    assert (
        "In a spec review or a plan review, name each earlier blocking finding as "
        "fixed, dropped, or still open. In a build review, name it with an outcome "
        "word, as the next paragraph says. So a finding is never silently lost."
    ) in follow_up()


def test_earlier_blocking_findings_has_one_line_per_finding() -> None:
    """Paragraph 7: the line format and the meaning of each outcome."""
    text = follow_up()
    for part in (
        (
            "a follow-up review lists each earlier blocking finding under "
            "**Earlier blocking findings** as `` <n>. `<label>` `<outcome>` — <what> ``"
        ),
        "where `<n>` is its number in the previous review",
        "the outcome is `fixed`;",
        "`dropped`, when you accept the reason of a dispute;",
        "`kept`, when a disputed finding stays blocking;",
        "`still open`, when it was not fixed and not disputed",
        "A `still open` or `kept` finding is also in **Blocking**, with a new number.",
    ):
        assert part in text, part


def test_owner_feedback_gets_no_outcome_word() -> None:
    """Decision 4: the audit counts the reviewer's findings only."""
    assert "Items of owner feedback get no outcome word." in follow_up()


def test_the_layout_puts_earlier_findings_before_blocking() -> None:
    """A new **Layout** item before **Blocking**."""
    layout = section(findings(), "Build review").split("### Layout\n", 1)[1]
    items = re.findall(r"^(\d+)\. (.+)$", layout, re.MULTILINE)
    texts = [text for _, text in items]
    earlier = next(
        i for i, t in enumerate(texts) if "**Earlier blocking findings**" in t
    )
    blocking = next(i for i, t in enumerate(texts) if t.startswith("**Blocking**"))
    assert earlier == blocking - 1
    assert texts[earlier] == (
        "In a follow-up review, **Earlier blocking findings**: one outcome line for "
        "each blocking finding of the previous review, as **Follow-up review** says."
    )
    assert [int(n) for n, _ in items] == list(range(1, len(items) + 1))


def test_spec_and_plan_reviews_keep_fixed_dropped_or_still_open() -> None:
    """Decision 3: no outcome word outside the build review."""
    assert "fixed, dropped, or still open" in follow_up()
    spec_review = (RULES / "spec-review.md").read_text(encoding="utf-8")
    for text in (skill("plan"), spec_review):
        assert "Earlier blocking findings" not in text


# Criterion 2: copied `spec` findings.


def test_a_build_follow_up_review_copies_spec_findings_forward() -> None:
    """Decision 5: open non-blocking `spec` findings too, and `gone` when removed."""
    text = follow_up()
    assert (
        "A build follow-up review also copies each earlier non-blocking `spec`, "
        "`lens`, and `lesson` finding forward with its label, as still open"
    ) in text
    assert (
        "When the fix removed or changed the code that a copied `spec` or `lens` "
        "finding is about, so that it no longer applies, mark it `gone`"
    ) in text


# Criterion 11: the audit steps.


def test_the_rubric_file_format_names_the_aggregate_line() -> None:
    """**Rubric file**: a sub-bullet under **Measure**."""
    rubric_file = section(skill("audit"), "Rubric file")
    assert (
        "A Measure may have the line `Aggregate: <value> mean, ...`. Each value it "
        "names is a mean over the tickets; every other value is a median."
    ) in rubric_file


def test_step_8_runs_labels_only_from_rubric_version_3() -> None:
    """Review focus 3: the earliest review segment decides, else the release."""
    text = audit_step("Measures.")
    assert "`rounds.py` and `labels.py` for Review" in text
    for part in (
        (
            "**Finding labels** and **Blocking outcomes** (Review): for a ticket whose "
            "earliest review segment, by `started_at`, ran on a craft version with "
            "`Rubric version: 3` or higher in `rubrics/review.md` at its release tag"
        ),
        "git show v<version>:plugins/craft/skills/audit/rubrics/review.md",
        "or, with no review segment, whose release before `merged_at` has it",
        "python3 <audit>/scripts/labels.py labels comments.json",
        "python3 <audit>/scripts/labels.py outcomes comments.json",
        "For an older craft version, both are no data",
        "A ticket whose reviews span the release",
    ):
        assert part in text, part


def test_step_12_writes_the_stacks_of_each_ticket() -> None:
    """`stacks.py of` with `.claude/craft.md` at the PR's merge commit."""
    text = audit_step("Scores.")
    assert "each audited ticket with its project, ticket, PR number, `stacks`" in text
    assert "python3 <audit>/scripts/stacks.py of craft.md files.json" in text
    assert "`.claude/craft.md` at the PR's `merge_commit_sha`" in text


def test_step_15_ends_the_review_section_with_two_tables() -> None:
    """Decision 15: only when the Review rubric runs; tickets also with none judged."""
    text = audit_step("Report.")
    for part in (
        "When the Review rubric runs, its `## Review` section ends with two tables.",
        (
            "`### Per stack` is the output of "
            "`python3 <audit>/scripts/stacks.py table audit.json`"
        ),
        (
            "`### Rule change tickets` is the output of `python3 <audit>/scripts/"
            "stacks.py tickets issues.json <window start> <window end>`"
        ),
        "the tickets of the `CRAFT` team in every state",
        "so it shows also when no ticket was judged",
        "With `rubric=<name>` for another rubric, neither table is in the report.",
    ):
        assert part in text, part


# Criterion 12: the glossary.


def test_the_glossary_measure_names_the_aggregate_line() -> None:
    """A median per craft version, or a mean on an `Aggregate:` line."""
    assert (
        "Reported per craft version as a median, or as a mean when its rubric item "
        "names the value on an `Aggregate:` line."
    ) in glossary_row("Measure")
