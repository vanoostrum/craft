# Copyright (C) 2026 Theo van Oostrum
"""From the third failed review on, the fix steps back before it patches."""

import pytest

from tests.skill_text import (
    SPEC_APPROACH,
    findings,
    glossary_row,
    numbered_step,
    plan_review_step,
    section,
    skill,
)

# The sentence that each fix step adds to point to the step back.
STEP_BACK_FIRST = "step back first, as **Step back** in `findings.md` says."


def step_back() -> str:
    """Return `## Step back` of `findings.md`."""
    return section(findings(), "Step back")


# `## Step back`: when it runs, and its four parts.


def test_step_back_follows_the_ripple_check() -> None:
    """`## Step back` comes right after `## Ripple check`."""
    text = findings()
    assert text.index("\n## Ripple check\n") < text.index("\n## Step back\n")
    assert text.index("\n## Step back\n") < text.index("\n## At the gate\n")


@pytest.mark.parametrize(
    "part",
    [
        (
            "2. Name their common cause: the class of problem, and the part of "
            "the approach that let it in, or say that they have none."
        ),
        "3. Decide: keep the approach, or change it.",
        "4. Fix as **Ripple check** says.",
    ],
)
def test_step_back_has_four_parts(part: str) -> None:
    """List, cause, decide, then fix."""
    assert part in step_back()


# What a failed review is, how the fix counts, and no failed attempt.


def test_the_build_review_counts_after_the_finding_check() -> None:
    """A review whose blocking findings were all dropped is no failed review."""
    assert (
        "For the build review, that is the posted review after the finding check."
        in step_back()
    )


def test_a_step_back_adds_and_saves_no_failed_attempt() -> None:
    """The fifth failed attempt still escalates."""
    assert (
        "A step back adds no failed attempt and saves none: the fifth failed "
        "attempt escalates by Retries in `craft:rules`." in step_back()
    )


# The spec and plan fixes step back; owner decisions are asked.


def test_plan_review_fix_steps_back() -> None:
    """`craft:plan` step 9."""
    assert f"From the third failed review on, {STEP_BACK_FIRST}" in plan_review_step()


# The step back lines of the gates.


@pytest.mark.parametrize(
    ("name", "gate"),
    [("plan", "Gate.")],
)
def test_each_gate_lists_the_step_back_lines(name: str, gate: str) -> None:
    """The spec gate, the plan gate, and the merge gate."""
    assert (
        "the step back lines that **At the gate** in `findings.md` lists"
        in numbered_step(skill(name), gate)
    )


# Retries and the glossary.


def test_glossary_defines_step_back() -> None:
    """A new row after **Gate cycle**."""
    assert glossary_row("Step back") == (
        "| Step back | The part of a fix after the third and fourth failed review "
        "of the same spec, plan, or PR: it lists every blocking finding so far, "
        "names their common cause, and keeps or changes the approach before the "
        "ripple check. The fix summary says which, and why. |"
    )


def test_glossary_follow_up_names_the_step_back_findings() -> None:
    """The **Follow-up review** row names what a step back lists."""
    assert (
        "It checks the earlier blocking findings, the changed text, the new "
        "decisions of the fix, every place that states a changed rule, and, after "
        "a step back, each finding that the step back lists."
        in glossary_row("Follow-up review")
    )


# The counts start again, and the next review is a full review.


def test_step_back_counts_only_after_a_spec_approach_escalation() -> None:
    """`## Step back` restarts the count."""
    assert f"After a {SPEC_APPROACH}` comment, count only after it." in step_back()


def test_reviewer_gets_no_previous_review_after_the_escalation() -> None:
    """`craft:review` **Review in a fresh agent**."""
    text = numbered_step(skill("review"), "Review in a fresh agent.")
    assert (
        "The first review of the PR, and the first review after a "
        f"{SPEC_APPROACH}` comment, is a full review: give it no previous review."
        in text
    )
