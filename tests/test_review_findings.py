# Copyright (C) 2026 Theo van Oostrum
"""Reviews find every blocking problem in one pass, and fixes check their ripple."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.skill_text import (
    GLOSSARY,
    SKILLS,
    SPEC_APPROACH,
    after,
    build_fix,
    checked_line,
    findings,
    follow_up_review,
    non_blocking_list,
    numbered_step,
    plan_review_step,
    reviewer_task,
    ripple_check,
    rules_bullet,
    section,
    skill,
)

BUILD_REVIEW_BLOCKING_CHECKS = 5


# Blocking and non-blocking findings, and the verdict.


def test_findings_defines_blocking_findings() -> None:
    """The blocking list holds every kind of blocking problem."""
    text = section(findings(), "Blocking and non-blocking findings")
    blocking = after(text, "**Blocking**", "**Non-blocking**")
    for kind in (
        "not met or cannot be tested",
        "Review focus",
        "normal path",
        "contradiction",
        "later ticket consumes",
        "security issue",
        "outside the scope",
        "app evidence",
        "without screenshots",
        "difference from the gallery",
        "`design/`",
    ):
        assert kind in blocking


def test_findings_defines_non_blocking_findings() -> None:
    """The non-blocking list holds its kinds, and doubt blocks."""
    for kind in ("an edge case", "wording", "a test that would let"):
        assert kind in non_blocking_list()
    text = section(findings(), "Blocking and non-blocking findings")
    assert "When in doubt, a finding is blocking" in text


def test_findings_fails_only_on_a_blocking_finding() -> None:
    """FAIL needs a blocking finding, and the verdict line names the counts."""
    text = section(findings(), "Verdict")
    assert "FAIL only when it has at least one blocking finding" in text
    assert "PASS — 0 blocking, 2 non-blocking" in text


# **Full review** of `findings.md`.


def test_findings_asks_for_one_complete_pass() -> None:
    """A reviewer checks every criterion, focus line, path, and changed part."""
    text = section(findings(), "Full review")
    assert "one complete pass" in text
    for part in ("acceptance criterion", "Review focus", "**Paths**", "changed file"):
        assert part in text
    assert "all findings at once" in text
    assert "List what you checked" in text


def test_full_review_searches_the_repo_and_lists_the_places() -> None:
    """Each changed rule, term, format, or value is searched in every kind of place."""
    text = section(findings(), "Full review")
    assert "Search the repo for what the spec, the plan, or the PR adds" in text
    assert "For each rule, term, format, or value" in text
    for place in (
        "the glossary",
        "the ADRs",
        "the skills",
        "the code",
        "the tests",
        "the docs",
        "the ticket text",
        "the other specs",
    ):
        assert place in text, place
    assert "List the places you checked" in text
    assert "and the places of the repo search" in text


def test_full_review_checks_siblings_and_the_places_table() -> None:
    """Each finding is checked in sibling steps, and each Places row is checked."""
    text = section(findings(), "Full review")
    assert "check the same pattern in the sibling steps or files" in text
    assert "name each place in the same finding" in text
    assert "each row of the **Places** table" in text


def test_findings_lists_each_changed_file_of_a_pr_in_craft_review() -> None:
    """The clause is scoped to `craft:review`, not the plan review."""
    line = checked_line()
    assert (
        "For a PR in `craft:review`, list each changed file with whether you read"
        " it in full" in line
    )
    assert "craft:plan" not in line


def test_full_review_after_a_spec_approach_escalation() -> None:
    """`findings.md` **Full review**."""
    assert (
        "The first review of a spec, a plan, or a PR is a full review, and so is "
        f"the first review of a PR after a {SPEC_APPROACH}` comment."
        in section(findings(), "Full review")
    )


# **Follow-up review** of `findings.md`.


def test_findings_defines_the_follow_up_review() -> None:
    """A later review checks the earlier findings, the changes, and the ripple."""
    text = follow_up_review()
    assert "each blocking finding of the previous review" in text
    assert "each item of owner feedback" in text
    assert "the changed text" in text
    assert "every place that states a changed rule" in text
    assert "does not review unchanged parts again" in text
    assert "still counts" in text


def test_follow_up_searches_the_changed_rule_itself() -> None:
    """The reviewer does not trust the fix summary's list."""
    text = follow_up_review()
    assert "Search for them yourself" in text


def test_follow_up_never_loses_a_disputed_finding() -> None:
    """A disputed finding is dropped with a reason, or stays."""
    text = follow_up_review()
    assert "disputes" in text
    assert "drop it" in text
    assert "stays blocking" in text
    assert "never silently lost" in text


def test_follow_up_review_reviews_each_new_decision() -> None:
    """The follow-up review checks each new decision as a full review would."""
    text = follow_up_review()
    assert "each item under **New decisions** in the fix summaries" in text
    assert "as a full review would check it" in text


def test_follow_up_review_holds_the_stop_rule() -> None:
    """After gate feedback, only the fix's own text."""
    text = follow_up_review()
    assert (
        "After owner feedback at a gate, report a new non-blocking finding only "
        "when it is about the text or the code that the fix changed" in text
    )
    assert "Report nothing else that is non-blocking" in text
    assert "A blocking problem still counts anywhere" in text


def test_follow_up_checks_each_finding_the_step_back_lists() -> None:
    """An older finding that the fix opened again is blocking."""
    assert (
        "- after a step back, each blocking finding and each item of owner "
        "feedback that the **Step back** section lists: fixed or not. An older "
        "finding that the fix opened again is a blocking finding." in follow_up_review()
    )


def test_follow_up_review_excepts_the_review_after_the_escalation() -> None:
    """The first sentence of **Follow-up review**."""
    assert (
        follow_up_review()
        .strip()
        .startswith(
            "Each later review of the same spec, plan, or PR, in the same scope, is a "
            "follow-up review, except the first review of a PR after a "
            f"{SPEC_APPROACH}` comment."
        )
    )


# **Ripple check** of `findings.md`.


def test_findings_defines_the_ripple_check() -> None:
    """A fix searches every place that states the changed rule, and fixes them."""
    text = ripple_check()
    assert "every place that states it" in text
    for place in ("the spec", "the other specs", "the skills", "the tests", "docs"):
        assert place in text
    assert "in the same fix" in text


def test_fix_summary_starts_with_the_step_back_section() -> None:
    """Ripple check step 4 gives the line forms and the findings by cause."""
    assert (
        "After a step back, the fix summary starts with a **Step back** section: "
        "the line `**Step back:** kept — <why>` or "
        "`**Step back:** changed — <what changed and why>`, then each blocking "
        "finding and each item of owner feedback so far, grouped by cause, with "
        "the link of its review." in ripple_check()
    )


# The review tasks and the steps that call them.


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("review", lambda: numbered_step(skill("review"), "Review in a fresh agent.")),
        ("plan", plan_review_step),
    ],
)
def test_review_tasks_follow_findings(name: str, text: Callable[[], str]) -> None:
    """Each review task tells the reviewer to follow `findings.md`."""
    assert "`findings.md`" in text(), name


@pytest.mark.parametrize(
    "path", sorted(SKILLS.rglob("*.md")), ids=lambda p: str(p.relative_to(SKILLS))
)
def test_no_skill_lists_real_problems_only(path: Path) -> None:
    """No skill file keeps the old review instruction, in any case."""
    text = path.read_text(encoding="utf-8").lower()
    assert "list real problems only" not in text
    assert "is a real problem" not in text


def test_build_review_marks_its_checks() -> None:
    """The build review's checks are blocking findings."""
    text = numbered_step(skill("review"), "Review in a fresh agent.")
    assert text.count("is a blocking finding") >= BUILD_REVIEW_BLOCKING_CHECKS


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("review", lambda: numbered_step(skill("review"), "Review in a fresh agent.")),
        ("plan", plan_review_step),
        ("next", lambda: numbered_step(skill("next"), "Plan-scope review.")),
    ],
)
def test_calling_steps_pass_the_follow_up_inputs(
    name: str, text: Callable[[], str]
) -> None:
    """A follow-up reviewer gets the previous review and the fix summaries."""
    assert "the previous review" in text(), name
    assert "fix summaries" in text(), name


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("next", lambda: numbered_step(skill("next"), "Plan-scope review.")),
    ],
)
def test_verdict_templates_carry_the_counts(name: str, text: Callable[[], str]) -> None:
    """Each `🤖 spec review:` template names the counts."""
    assert "<n> blocking, <m> non-blocking" in text(), name


# The fix steps, and the plan-scope FAIL.


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("build", lambda: skill("build")),
        ("plan review", plan_review_step),
        ("rules gate", lambda: rules_bullet("The gate")),
    ],
)
def test_fix_steps_run_the_ripple_check(name: str, text: Callable[[], str]) -> None:
    """Every fix step follows the ripple check in `findings.md`."""
    assert "**Ripple check** in `findings.md`" in text(), name


def test_build_fixes_review_fails_and_merge_gate_feedback() -> None:
    """`craft:build` runs the ripple check after a review FAIL and gate feedback."""
    fix = build_fix()
    assert "review FAIL" in fix
    assert "merge gate" in fix
    assert "PR comment" in fix


def test_plan_scope_fail_acts_on_blocking_findings_only() -> None:
    """Only blocking findings send a ticket back to Todo."""
    text = numbered_step(skill("next"), "Plan-scope review.")
    assert "blocking finding" in text
    assert "A ticket with only non-blocking findings stays" in text


def test_rules_one_shot_sends_back_only_blocking_findings() -> None:
    """Item 4 of One-shot mode in `craft:rules` names blocking findings."""
    text = numbered_step(skill("rules"), "Plan-scope review.")
    assert "A blocking finding in a ticket" in text


# The gates and the done report.


def test_done_report_counts_non_blocking_findings() -> None:
    """The one-shot done report counts the non-blocking findings per ticket."""
    report = numbered_step(skill("next"), "Done report.")
    assert "non-blocking findings" in report
    assert "per ticket" in report


# The Paths table and the split proposal.


# The glossary.


def test_glossary_has_the_review_terms() -> None:
    """`GLOSSARY.md` names the new terms."""
    glossary = GLOSSARY.read_text(encoding="utf-8")
    for term in (
        "| Finding |",
        "| Blocking finding |",
        "| Non-blocking finding |",
        "| Follow-up review |",
        "| Ripple check |",
    ):
        assert term in glossary


# The reviewer task reads each changed file in full.


def files_read_text() -> str:
    """Return the part of the reviewer task that defines **Files read**."""
    return after(
        reviewer_task(), "add a **Files read** list", "End with the verdict line"
    )


def test_reviewer_opens_each_changed_file_in_full() -> None:
    """Every changed file, test files too, in full."""
    task = reviewer_task()
    assert "open each changed file of the PR in full on the PR branch" in task
    assert "test files too" in task
    assert "do not rely on the diff alone" in task


def test_review_lists_files_read_before_the_verdict() -> None:
    """**Files read** comes before the verdict line, each file marked."""
    task = reviewer_task()
    assert "Before the verdict line, add a **Files read** list" in task
    assert task.index("**Files read**") < task.index("End with the verdict line")
    text = files_read_text()
    assert "read in full or skipped" in text
    assert "in a full review, each changed file of the PR" in text


def test_follow_up_files_read_holds_the_files_the_fix_changed() -> None:
    """A follow-up review lists the files that the fix changed."""
    text = files_read_text()
    assert (
        "in a follow-up review, each file that the fix changed since the previous"
        " review" in text
    )


def test_reviewer_may_skip_deleted_binary_lock_and_generated_files() -> None:
    """The skips, each with its reason."""
    task = reviewer_task()
    assert (
        "You may skip a deleted file, a binary file, a lock file, and a generated"
        " file" in task
    )
    assert "with the reason for each skip" in files_read_text()


def test_follow_up_review_opens_the_files_the_fix_changed() -> None:
    """A follow-up opens the fix's files in full."""
    assert (
        "In a follow-up review, open in full each file that the fix changed since"
        " the previous review" in reviewer_task()
    )


def test_reviewer_task_keeps_the_spec_diff_and_verdict() -> None:
    """The task still reads the spec and diff, and ends the review."""
    task = reviewer_task()
    assert "Read the `## Spec` of the Linear ticket and the PR diff" in task
    assert task.rstrip().endswith("such as `PASS — 0 blocking, 2 non-blocking`.")


def test_reviewer_opens_and_lists_the_file_of_each_cited_test() -> None:
    """A cited test's file is opened and listed."""
    task = reviewer_task()
    assert (
        "open in full the file that holds each test that you cite as evidence for"
        " a criterion or a Review focus line, also when the PR did not change that"
        " file" in task
    )
    assert (
        "name each file that holds a cited test and that the PR did not change" in task
    )
