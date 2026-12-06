# Copyright (C) 2026 Theo van Oostrum
"""The build review runs a finding check before `craft:review` posts it."""

import re

from tests.skill_text import (
    build_review,
    findings,
    glossary_row,
    intro,
    item,
    reviewer_task,
    section,
    skill,
    step,
    subsection,
    table_row,
)


def finding_check() -> str:
    """Return `## Finding check` of `findings.md`."""
    return section(findings(), "Finding check")


def check_step() -> str:
    """Return the step **Check the findings.** of `craft:review`."""
    return step(skill("review"), "Check the findings.")


def layout() -> str:
    """Return `### Layout` of `## Build review`, up to the line form of a finding."""
    return subsection(build_review(), "Layout").split("\nEach finding is one line", 1)[
        0
    ]


def follow_up_build_paragraph() -> str:
    """Return the build paragraph of `## Follow-up review` in `findings.md`."""
    text = section(findings(), "Follow-up review")
    return next(
        part
        for part in text.split("\n\n")
        if part.startswith("In a build review, a follow-up review lists")
    )


def at_the_gate() -> str:
    """Return `## At the gate` of `findings.md`."""
    return section(findings(), "At the gate")


# Criterion 1: where the check runs, and the general `## Finding check`.


def test_findings_intro_names_the_build_review() -> None:
    """Criterion 1: **Finding check** holds in the build and codebase reviews."""
    assert (
        "**Finding check** holds only where a step calls it: today, the build review "
        "and the codebase review." in intro(findings())
    )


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


def test_layout_puts_dropped_between_non_blocking_and_gone() -> None:
    """Criterion 3: **Dropped** after **Non-blocking** and before **Gone**."""
    text = layout()
    order = ["**Blocking**, then **Non-blocking**", "**Dropped**", "**Gone**"]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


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


def test_merge_skips_a_lesson_in_dropped() -> None:
    """Criterion 5: `craft:merge` never writes or files a lesson in **Dropped**."""
    text = skill("merge")
    assert (
        "each proposed rule of the latest review that is not `gone` and not in "
        "**Dropped**" in text
    )
    assert (
        "For each `lesson` of the latest review that is not `gone` and not in "
        "**Dropped**:" in text
    )


def test_done_report_leaves_out_dropped_findings() -> None:
    """Criterion 5: the done report's `lens` and `lesson` lines skip **Dropped**."""
    report = step(skill("next"), "Done report.")
    for kind in ("`lens` finding", "`lesson`"):
        line = next(line for line in report.splitlines() if f"each {kind}" in line)
        assert "without the `gone` findings and the findings in **Dropped**" in line


def test_one_shot_gate_paragraph_leaves_out_dropped_findings() -> None:
    """Criterion 5: the one-shot paragraph of **At the gate** leaves out **Dropped**."""
    assert (
        "lists each `lens` finding and each `lesson` that is not `gone` and not in "
        "**Dropped**" in at_the_gate()
    )


# Criteria 6 and 7: the follow-up review.


def test_follow_up_checks_only_new_findings() -> None:
    """Criterion 6: only the findings on the `New findings:` line are checked."""
    text = follow_up_build_paragraph()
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


def test_layout_names_the_new_findings_line() -> None:
    """Criterion 6: the layout has the `New findings:` line before **Files read**."""
    text = layout()
    assert text.index("`New findings:`") < text.index("**Files read**")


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
        "finding." in follow_up_build_paragraph()
    )


# Criterion 8: the merge gate.


def test_at_the_gate_has_four_lists() -> None:
    """Criterion 8: **Dropped findings** is the fourth list."""
    text = at_the_gate()
    assert "go into four lists" in text
    order = ["**Lens findings**", "**Proposed rules**", "**Dropped findings**"]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)
    assert (
        "each finding that the finding check dropped, with its reason. The owner can "
        "turn one into feedback, which the build fixes." in text
    )
    assert "`**Dropped findings:** none`" in text
    assert "Below the last list, the gate says:" in text


def test_merge_gate_step_has_four_lists() -> None:
    """Criterion 8: **If PASS** posts the four lists."""
    text = step(skill("review"), "If PASS:")
    assert "in four lists" in text
    order = [
        "**Lens findings**",
        "**Non-blocking findings**",
        "**Proposed rules**",
        "**Dropped findings**",
    ]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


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


def test_rule_blocks_once_the_check_keeps_it() -> None:
    """Criterion 10: the **Labels** row and the glossary line."""
    assert table_row(build_review(), "`rule`").endswith(
        "| Always blocking, once the finding check keeps it. |"
    )
    assert (
        "`rule` always blocks in a build review, once the finding check keeps it"
        in glossary_row("Finding label")
    )


def test_glossary_finding_check_names_the_build_review() -> None:
    """Criterion 10: **Finding check** in `GLOSSARY.md` names the build review."""
    assert (
        "The build review runs one before it posts a review, and the codebase review "
        "runs one per module before it files tickets." in glossary_row("Finding check")
    )


def test_when_in_doubt_is_unchanged() -> None:
    """Criterion 10: the reviewer's rule stays as it is."""
    assert "When in doubt, a finding is blocking. Say why." in findings()
