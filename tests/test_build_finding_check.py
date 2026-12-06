# Copyright (C) 2026 Theo van Oostrum
"""The build review runs a finding check before `craft:review` posts it."""

import re

from tests.skill_text import (
    build_review,
    finding_check,
    findings,
    glossary_row,
    item,
    reviewer_task,
    section,
    skill,
    step,
    subsection,
)


def check_step() -> str:
    """Return the step **Check the findings.** of `craft:review`."""
    return step(skill("review"), "Check the findings.")


def layout() -> str:
    """Return `### Layout` of `## Build review`."""
    return subsection(build_review(), "Layout")


def follow_up_review() -> str:
    """Return `## Follow-up review` of `findings.md`."""
    return section(findings(), "Follow-up review")


# Criterion 1: where the check runs, and the general `## Finding check`.


def test_finding_check_takes_other_inputs_of_the_calling_step() -> None:
    """Criterion 1: the calling step can pass other inputs, such as the ticket."""
    inputs = item(finding_check(), "Inputs.")
    assert (
        "Any other input that the calling step names, such as the ticket and the PR."
        in inputs
    )


def test_finding_check_keeps_a_missing_thing_and_the_severity() -> None:
    """Criterion 1: the rule for a missing thing, and no change of severity or label."""
    check = item(finding_check(), "Check.")
    assert (
        "A finding about something missing holds when the checker finds it missing too."
        in check
    )
    assert "The checker never changes a finding's severity or label." in check


# Criterion 2: the review step **Check the findings**.


def test_check_the_findings_sits_between_review_and_post() -> None:
    """Criterion 2: the steps run in this order in `craft:review`."""
    steps = section(skill("review"), "Steps")
    order = [
        "**Review in a fresh agent.**",
        "**Check the findings.**",
        "**Post the review**",
        "**If FAIL:**",
        "**If PASS:**",
    ]
    positions = [steps.index(name) for name in order]
    assert positions == sorted(positions)
    numbers = [re.search(rf"\n(\d+)\. {re.escape(name)}", steps) for name in order]
    assert [int(m.group(1)) for m in numbers if m] == [2, 3, 4, 5, 6]


def test_check_the_findings_starts_one_checker_with_its_inputs() -> None:
    """Criterion 2 and Decision 12: one `finding checker` and the build inputs."""
    text = check_step()
    assert (
        "Start one fresh `finding checker` on its model from `models.md`, as "
        "`## Finding check` in `findings.md` says." in text
    )
    for part in (
        "the review's new `spec`, `rule`, and `lens` findings",
        "the PR head that the review read",
        "the ticket key and PR number",
        "the absolute paths of the rule files that the reviewer got",
        "the **Metrics** and **App evidence** sections of the PR body",
    ):
        assert part in text, part
    assert (
        "For a gallery or app evidence finding, the checker also reads the "
        "screenshots on the ticket and each gallery page that the finding names."
        in text
    )


def test_check_the_findings_writes_the_review_to_post() -> None:
    """Criterion 2: drops move, held places stay, citations of a drop get a note."""
    text = check_step()
    assert (
        "Then write the review to post: move each dropped finding to **Dropped**, "
        "keep only the places that hold, and write the verdict line from the "
        "findings that hold." in text
    )
    assert (
        "In the **Functional part**, add `(finding <n> dropped: <reason>)` after each "
        "answer that cites a dropped finding, and keep the reviewer's answer." in text
    )


def test_post_the_review_posts_the_checked_review() -> None:
    """Criterion 2: **Post the review** posts the review that the check wrote."""
    text = section(skill("review"), "Steps")
    assert (
        "4. **Post the review** that **Check the findings** wrote as a PR comment."
        in text
    )


# Criterion 3: **Dropped** in the layout.


def test_layout_gives_the_dropped_line_form() -> None:
    """Criterion 3 and Decision 9: the line form and the empty form."""
    text = layout()
    assert (
        "**Dropped**: each finding that the finding check dropped, with its number, "
        "its label, what and where, and `— dropped: <reason>`, or `**Dropped:** none`."
        in text
    )
    assert "A dropped finding counts in no other list and not in the verdict line." in (
        text
    )


def test_build_review_finding_check_keeps_the_number() -> None:
    """Criterion 3: a finding keeps its number, also in **Dropped**."""
    text = item(build_review(), "Finding check.")
    assert "A finding keeps its number, also in **Dropped**." in text


# Criterion 4: the verdict counts only the findings that hold.


def test_build_review_verdict_counts_only_held_findings() -> None:
    """Criterion 4: the verdict line counts only the findings that hold."""
    text = item(build_review(), "Finding check.")
    assert (
        "The review step runs **Finding check** on each `spec`, `rule`, and `lens` "
        "finding of a build review before it posts it, as `craft:review` says." in text
    )
    assert "The verdict line counts only the findings that hold." in text


def test_fail_and_pass_read_the_posted_verdict() -> None:
    """Criterion 4: **If FAIL** and **If PASS** read the posted verdict."""
    fail = step(skill("review"), "If FAIL:")
    assert "the verdict line of the posted review" in fail
    assert (
        "A review whose blocking findings were all dropped is PASS, and goes to "
        "**If PASS**." in fail
    )


def test_retries_count_a_fail_of_the_posted_review() -> None:
    """Criterion 4: **Retries** counts a FAIL of the posted review in `craft:review`."""
    text = skill("rules")
    assert (
        "a FAIL from the fresh reviewer in `craft:plan`, a FAIL of the posted review "
        "in `craft:review`" in text
    )
    assert "a FAIL from the fresh reviewer in `craft:plan` or `craft:review`" not in (
        text
    )


# Criterion 5: lessons.


def test_lessons_are_not_checked_and_follow_their_source() -> None:
    """Criterion 5: no check on a `lesson`; a lesson of a dropped finding is dropped."""
    text = item(build_review(), "Finding check.")
    assert (
        "It checks no `lesson`; a `lesson` with the source `from <n>` whose finding "
        "`<n>` is dropped is dropped with it, with the reason `source <n> dropped`."
        in text
    )
    assert "`source <n> dropped`" in check_step()


# Criteria 6 and 7: the follow-up review.


def test_follow_up_checks_only_new_findings() -> None:
    """Criterion 6: only the findings on the `New findings:` line are checked."""
    text = follow_up_review()
    assert (
        "Its finding check checks only the findings that are new in this review: not "
        "a finding copied forward, not a `still open` or `kept` finding, and not an "
        "outcome line." in text
    )
    assert (
        "A build follow-up review writes the line `New findings: <n>, <n>`, or "
        "`New findings: none`, right before **Files read**: the numbers of the "
        "findings that are new in this review." in text
    )


def test_reviewer_task_writes_the_new_findings_line() -> None:
    """Criterion 6: the follow-up reviewer writes the `New findings:` line."""
    task = reviewer_task()
    assert (
        "In a follow-up review, write the line `New findings: <n>, <n>`, or "
        "`New findings: none`, right before **Files read**" in task
    )


def test_no_new_finding_starts_no_checker() -> None:
    """Criterion 6: no new `spec`, `rule`, or `lens` finding starts no checker."""
    assert (
        "When the review has no new `spec`, `rule`, or `lens` finding, start no "
        "checker, and **Dropped** says `**Dropped:** none`." in check_step()
    )


def test_follow_up_does_not_copy_dropped() -> None:
    """Criterion 7: no copy of **Dropped**, and no outcome line for a drop."""
    assert (
        "It does not copy **Dropped** forward, and no outcome line names a dropped "
        "finding." in follow_up_review()
    )


# Criterion 8: the merge gate.


def test_owner_can_turn_a_dropped_finding_into_feedback() -> None:
    """Criterion 8: **The gate** in `craft:rules` names dropped findings."""
    assert (
        "The owner can turn a non-blocking finding or a dropped finding from the gate "
        "into feedback." in skill("rules")
    )


# Criterion 9: no answer, and a failed checker.


def test_a_failed_checker_keeps_every_finding() -> None:
    """Criterion 9: no answer holds; one more start; two failures keep every finding."""
    text = check_step()
    assert "A finding without an answer holds." in text
    assert (
        "When the checker fails or returns no result, start it once more; when it "
        "fails again, every finding holds, and the review says "
        "`Finding check: failed — <reason>` right above **Dropped**." in text
    )
    assert (
        "When the finding check failed, the line `Finding check: failed — <reason>` "
        "stands right above **Dropped**." in layout()
    )


# Criterion 10: `rule` severity and the glossary.


def test_glossary_finding_check_names_the_build_review() -> None:
    """Criterion 10: **Finding check** in `GLOSSARY.md` names the build review."""
    assert (
        "The build review runs one before it posts a review, and the codebase review "
        "runs one per module before it files tickets." in glossary_row("Finding check")
    )
