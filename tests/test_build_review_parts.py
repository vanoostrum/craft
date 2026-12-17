# Copyright (C) 2026 Theo van Oostrum
"""The build review has a Functional and a Technical part, and labels findings."""

from collections.abc import Callable

import pytest

from tests.skill_text import (
    adr,
    after,
    build_review,
    bullet,
    bullet_names,
    findings,
    follow_up_review,
    glossary_row,
    layout,
    numbered_step,
    plan_review_step,
    reviewer_task,
    skill,
    spec_review,
)

LABELS = ("`spec`", "`rule`", "`lens`", "`lesson`")
BLOCKING_RULE_LINES = 3


# Criterion 1: two parts, in the build review only.


def test_build_review_has_two_parts() -> None:
    """The build review has a Functional part and a Technical part."""
    text = build_review()
    assert "The build review in `craft:review` has two parts" in text
    assert "**Functional part**" in text
    assert "**Technical part**" in text


def test_spec_and_plan_reviews_have_no_parts_and_no_labels() -> None:
    """Review focus 5: the spec review and the plan review keep their form."""
    text = build_review()
    assert "The spec review and the plan review have no parts and no labels" in text
    assert "a broken engineering rule is no finding there" in text


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("spec-review.md", spec_review),
        ("plan review", plan_review_step),
    ],
)
def test_spec_and_plan_review_tasks_name_no_labels(
    name: str, text: Callable[[], str]
) -> None:
    """Review focus 5: the other review tasks name no label and no part."""
    body = text()
    for label in LABELS:
        assert label not in body, name
    assert "Technical part" not in body, name


# Criterion 2: the labels and their severity.


# Criterion 3: `rule` findings and new duplicates.


def test_rule_finding_names_its_rule_and_respects_exceptions() -> None:
    """Review focus 2: a `rule` finding names file and rule; an exception holds."""
    text = bullet(build_review(), "`rule`.")
    assert "names its rule by file and bold name" in text
    assert "`(exception: <rule name>)`" in text
    assert "is no finding" in text
    assert "the Technical part names each exception that it applied" in text


def test_new_duplicate_cites_the_right_rule() -> None:
    """A copy of repo code and a copy within the PR cite different rules."""
    text = bullet(build_review(), "New duplicate.")
    assert (
        "A copy of code already in the repo is a `rule` finding against "
        "**Reuse before you write**" in text
    )
    assert (
        "A copy of other new code in the same PR is a `rule` finding against "
        "**Clean up what you touch**" in text
    )
    assert "Each names both places" in text
    assert "at most a `lens` finding" in text


# Criterion 4: `lens` findings.


def test_lens_finding_names_a_smell_or_principle() -> None:
    """A `lens` finding without a named smell or principle is not reported."""
    text = bullet(build_review(), "`lens`.")
    assert "names one smell" in text
    assert "or one principle" in text
    assert "A finding without such a name is not reported" in text
    assert "No style nitpicks" in text


# Criterion 6: layout and line format.


def test_technical_part_always_shows_it_ran() -> None:
    """Review focus 1: with no technical findings, the part still says so."""
    text = layout()
    assert "the rule files read" in text
    assert "the duplicate search" in text
    assert "`No technical findings`" in text


def test_finding_line_starts_with_its_label() -> None:
    """The finding line has the number, then the label in backticks."""
    text = build_review()
    assert "its number, its label in backticks, what and where, then why" in text
    assert "`` 3. `rule` — " in text
    assert "`FAIL — 2 blocking, 3 non-blocking`" in text


# Criterion 7: the blocking list.


def test_blocking_list_has_build_review_rule_findings() -> None:
    """A new duplicate is a `rule` finding of the blocking list."""
    blocking = after(findings(), "**Blocking**", "**Non-blocking**")
    lines = [line for line in blocking.splitlines() if "`rule` finding" in line]
    assert any("a new duplicate of existing code" in line for line in lines)
    assert all("in the build review only" in line for line in lines)
    assert len(lines) == BLOCKING_RULE_LINES


# Criterion 12: follow-up review.


# Criterion 10: the merge gate.


# Criteria 8 and 9: the reviewer task.


def test_reviewer_writes_both_parts_with_labels() -> None:
    """The reviewer task asks for both parts and the labels of `## Build review`."""
    task = reviewer_task()
    assert (
        "the **Functional part** and the **Technical part** "
        "of `## Build review` in `findings.md`" in task
    )
    assert "with one label for each finding, as `## Build review` says" in task


def test_reviewer_searches_for_duplicates_and_judges_structure() -> None:
    """Absorbs CRAFT-96: a duplicate search and structure as `lens` findings."""
    task = reviewer_task()
    assert "For each new function, type, or constant in the PR, search the repo" in task
    assert "structure and fit of the change" in task
    assert (
        "report each problem as a `lens` finding, as the `lens` bullet of "
        "`## Build review` says" in task
    )


def test_reviewer_reports_a_test_seam_break_as_a_rule_finding() -> None:
    """A test below the seam that repeats a seam test is a blocking `rule` finding."""
    task = reviewer_task()
    assert (
        "Check that the tests follow the test seam rule in the base copy of "
        "`CLAUDE.md` that you got, and report a break as the `rule` bullet of "
        "`## Build review` says." in task
    )
    assert "by its bold name when you got that file" in task
    rule = bullet(build_review(), "`rule`.")
    assert (
        "A test that breaks the test seam rule, such as a test below the seam that "
        "only repeats a test at the seam, is a `rule` finding." in rule
    )


# Criterion 11: the done report.


def test_done_report_lists_lens_findings_per_ticket() -> None:
    """The one-shot done report lists each `lens` finding of each ticket."""
    report = numbered_step(skill("next"), "Done report.")
    assert (
        "each `lens` finding of each ticket's latest build review, one line each with "
        "its smell or principle and a link to the review, without the `gone` findings "
        "and the findings in **Dropped**" in report
    )
    assert "non-blocking findings per ticket" in report


# Domain docs.


def test_adr_0012_lets_spec_findings_be_non_blocking() -> None:
    """ADR 0012: a `spec` finding follows the blocking list."""
    line = next(
        line for line in adr("0012").splitlines() if line.startswith("- `spec`:")
    )
    assert (
        "Blocking or non-blocking, as the blocking list in `findings.md` says" in line
    )


# Owner feedback on a `lesson` (review 1, finding 1).


def test_functional_part_checks_the_paths_rows_everywhere() -> None:
    """Each place that lists the Functional part's checks names the Paths rows."""
    places = {
        "definition": after(build_review(), "- The **Functional part**", "\n"),
        "layout": after(build_review(), "1. `### Functional part`", "\n"),
        "glossary": glossary_row("Functional part"),
    }
    for name, line in places.items():
        assert "**Paths**" in line, name


# `## Build review`: a project rule change, and the blocking list.


def project_rule_change() -> str:
    """Return the bullet **Project rule change.** of `## Build review`."""
    return bullet(build_review(), "Project rule change.").strip()


def test_project_rule_change_follows_new_duplicate() -> None:
    """Criterion 7: the new bullet sits right after **New duplicate**."""
    names = bullet_names(build_review())
    assert names[names.index("New duplicate.") + 1] == "Project rule change."


def test_project_rule_change_says_the_review_reads_the_base_copies() -> None:
    """Criterion 7: the reviewer and the checker read the base branch copies."""
    assert project_rule_change().startswith(
        "The reviewer and the finding checker read `docs/engineering.md` and "
        "`CLAUDE.md` as the base branch holds them."
    )


def test_project_rule_change_says_what_counts() -> None:
    """Criterion 7: what a project rule change is."""
    assert (
        "A project rule change is a change to `docs/engineering.md`, also a new one, "
        "or to the text of a `CLAUDE.md` line that the base copy's `## In CLAUDE.md` "
        "lists, or, with no base `docs/engineering.md`, to the test seam line."
        in project_rule_change()
    )


def test_project_rule_change_is_read_from_the_pr_diff() -> None:
    """Criterion 7: a rule the base gained after the branch was cut is no change."""
    assert (
        "The reviewer reads each change from the PR diff, from the merge base to the "
        "head." in project_rule_change()
    )


def test_project_rule_change_lets_moved_links_pass() -> None:
    """Criterion 7, Review focus 3: a link that follows its moved line is no finding."""
    assert (
        "An `## In CLAUDE.md` link whose line number moves to the same unchanged line "
        "is no finding." in project_rule_change()
    )


def test_the_rule_bullet_cites_by_the_base_copy() -> None:
    """Criterion 7: the `rule` bullet cites by the base copy that the reviewer got."""
    assert (
        "It cites the `## In CLAUDE.md` bullet of `docs/engineering.md` by its bold "
        "name when the reviewer got the base copy of that file, and otherwise "
        "`CLAUDE.md` and the bold name of the line that holds the rule, such as "
        "`CLAUDE.md` **Test seams**." in build_review()
    )


# `## Follow-up review`: the outcome words.


def test_a_build_follow_up_review_names_an_outcome_word() -> None:
    """Paragraph 6: the spec and plan reviews keep their words."""
    assert (
        "In a spec review or a plan review, name each earlier blocking finding as "
        "fixed, dropped, or still open. In a build review, name it with an outcome "
        "word, as the next paragraph says. So a finding is never silently lost."
    ) in follow_up_review()


def test_earlier_blocking_findings_has_one_line_per_finding() -> None:
    """Paragraph 7: the line format and the meaning of each outcome."""
    text = follow_up_review()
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
    assert "Items of owner feedback get no outcome word." in follow_up_review()


def test_the_layout_puts_earlier_findings_before_blocking() -> None:
    """A new **Layout** item 3, right before **Blocking**."""
    earlier = (
        "3. In a follow-up review, **Earlier blocking findings**: one outcome line "
        "for each blocking finding of the previous review, as **Follow-up review** "
        "says.\n4. **Blocking**, then **Non-blocking**"
    )
    assert earlier in layout()


def test_spec_and_plan_reviews_have_no_earlier_blocking_findings_list() -> None:
    """Decision 3: no outcome word outside the build review."""
    review = spec_review()
    for text in (skill("plan"), review):
        assert "Earlier blocking findings" not in text
