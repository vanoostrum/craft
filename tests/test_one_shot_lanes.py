# Copyright (C) 2026 Theo van Oostrum
"""One-shot runs one spec session and a parallel build lane, with no launch gate."""

import pytest

from tests.skill_text import (
    README,
    SKILLS,
    after,
    item,
    numbered_step,
    one_shot,
    readme_section,
    rules_bullet,
    rules_one_shot,
    section,
    skill,
)


def texts() -> dict[str, str]:
    """Return every skill text and the README, by name."""
    found = {
        path.parent.name: path.read_text(encoding="utf-8")
        for path in SKILLS.glob("*/SKILL.md")
    }
    found["README.md"] = README.read_text(encoding="utf-8")
    return found


@pytest.mark.parametrize("name", sorted(texts()))
def test_no_launch_gate_or_one_shot_phase_is_left(name: str) -> None:
    """No text names the launch gate as a stop, or a one-shot spec or build phase."""
    text = texts()[name].lower()
    assert "launch gate" not in text
    assert "spec phase" not in text
    assert "build phase" not in text


def test_old_launch_marker_only_where_it_is_read() -> None:
    """`🤖 Gate: launch` stays only in the steps that read it from older runs."""
    holders = {name for name, text in texts().items() if "🤖 Gate: launch" in text}
    assert holders == {"rules", "next", "build"}


def test_next_points_old_launch_plans_to_build() -> None:
    """`craft:next` points to step 1 of `craft:build` for plans from before 2.8."""
    old = item(skill("next"), "Plans from before craft 2.8.")
    assert "when their spec passed review, as step 1 of `craft:build` says" in old


def test_rules_chat_rule_names_the_needs_human_notice() -> None:
    """The Chat rule names the one-shot build lane and its Needs human exception."""
    chat = rules_bullet("Chat")
    assert "one-shot build lane" in chat
    assert "Needs human notice" in chat


def test_rules_and_readme_describe_parallel_lanes() -> None:
    """The overview in rules and the README describe both lanes running in parallel."""
    assert "in parallel" in section(skill("rules"), "One-shot mode")
    readme = readme_section("One-shot mode")
    assert "while" in readme
    assert "plan gate" in readme


def test_next_sends_the_needs_human_notice_at_once() -> None:
    """Each move of a one-shot ticket to Needs human tells the owner at once.

    Step 4 of `craft:next` holds the notice; rules item 5 points to it.
    """
    notice = item(one_shot(), "Needs human notice.")
    for phrase in ("at once", "push notification", "what blocks it", "wait behind it"):
        assert phrase in notice
    assert (
        "sends the Needs human notice at once, as **Needs human notice** in "
        "`craft:next` says."
    ) in item(rules_one_shot(), "Needs human notice.")


def test_next_defines_stuck_and_left_to_spec() -> None:
    """`craft:next` defines the two ticket sets that the one-shot rules use."""
    text = one_shot()
    assert "**stuck**" in text
    assert "**left to spec**" in text


def test_next_starts_one_spec_session() -> None:
    """The spec lane is one session, started only by the named callers."""
    step = numbered_step(one_shot(), "Spec lane.")
    assert "`Run craft:spec on the one-shot plan <plan key>.`" in step
    assert "left to spec and none is in **Specifying**" in step
    assert "never" in step
    assert "`craft:merge`" in step


def test_next_runs_the_build_lane_in_parallel() -> None:
    """The build lane starts a ready ticket whose blockers are Done, one at a time."""
    step = numbered_step(one_shot(), "Build lane.")
    assert "at the same time" in step
    assert "**Done**" in step
    assert "one ticket of the plan in **Building**" in step
    assert "Do not stop at the merge gate." in step
    assert "both directions" in step


def claim() -> str:
    """Return the **Claim.** line of step 1 of `craft:build`."""
    step = numbered_step(skill("build"), "Check that the ticket is ready.")
    return after(step, "**Claim.**", "\n")


def test_build_claims_a_one_shot_ticket() -> None:
    """A new one-shot build claims its ticket; a retry with a PR skips the claim."""
    claim_line = claim()
    assert "build-lane prompt" in claim_line
    assert "another ticket of the plan is in **Building**" in claim_line
    assert "skips the claim" in claim_line


def test_next_done_report_is_never_repeated() -> None:
    """The done report waits for the plan-scope review and is never posted twice."""
    step = numbered_step(one_shot(), "Done report.")
    assert "no `🤖 one-shot:` comment is newer" in step
    assert "`(default)` decision" in step
    assert "`🤖 one-shot: partial`" in step
    assert "stays open" in step


def test_replan_names_the_one_shot_rule() -> None:
    """The replan check sends a wrong ready spec back while grills still run."""
    replan = section(skill("next"), "Replan check")
    assert "while a one-shot ticket is left to spec" in replan
    assert "from a spec or a merge" in replan


def test_next_resumes_a_stuck_ticket() -> None:
    """The owner's "fixed" resumes a stuck ticket with no gates."""
    step = numbered_step(one_shot(), "Resume.")
    for phrase in (
        '"fixed"',
        '"resume"',
        "moved out of **Needs human**",
        "`🤖 resume: <cause> → <state>`",
        "**Ready to build**",
        "**Todo**",
        "start after the latest `🤖 resume:` comment",
    ):
        assert phrase in step


def test_notice_tells_how_to_resume() -> None:
    """The Needs human notice tells the owner how to resume."""
    step = numbered_step(one_shot(), "Needs human notice.")
    assert 'reply "fixed"' in step
    assert "waits for the next `craft:next`" in step


def test_readiness_reads_the_latest_ticket_review() -> None:
    """Readiness reads the latest ticket-scope review, in any order to the spec.

    Step 1 of `craft:build` holds it; `craft:merge` points to it.
    """
    text = skill("build")
    assert "the latest ticket-scope `🤖 spec review:` on the ticket is PASS" in text
    assert "PASS` after it" not in text


def test_failed_check_after_the_claim_releases_the_ticket() -> None:
    """A check that fails after the claim moves the ticket out of Building."""
    assert "back to **Ready to build**" in claim()


def test_plan_scope_problems_stay_off_built_tickets() -> None:
    """A plan-scope problem goes only on tickets that go back to Todo."""
    step = numbered_step(one_shot(), "Plan-scope review.")
    assert "post each problem on each ticket it concerns" not in step
    assert "only on the tickets that go back to **Todo**" in step
