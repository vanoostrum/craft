# Copyright (C) 2026 Theo van Oostrum
"""Spec and plan reviews converge: tags, one round for `fix`, and a stop rule."""

from collections.abc import Callable

import pytest

from tests.skill_text import (
    ROOT,
    RULES,
    build_review,
    findings,
    reviewer_task,
    section,
    skill,
    step,
)


def spec_review() -> str:
    """Return the text of `rules/spec-review.md`."""
    return (RULES / "spec-review.md").read_text(encoding="utf-8")


def one_shot_step(name: str) -> str:
    """Return the numbered item `name` of the One-shot loop of `craft:spec`."""
    return step(section(skill("spec"), "One-shot"), name)


def plan_review_step() -> str:
    """Return step 9 of `craft:plan`: the task and what follows it."""
    return step(skill("plan"), "Review in a fresh agent.")


def ripple_check() -> str:
    """Return the **Ripple check** section of `findings.md`."""
    return section(findings(), "Ripple check")


def follow_up_review() -> str:
    """Return the **Follow-up review** section of `findings.md`."""
    return section(findings(), "Follow-up review")


def glossary_row(term: str) -> str:
    """Return the meaning of `term` in `GLOSSARY.md`."""
    glossary = (ROOT / "GLOSSARY.md").read_text(encoding="utf-8")
    return next(
        line for line in glossary.splitlines() if line.startswith(f"| {term} |")
    )


# Criterion 1: the repo search and the sibling check in Full review.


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


# Criterion 2: the bar for non-blocking findings.


def test_non_blocking_list_has_the_bar() -> None:
    """Report one only when someone would plausibly get it wrong."""
    text = section(findings(), "Blocking and non-blocking findings")
    non_blocking = text.split("**Non-blocking**", 1)[1]
    assert (
        "Report a non-blocking finding only when a builder, a user, or a later "
        "step would plausibly get it wrong" in non_blocking
    )
    assert "could plausibly hit" in non_blocking
    assert "could plausibly read in two ways" in non_blocking
    assert "a test that would let a plausible bug pass" in non_blocking
    assert "clearer structure" not in non_blocking
    assert "\n- wording;" not in non_blocking


def test_lens_and_lesson_rules_keep_their_own_rules() -> None:
    """The bar does not touch the `lens` and `lesson` labels."""
    text = build_review()
    assert "| `lens` | A judgement call on the structure and fit of the change." in text
    assert "Always non-blocking. |" in text
    assert "A `lesson` has three sources" in text


# Criterion 3: the tags.


def test_findings_defines_the_three_tags() -> None:
    """`fix`, `ask`, and `decide`, for the ticket-scope spec review and the plan."""
    text = section(findings(), "Non-blocking tags")
    assert "In the spec review in ticket scope and in the plan review" in text
    assert "each non-blocking finding gets one tag" in text
    assert "`fix`: the fix adds no decision" in text
    assert "a place that the **Places** table misses" in text
    assert "`ask`: a question for the owner" in text
    assert "`decide`: the fix would add a decision" in text
    assert "the finding gives a recommended answer" in text
    assert "The build review and the plan-scope review use no tags" in text


def test_tags_section_sits_after_the_severities() -> None:
    """The tags follow the blocking and non-blocking lists, before the verdict."""
    text = findings()
    severities = text.index("## Blocking and non-blocking findings")
    tags = text.index("## Non-blocking tags")
    verdict = text.index("## Verdict")
    assert severities < tags < verdict


def test_verdict_gives_the_tag_line_format() -> None:
    """A tagged finding names its tag after its number, with a recommended answer."""
    text = section(findings(), "Verdict")
    assert "names its tag in backticks after its number" in text
    assert "`decide` — <what and where> — <why> — recommended: <answer>" in text


@pytest.mark.parametrize(
    ("name", "text"),
    [("spec-review.md", spec_review), ("plan", plan_review_step)],
)
def test_review_tasks_ask_for_the_tags(name: str, text: Callable[[], str]) -> None:
    """The spec reviewer and the plan reviewer tag their non-blocking findings."""
    assert "**Non-blocking tags** in `findings.md`" in text(), name


def test_spec_review_ties_the_owner_question_to_ask() -> None:
    """The owner clause stays for blocking findings; `ask` says it for the rest."""
    text = spec_review()
    assert "say whether the fix needs the owner" in text
    assert "For a non-blocking finding in ticket scope, the tag `ask` says this" in text


def test_build_review_task_asks_for_no_tags() -> None:
    """The build reviewer gives labels, not tags."""
    assert "Non-blocking tags" not in reviewer_task()


# Criterion 4: spec and plan fixes fix `fix` findings, one round per gate cycle.


def test_ripple_check_fixes_fix_findings_in_spec_and_plan_fixes() -> None:
    """A spec or plan fix fixes `fix` findings; a build fix still does not."""
    text = ripple_check()
    assert "A spec fix and a plan fix also fix each `fix` finding" in text
    assert "A build fix never fixes a non-blocking finding on its own" in text
    assert "only when the owner turns it into feedback" in text
    assert "Never fix a non-blocking finding on your own" not in text


def test_ripple_check_defines_the_gate_cycle_and_its_round() -> None:
    """Review focus 1: one fix and one follow-up review per gate cycle."""
    text = ripple_check()
    assert (
        "A gate cycle runs from the first spec or plan text, or from owner "
        "feedback at a gate, to the next gate, or to **Ready to build** in "
        "one-shot mode" in text
    )
    assert (
        "gets one fix, which covers the `fix` findings and the owner's answers" in text
    )
    assert "and one follow-up review" in text
    assert "are the round for `fix` findings" in text
    assert "After the round, a passing review's `fix` findings go to the gate" in text
    assert 'with the recommended answer "fix"' in text
    assert "a fix of `ask` answers covers the answers only" in text
    assert "A fix after a FAIL still fixes the `fix` findings" in text


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("spec step 6", lambda: step(skill("spec"), "Spec review.")),
        ("one-shot step 3", lambda: one_shot_step("Write.")),
        ("plan step 9", plan_review_step),
    ],
)
def test_steps_run_one_round_per_gate_cycle(name: str, text: Callable[[], str]) -> None:
    """Each fixing step names the round and its limit of one per gate cycle."""
    body = text()
    assert "`fix` finding" in body, name
    assert "the first PASS with `fix` or `ask` findings in a gate cycle" in body, name


def test_spec_step_fixes_fix_findings_with_blocking_findings() -> None:
    """Step 6 fixes `fix` findings together with the blocking findings."""
    text = step(skill("spec"), "Spec review.")
    assert "Fix each `fix` finding with the blocking findings" in text
    assert "run one follow-up review, as **Ripple check** in `findings.md` says" in text


def test_the_round_is_not_a_failed_attempt() -> None:
    """Decision 2: the round's follow-up review is a round, not a failed attempt."""
    for name, text in (
        ("spec", step(skill("spec"), "Spec review.")),
        ("plan", plan_review_step()),
    ):
        assert "The round's follow-up review is not a failed attempt" in text, name


def test_one_shot_writer_fixes_fix_findings() -> None:
    """One-shot step 4 lets the spec writer fix each `fix` finding."""
    text = one_shot_step("Review.")
    assert "Let the spec writer fix each `fix` finding as step 6 says" in text


# Criterion 5: `ask` findings go to the owner before the gate.


def test_spec_step_asks_ask_findings_before_the_gate() -> None:
    """Step 6 asks each `ask` finding in a grill round before the gate."""
    text = step(skill("spec"), "Spec review.")
    assert (
        "Ask each `ask` finding, and each blocking finding that needs the owner, "
        "in chat as a grill round before the gate" in text
    )


def test_one_shot_asks_before_ready_to_build() -> None:
    """Review focus 2: the one-shot grill asks before **Ready to build**."""
    text = one_shot_step("Review.")
    assert (
        "ask each `ask` finding as a grill round before the ticket moves to "
        "**Ready to build**" in text
    )


def test_plan_step_asks_ask_findings_in_chat() -> None:
    """The plan step has no grill, so it asks in chat before the gate."""
    assert "Ask each `ask` finding in chat before the gate" in plan_review_step()


def test_ripple_check_counts_answers_as_owner_feedback() -> None:
    """The owner's answer to an `ask` finding is owner feedback."""
    text = ripple_check()
    assert "An `ask` finding goes to the owner before the gate" in text
    assert "the answer counts as owner feedback" in text


# Criterion 6: the gates list only `decide` and leftover `fix` findings.


def test_at_the_gate_lists_decide_and_fix_findings() -> None:
    """The plan and spec gates list `decide` and `fix` findings with answers."""
    text = section(findings(), "At the gate").split("At the merge gate", 1)[0]
    assert "each `decide` finding and each `fix` finding of the latest review" in text
    assert "each with its recommended answer" in text
    assert '"approve" keeps the spec or plan as it is' in text
    assert "a reply with numbers takes those answers as feedback" in text
    assert "turn any of them into feedback" not in text


def test_merge_gate_keeps_its_three_lists() -> None:
    """The merge gate is unchanged."""
    text = section(findings(), "At the gate")
    assert (
        "**Lens findings**, then **Non-blocking findings** for the `spec` "
        "findings, then **Proposed rules**" in text
    )
    assert "The owner can turn any lens or non-blocking finding into feedback" in text


@pytest.mark.parametrize(
    ("name", "what"),
    [("spec", "spec"), ("plan", "plan")],
)
def test_gate_steps_list_the_answers(name: str, what: str) -> None:
    """Step 8 of `craft:spec` and step 10 of `craft:plan` take the answers."""
    gate = step(skill(name), "Gate.")
    assert (
        "the **Non-blocking findings** that **At the gate** in `findings.md` "
        "lists, each with its recommended answer" in gate
    )
    assert f'"approve" keeps the {what} as it is' in gate
    assert "a reply with numbers takes those answers as feedback" in gate
    assert "turn any of them into feedback" not in gate


def test_follow_up_review_carries_open_items_forward() -> None:
    """The latest review holds every open item of the gate cycle."""
    text = follow_up_review()
    assert (
        "A spec or plan follow-up review copies forward each open item of the "
        "earlier reviews in the same gate cycle" in text
    )
    assert "each `decide` finding with its recommended answer" in text
    assert "each `fix` finding left after the round for `fix` findings" in text
    assert "each item under **For the replan check**" in text
    assert "drops one only when a fix fixed it or removed the text" in text
    assert "for the gate and for the replan check" in text


# Criterion 7: the consequence check.


def test_ripple_check_holds_the_consequence_check() -> None:
    """Each new decision of a spec or plan fix gets its states and edge cases."""
    text = ripple_check()
    assert "for each new decision that the fix adds" in text
    assert "list the new states and edge cases that it creates" in text
    assert (
        "add a **Paths** row or an acceptance criterion for each one, or name "
        "it under **Out of scope**" in text
    )
    assert (
        "name each one in the plan document, under **Decisions** or **Out of "
        "scope**, or leave it to the grill of the ticket it concerns" in text
    )
    assert "A spec or plan fix summary also has a **New decisions** list" in text


def test_consequence_check_comes_after_the_search() -> None:
    """The consequence check is step 3; the fix summary is step 4."""
    text = ripple_check()
    assert "\n3. In a spec fix or a plan fix, for each new decision" in text
    assert "\n4. Post a fix summary" in text
    assert "which steps 1 and 4 note" in text


def test_follow_up_review_reviews_each_new_decision() -> None:
    """The follow-up review checks each new decision as a full review would."""
    text = follow_up_review()
    assert "each item under **New decisions** in the fix summaries" in text
    assert "as a full review would check it" in text


# Criterion 8: the stop rule after the gate.


def test_follow_up_review_holds_the_stop_rule() -> None:
    """Review focus 3: after gate feedback, only the fix's own text."""
    text = follow_up_review()
    assert (
        "After owner feedback at a gate, report a new non-blocking finding only "
        "when it is about the text or the code that the fix changed" in text
    )
    assert "Report nothing else that is non-blocking" in text
    assert "A blocking problem still counts anywhere" in text


def test_stop_rule_does_not_touch_lessons_or_copied_items() -> None:
    """Review focus 4: lessons from feedback and copied items are exempt."""
    text = follow_up_review()
    assert (
        "This rule does not touch a `lesson` that you write from owner feedback, "
        "or a finding or **For the replan check** item that you copy forward" in text
    )
    assert "also copies each earlier `lens` and `lesson` finding forward" in text
    assert "writes the new lessons of the owner feedback" in text


# Criterion 9: the Places table.


def test_spec_writes_a_places_table_only_for_rule_text() -> None:
    """Review focus 5: only a spec that changes rule text has **Places**."""
    write = step(skill("spec"), "Write the spec")
    assert "**Places:** only if the spec adds or changes a rule, term, format" in write
    assert "Rule, File, and Sentence" in write
    assert "one row for each file that states it" in write
    assert "`remove` for a sentence that goes" in write
    assert write.index("**Paths:**") < write.index("**Places:**")


def test_spec_review_checks_the_places_table() -> None:
    """A missing place is a `fix` finding; no rule text needs no table."""
    text = spec_review()
    assert "check your repo search against the **Places** table" in text
    assert (
        "a place that states a changed rule and has no row is a `fix` finding" in text
    )
    assert "A spec that changes no rule text needs no **Places** table" in text


def test_build_review_checks_each_places_row() -> None:
    """A row whose meaning the PR does not carry is a blocking `spec` finding."""
    functional = build_review().split("- The **Technical part**", 1)[0]
    assert "the **Places** rows" in functional
    assert (
        "A **Places** row whose meaning the PR does not carry is a blocking "
        "`spec` finding" in functional
    )
    assert "Other wording with the same meaning is no finding" in functional
    task = reviewer_task()
    assert "If the spec has a **Places** table, check each row" in task


# Criterion 10: cross-ticket items go to the replan check.


def test_verdict_puts_cross_ticket_items_apart() -> None:
    """In ticket scope, a finding on another ticket is not counted."""
    text = section(findings(), "Verdict")
    assert (
        "a non-blocking finding about another ticket's spec or goal goes under "
        "**For the replan check**" in text
    )
    assert "with no number" in text
    assert "It does not count in the verdict line" in text


def test_spec_review_and_replan_step_take_cross_ticket_items() -> None:
    """The spec reviewer lists them; step 7 makes them replan proposals."""
    assert (
        "put a non-blocking finding about another ticket's spec or goal under "
        "**For the replan check**" in spec_review()
    )
    assert (
        "Add each item under **For the replan check** of the latest spec review "
        "to the proposals" in step(skill("spec"), "Replan check.")
    )


# Domain docs.


def test_glossary_has_the_changed_and_new_terms() -> None:
    """The review terms carry the tags, the round, and the new checks."""
    non_blocking = glossary_row("Non-blocking finding")
    assert "would plausibly get it wrong" in non_blocking
    for tag in ("`fix`", "`ask`", "`decide`"):
        assert tag in non_blocking, tag
    assert "The plan-scope spec review uses no tags" in non_blocking
    assert "the new decisions of the fix" in glossary_row("Follow-up review")
    assert "the consequence check" in glossary_row("Ripple check")
    assert "new states and edge cases" in glossary_row("Consequence check")
    assert "one round for `fix` findings" in glossary_row("Gate cycle")
    assert "with the exact new sentence" in glossary_row("Places table")
    assert "the **Paths** rows, the **Places** rows" in glossary_row("Functional part")


def test_adr_records_the_fix_rule() -> None:
    """ADR 0013 records that spec and plan fixes fix `fix` findings."""
    adr = (
        ROOT
        / "docs"
        / "adr"
        / "0013-the-spec-step-fixes-wording-findings-before-the-gate.md"
    ).read_text(encoding="utf-8")
    assert adr.startswith("# The spec step fixes wording findings before the gate\n")
    assert "Build fixes keep that rule" in adr
    assert "We rejected a cap on findings" in adr


# Merge gate feedback 1 and 2: the review lists the Places rows; tags in ticket
# scope only.


def test_review_lists_the_places_rows_it_checked() -> None:
    """Feedback 1: "List what you checked" and **Layout** name the Places rows."""
    full = section(findings(), "Full review")
    listed = full.split("- List what you checked", 1)[1].split("\n", 1)[0]
    assert "each Places row" in listed
    layout = build_review().split("### Layout", 1)[1].split("\n### ", 1)[0]
    functional = layout.split("`### Functional part`", 1)[1].split("\n2. ", 1)[0]
    assert "each **Places** row" in functional


def test_missing_places_row_is_a_fix_finding_in_ticket_scope_only() -> None:
    """Feedback 2: the plan-scope review uses no tags, so no `fix` finding there."""
    assert (
        "In ticket scope, check your repo search against the **Places** table"
        in spec_review()
    )
