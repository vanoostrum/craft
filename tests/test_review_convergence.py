# Copyright (C) 2026 Theo van Oostrum
"""Spec and plan reviews converge: tags, one round for `fix`, and a stop rule."""

from collections.abc import Callable

import pytest

from tests.skill_text import (
    adr,
    after,
    build_review,
    checked_line,
    findings,
    glossary_row,
    layout,
    non_blocking_list,
    numbered_step,
    paragraph,
    plan_review_step,
    reviewer_task,
    section,
    skill,
    spec_one_shot_step,
    spec_review,
)

# The bar for non-blocking findings.


def test_non_blocking_list_has_the_bar() -> None:
    """Report one only when someone would plausibly get it wrong."""
    non_blocking = non_blocking_list()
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


# The tags of non-blocking findings.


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


# The steps fix `fix` findings, one round per gate cycle.


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("spec step 6", lambda: numbered_step(skill("spec"), "Spec review.")),
        ("one-shot step 3", lambda: spec_one_shot_step("Write.")),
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
    text = numbered_step(skill("spec"), "Spec review.")
    assert "Fix each `fix` finding with the blocking findings" in text
    assert "run one follow-up review, as **Ripple check** in `findings.md` says" in text


def test_the_round_is_not_a_failed_attempt() -> None:
    """The round's follow-up review is a round, not a failed attempt."""
    for name, text in (
        ("spec", numbered_step(skill("spec"), "Spec review.")),
        ("plan", plan_review_step()),
    ):
        assert "The round's follow-up review is not a failed attempt" in text, name


def test_one_shot_writer_fixes_fix_findings() -> None:
    """One-shot step 4 lets the spec writer fix each `fix` finding."""
    text = spec_one_shot_step("Review.")
    assert "Let the spec writer fix each `fix` finding as step 6 says" in text


# The steps ask `ask` findings before the gate.


def test_spec_step_asks_ask_findings_before_the_gate() -> None:
    """Step 6 asks each `ask` finding in a grill round before the gate."""
    text = numbered_step(skill("spec"), "Spec review.")
    assert (
        "Ask each `ask` finding, and each blocking finding that needs the owner, "
        "in chat as a grill round before the gate" in text
    )


def test_one_shot_asks_before_ready_to_build() -> None:
    """The one-shot grill asks before **Ready to build**."""
    text = spec_one_shot_step("Review.")
    assert (
        "ask each `ask` finding as a grill round before the ticket moves to "
        "**Ready to build**" in text
    )


def test_plan_step_asks_ask_findings_in_chat() -> None:
    """The plan step has no grill, so it asks in chat before the gate."""
    assert "Ask each `ask` finding in chat before the gate" in plan_review_step()


# The gates list only `decide` and leftover `fix` findings.


def test_at_the_gate_lists_decide_and_fix_findings() -> None:
    """The plan and spec gates list `decide` and `fix` findings with answers."""
    text = paragraph(section(findings(), "At the gate"), "A plan gate or a spec gate")
    assert "each `decide` finding and each `fix` finding of the latest review" in text
    assert "each with its recommended answer" in text
    assert '"approve" keeps the spec or plan as it is' in text
    assert "a reply with numbers takes those answers as feedback" in text
    assert "turn any of them into feedback" not in text


@pytest.mark.parametrize(
    ("name", "what"),
    [("spec", "spec"), ("plan", "plan")],
)
def test_gate_steps_list_the_answers(name: str, what: str) -> None:
    """Step 8 of `craft:spec` and step 10 of `craft:plan` take the answers."""
    gate = numbered_step(skill(name), "Gate.")
    assert (
        "the **Non-blocking findings** that **At the gate** in `findings.md` "
        "lists, each with its recommended answer" in gate
    )
    assert f'"approve" keeps the {what} as it is' in gate
    assert "a reply with numbers takes those answers as feedback" in gate
    assert "turn any of them into feedback" not in gate


# The Places table.


def test_spec_writes_a_places_table_only_for_rule_text() -> None:
    """Only a spec that changes rule text has **Places**."""
    write = numbered_step(skill("spec"), "Write the spec")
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
    functional = after(build_review(), "- The **Functional part**", "\n")
    assert "the **Places** rows" in functional
    assert "the gallery, scope, project rule changes, and bugs." in functional
    assert (
        "A **Places** row whose meaning the PR does not carry is a blocking "
        "`spec` finding" in functional
    )
    assert "Other wording with the same meaning is no finding" in functional
    task = reviewer_task()
    assert "If the spec has a **Places** table, check each row" in task


# Cross-ticket items go to the replan check.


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
        "to the proposals" in numbered_step(skill("spec"), "Replan check.")
    )


# The glossary and ADR 0013.


GLOSSARY_PHRASES = [
    ("Non-blocking finding", "would plausibly get it wrong"),
    ("Non-blocking finding", "`fix`"),
    ("Non-blocking finding", "`ask`"),
    ("Non-blocking finding", "`decide`"),
    ("Non-blocking finding", "The plan-scope spec review uses no tags"),
    ("Ripple check", "the consequence check"),
    ("Consequence check", "new states and edge cases"),
    ("Gate cycle", "one round for `fix` findings"),
    ("Places table", "with the exact new sentence"),
    ("Functional part", "the **Paths** rows, the **Places** rows"),
    ("Functional part", "scope, project rule changes, and bugs."),
]


@pytest.mark.parametrize(("term", "phrase"), GLOSSARY_PHRASES)
def test_glossary_has_the_changed_and_new_terms(term: str, phrase: str) -> None:
    """The review terms carry the tags, the round, and the new checks."""
    assert phrase in glossary_row(term)


def test_adr_records_the_fix_rule() -> None:
    """ADR 0013 records that spec and plan fixes fix `fix` findings."""
    text = adr("0013")
    assert text.startswith("# The spec step fixes wording findings before the gate\n")
    assert "Build fixes keep that rule" in text
    assert "We rejected a cap on findings" in text


# The review lists the Places rows it checked, and tags apply in ticket scope only.


def test_review_lists_the_places_rows_it_checked() -> None:
    """The "List what you checked" line and **Layout** name the Places rows."""
    listed = checked_line()
    assert "each Places row" in listed
    assert "each **Places** row" in layout()
    assert "the scope, project rule changes, and bugs." in layout()


def test_missing_places_row_is_a_fix_finding_in_ticket_scope_only() -> None:
    """The plan-scope review uses no tags, so no `fix` finding there."""
    assert (
        "In ticket scope, check your repo search against the **Places** table"
        in spec_review()
    )
