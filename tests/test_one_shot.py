# Copyright (C) 2026 Theo van Oostrum
"""`mode=one-shot` specs every ticket up front, then builds and merges without gates."""

import pytest

from tests.skill_text import (
    SKILLS,
    after,
    frontmatter,
    in_order,
    models,
    numbered_step,
    one_shot,
    paragraph,
    rules_bullet,
    section,
    skill,
    spec_one_shot_step,
    spec_review,
    table,
    table_row,
)

# The first cells of the rows of the phase table in **One-shot** of `craft:next`.
SUCCESS_ROW = "a `🤖 one-shot: success` comment"
PARTIAL_ROW = "a `🤖 one-shot: partial` comment as its latest `🤖 one-shot:` comment"


def test_plan_takes_the_mode_argument() -> None:
    """`craft:plan` lists `mode=` in its argument hint."""
    hint = frontmatter(SKILLS / "plan" / "SKILL.md")["argument-hint"]
    assert "mode=<gated|one-shot>" in hint


def test_rules_define_the_mode_argument() -> None:
    """The steering table in `craft:rules` defines `mode=` with default `gated`."""
    assert "`gated`" in table_row(skill("rules"), "`mode=<gated|one-shot>`")


def test_rules_describe_one_shot_mode() -> None:
    """`craft:rules` describes the one-shot flow: only the plan gate, two lanes."""
    text = section(skill("rules"), "One-shot mode")
    assert "only one approval from the owner: the plan gate" in text
    assert "🤖 Gate: launch" not in text
    assert "in parallel" in text
    assert "staging" in text
    assert "production" in text


def test_launch_gate_is_an_old_marker() -> None:
    """The gate rule keeps the launch gate only as an old marker."""
    gate = rules_bullet("The gate")
    assert "🤖 Gate: launch" in gate
    assert "old marker" in gate
    assert "launch" not in section(skill("rules"), "Terms")


def test_plan_lists_manual_actions_and_paid_services_up_front() -> None:
    """A one-shot plan lists owner actions and paid services before the gate."""
    step = numbered_step(skill("plan"), "Up front.")
    assert "Paid services" in step
    assert "Owner checklist" in step


def test_next_has_the_one_shot_lanes() -> None:
    """`craft:next` runs two lanes, a plan-scope review, and a report."""
    text = one_shot()
    for part in (
        "Spec lane",
        "Build lane",
        "Plan-scope review",
        "Needs human notice",
        "Resume",
        "Done report",
    ):
        assert f"**{part}.**" in text
    assert "👍" not in text


@pytest.mark.parametrize("name", ["spec", "review", "merge", "build"])
def test_ticket_steps_handle_one_shot(name: str) -> None:
    """Each ticket step says what changes for a ticket with `mode=one-shot`."""
    assert "`mode=one-shot`" in skill(name)


def test_one_shot_spec_skips_the_spec_gate() -> None:
    """A one-shot spec goes to Ready to build without a spec gate."""
    rule = paragraph(section(skill("spec"), "One-shot"), "**One-shot.**")
    assert "Do not post `🤖 Gate: spec`" in rule
    assert "Ready to build" in spec_one_shot_step("Ready.")


def test_one_shot_merge_needs_a_reviewed_spec() -> None:
    """Without a merge gate, `craft:merge` needs a reviewed spec."""
    step = numbered_step(skill("merge"), "Check the gate.")
    assert "the spec must have passed review, as step 1 of `craft:build` says" in step
    assert "must end with a PASS verdict line" in step


def test_one_shot_build_does_not_need_a_spec_gate() -> None:
    """`craft:build` accepts a reviewed spec for one-shot tickets."""
    step = numbered_step(skill("build"), "Check that the ticket is ready.")
    check = after(step, "The spec gate must be approved.", "\n")
    assert "`mode=one-shot`" in check
    assert "ticket-scope `🤖 spec review:`" in check
    assert "🤖 Gate: launch" in check
    assert "unapproved" in check


def test_one_shot_retries_keep_the_run_going() -> None:
    """After the fifth failure in one-shot mode, Retries starts the next ticket."""
    retries = rules_bullet("Retries")
    assert "run `craft:next`" in after(retries, "In one-shot mode")


def test_next_finds_the_one_shot_phase() -> None:
    """`craft:next` picks the phase of a one-shot run from the plan ticket."""
    assert "Find the phase" in one_shot()


def test_one_shot_success_routes_the_gated_tickets() -> None:
    """After a successful run, `craft:next` runs the tickets with `mode=gated`."""
    assert "`mode=gated`" in table_row(one_shot(), SUCCESS_ROW)


def test_one_shot_phase_table_has_a_partial_row() -> None:
    """A run with a `🤖 one-shot: partial` comment has its own row."""
    assert table_row(one_shot(), PARTIAL_ROW)


def test_one_shot_phase_table_has_no_launch_gate() -> None:
    """No row of the phase table reads the old launch gate."""
    for row in table(one_shot()):
        assert "Gate: launch" not in " ".join(row.values())


def test_one_shot_plan_ticket_stays_open() -> None:
    """With one-shot, the plan ticket stays open for the run and its done report."""
    after = section(skill("plan"), "After approval")
    assert "For `mode=one-shot`, leave it open" in after


def test_spec_review_checks_each_spec_and_all_specs_together() -> None:
    """The spec review checks each spec, and the specs as one system."""
    review = spec_review()
    assert "Check each spec under review on its own" in review
    assert "check it against the other specs, as one system" in review
    assert "**Ticket scope.**" in review
    assert "**Plan scope.**" in review


def test_one_shot_runs_the_spec_review_in_plan_scope() -> None:
    """After the last spec, `craft:next` reviews all specs together."""
    step = numbered_step(one_shot(), "Plan-scope review.")
    assert "plan scope" in step
    assert "Only `craft:next` run from `craft:spec`, or on the owner's request" in step
    assert "newer than the latest `🤖 spec: success`" in step
    assert "back to **Todo**" in step
    assert "`🤖 replan: pending`" in step


def test_gated_spec_runs_the_spec_review_before_the_gate() -> None:
    """In the gated flow, `craft:spec` reviews the spec in ticket scope first."""
    text = skill("spec")
    assert in_order(
        text, ["**Spec review.** For a ticket", "**Gate.** Post `🤖 Gate: spec`"]
    )
    assert "ticket scope" in numbered_step(text, "Spec review.")


def test_spec_reviewer_has_a_model() -> None:
    """`models.md` names the model of the spec reviewer."""
    text = models()
    assert "| spec reviewer |" in text


def test_spec_treats_a_spec_review_as_feedback() -> None:
    """`craft:spec` grills again on the problems the spec review found."""
    assert "`🤖 spec review:` comment" in skill("spec")


def test_one_shot_done_report_starts_no_product_plan() -> None:
    """An environment plan is never one-shot, so no product plan starts here."""
    text = one_shot()
    assert "Product brief" not in text
    assert "craft:plan` on the product brief" not in text
