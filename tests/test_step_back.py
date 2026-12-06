# Copyright (C) 2026 Theo van Oostrum
"""From the third failed review on, the fix steps back before it patches."""

import pytest

from tests.skill_text import (
    bullet,
    findings,
    follow_up_review,
    glossary_row,
    section,
    skill,
    step,
)

# The fixed escalation comment of a build step back that blames the spec.
SPEC_APPROACH = "`🤖 build: escalated — spec approach"
# The sentence that each fix step adds to point to the step back.
STEP_BACK_FIRST = "step back first, as **Step back** in `findings.md` says."


def step_back() -> str:
    """Return `## Step back` of `findings.md`."""
    return section(findings(), "Step back")


def one_shot_step(name: str) -> str:
    """Return the numbered item `name` of the One-shot loop of `craft:spec`."""
    return step(section(skill("spec"), "One-shot"), name)


def build_fix() -> str:
    """Return `## Fix` of `craft:build`."""
    return section(skill("build"), "Fix")


def retries() -> str:
    """Return the **Retries** bullet of `craft:rules`."""
    return bullet(skill("rules"), "Retries.")


# Criterion 1: the section, when it runs, and its four parts.


def test_step_back_follows_the_ripple_check() -> None:
    """`## Step back` comes right after `## Ripple check`."""
    text = findings()
    assert text.index("\n## Ripple check\n") < text.index("\n## Step back\n")
    assert text.index("\n## Step back\n") < text.index("\n## At the gate\n")


def test_step_back_runs_from_the_third_failed_review() -> None:
    """The third failed review and each one after it start a step back."""
    assert (
        "A fix after the third failed review of the same spec, plan, or PR, and "
        "after each failed review after it, steps back before the ripple check."
        in step_back()
    )


def test_the_plan_scope_review_gets_no_step_back() -> None:
    """Only the build, ticket-scope spec, and plan reviews count."""
    assert "The plan-scope review in `craft:next` gets no step back." in step_back()


@pytest.mark.parametrize(
    "part",
    [
        (
            "1. List every blocking finding and every item of owner feedback of "
            "every review of this spec, plan, or PR so far."
        ),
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


# Criterion 2: what a failed review is, how the fix counts, and no attempt.


def test_a_failed_review_ends_in_fail_and_counts_as_a_failed_attempt() -> None:
    """The three reviews that can fail, by the attempt they cost."""
    assert (
        "A failed review is a build review in `craft:review`, a spec review in "
        "ticket scope, or a plan review in `craft:plan` that ends in FAIL and "
        "counts as a failed attempt." in step_back()
    )


def test_the_build_review_counts_after_the_finding_check() -> None:
    """A review whose blocking findings were all dropped is no failed review."""
    assert (
        "For the build review, that is the posted review after the finding check."
        in step_back()
    )


def test_other_failed_attempts_are_no_failed_reviews() -> None:
    """CI, the app driver, and a merge do not start a step back."""
    assert (
        "CI, the app driver, and a failed merge give failed attempts, but no "
        "failed reviews." in step_back()
    )


def test_the_fix_counts_the_fail_verdict_lines() -> None:
    """The count is the FAIL verdict lines that the retry count holds."""
    assert (
        "Count the FAIL verdict lines of the reviews of this spec, plan, or PR "
        "that count in the retry count." in step_back()
    )


def test_one_shot_counts_after_the_latest_resume() -> None:
    """In one-shot mode a resume starts the count again, for spec and build."""
    assert (
        "In one-shot mode, for a spec and a build alike, count after the latest "
        "`🤖 resume:` comment." in step_back()
    )


def test_a_step_back_adds_and_saves_no_failed_attempt() -> None:
    """The fifth failed attempt still escalates."""
    assert (
        "A step back adds no failed attempt and saves none: the fifth failed "
        "attempt escalates by Retries in `craft:rules`." in step_back()
    )


# Criterion 3: the Step back section of the fix summary.


def test_fix_summary_starts_with_the_step_back_section() -> None:
    """Ripple check step 4 gives the line forms and the findings by cause."""
    assert (
        "After a step back, the fix summary starts with a **Step back** section: "
        "the line `**Step back:** kept — <why>` or "
        "`**Step back:** changed — <what changed and why>`, then each blocking "
        "finding and each item of owner feedback so far, grouped by cause, with "
        "the link of its review." in section(findings(), "Ripple check")
    )


# Criterion 4: a changed approach stays inside the spec or the decisions.


def test_a_changed_approach_stays_inside_its_bounds() -> None:
    """Spec for a build; owner decisions and plan for a spec or a plan."""
    assert (
        "A changed approach stays inside the spec for a build, and inside the "
        "owner's decisions and the plan for a spec or a plan." in step_back()
    )


# Criterion 5: the follow-up review checks what the step back lists.


def test_follow_up_checks_each_finding_the_step_back_lists() -> None:
    """An older finding that the fix opened again is blocking."""
    assert (
        "- after a step back, each blocking finding and each item of owner "
        "feedback that the **Step back** section lists: fixed or not. An older "
        "finding that the fix opened again is a blocking finding." in follow_up_review()
    )


# Criterion 6: the build escalates a step back that blames the spec.


def test_build_fix_steps_back_from_the_third_failed_review() -> None:
    """`craft:build` **Fix** points to the step back."""
    assert f"From the third failed review on, {STEP_BACK_FIRST}" in build_fix()


def test_build_escalates_a_spec_that_causes_the_findings() -> None:
    """No fix: the ticket goes back to Todo with the escalation comment."""
    assert (
        "When the step back finds that the spec causes the findings, do not fix: "
        f"move the ticket to **Todo**, comment {SPEC_APPROACH}: <what>`, and tell "
        "the owner." in build_fix()
    )


def test_one_shot_escalation_goes_to_needs_human() -> None:
    """One-shot sends the notice and runs `craft:next`."""
    assert (
        "For `mode=one-shot`, move it to **Needs human** instead, send the Needs "
        "human notice from `craft:next`, and run `craft:next`." in build_fix()
    )


def test_the_escalation_is_no_failed_attempt() -> None:
    """A spec approach escalation does not grow the retry count."""
    assert "This escalation is not a failed attempt." in build_fix()


def test_findings_points_a_spec_blame_to_the_build_fix() -> None:
    """`## Step back` names the cases, and **Fix** holds the escalation."""
    assert (
        "When a build step back finds that the spec causes the findings, such as "
        "a spec that cannot be met without breaking a rule, or two criteria that "
        "contradict each other, the build does not fix, and escalates as **Fix** "
        "in `craft:build` says." in step_back()
    )


def test_spec_grills_only_what_the_step_back_names() -> None:
    """`craft:spec` step 3 handles a `spec approach` escalation."""
    assert (
        "If it sent the ticket back with `spec approach`, grill only the decisions "
        "that its step back names." in skill("spec")
    )


def test_resume_moves_a_spec_approach_ticket_to_todo() -> None:
    """`craft:next` **Resume** sends it back to the spec lane."""
    assert (
        "A stale spec, a `spec approach` escalation, a spec review FAIL, or a "
        "replan: move it to **Todo**." in step(skill("next"), "Resume.")
    )


# Criterion 7: the spec and plan fixes step back; owner decisions are asked.


def test_spec_review_fix_steps_back() -> None:
    """`craft:spec` step 6."""
    text = step(skill("spec"), "Spec review.")
    assert f"From the third failed review on, {STEP_BACK_FIRST}" in text


def test_one_shot_spec_writer_steps_back() -> None:
    """**One-shot** step 2.4: the spec writer steps back."""
    assert (
        "From the third failed review on, the spec writer steps back first, as **Step "
        "back** in `findings.md` says." in one_shot_step("Review.")
    )


def test_one_shot_spec_writer_gets_the_earlier_reviews() -> None:
    """**One-shot** step 2.3: the inputs it needs to step back."""
    assert (
        "After the third failed review and later, give it the earlier reviews and fix "
        "summaries too, so it can step back." in one_shot_step("Write.")
    )


def test_plan_review_fix_steps_back() -> None:
    """`craft:plan` step 9."""
    text = step(skill("plan"), "Review in a fresh agent.")
    assert f"From the third failed review on, {STEP_BACK_FIRST}" in text


def test_a_changed_owner_decision_is_a_grill_round_first() -> None:
    """A spec or plan step back asks the owner before it fixes."""
    assert (
        "When a spec or plan step back would change a decision of the owner, ask "
        "it in chat as a grill round before the fix." in step_back()
    )


# Criterion 8: the gate lines.


def test_at_the_gate_gives_the_step_back_line() -> None:
    """One line per step back, with the fix summary link."""
    assert (
        "Each gate also lists each step back since the previous gate, and the "
        "merge gate each step back of the PR, one line each: `Step back after "
        "review <n>: kept — <why>` or `changed — <why>`, with the link of the fix "
        "summary." in section(findings(), "At the gate")
    )


@pytest.mark.parametrize(
    ("name", "gate"),
    [("spec", "Gate."), ("plan", "Gate."), ("review", "If PASS:")],
)
def test_each_gate_lists_the_step_back_lines(name: str, gate: str) -> None:
    """The spec gate, the plan gate, and the merge gate."""
    assert "the step back lines that **At the gate** in `findings.md` lists" in step(
        skill(name), gate
    )


# Criterion 9: Retries and the glossary.


def test_retries_points_to_the_step_back() -> None:
    """The limit and the escalation stay as they are."""
    text = retries()
    assert (
        "From the third failed review of the same spec, plan, or PR on, the fix "
        "steps back first, as **Step back** in `findings.md` says." in text
    )
    assert "A step gets at most 5 failed attempts." in text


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
        "every place that states a changed rule, and, after a step back, each "
        "finding that the step back lists." in glossary_row("Follow-up review")
    )


# Criterion 10: counts start again, and the next review is a full review.


def test_step_back_counts_only_after_a_spec_approach_escalation() -> None:
    """`## Step back` restarts the count."""
    assert f"After a {SPEC_APPROACH}` comment, count only after it." in step_back()


def test_build_fix_restarts_the_counts_and_asks_a_full_review() -> None:
    """`craft:build` **Fix** after the escalation."""
    assert (
        "After it, the failed attempts and the failed reviews count only after "
        "the escalation comment, and the next review of the PR is a full review."
        in build_fix()
    )


def test_retries_restarts_the_shared_count() -> None:
    """`craft:rules` **Retries**."""
    assert f"After a {SPEC_APPROACH}` comment, the shared count starts again." in (
        retries()
    )


def test_full_review_after_a_spec_approach_escalation() -> None:
    """`findings.md` **Full review**."""
    assert (
        "The first review of a spec, a plan, or a PR is a full review, and so is "
        f"the first review of a PR after a {SPEC_APPROACH}` comment."
        in section(findings(), "Full review")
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


def test_reviewer_gets_no_previous_review_after_the_escalation() -> None:
    """`craft:review` **Review in a fresh agent**."""
    text = step(skill("review"), "Review in a fresh agent.")
    assert (
        "The first review of the PR, and the first review after a "
        f"{SPEC_APPROACH}` comment, is a full review: give it no previous review."
        in text
    )
