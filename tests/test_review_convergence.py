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
    plan_review_step,
    reviewer_task,
    section,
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


# The tags of non-blocking findings.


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
    [("plan", plan_review_step)],
)
def test_review_tasks_ask_for_the_tags(name: str, text: Callable[[], str]) -> None:
    """The spec reviewer and the plan reviewer tag their non-blocking findings."""
    assert "**Non-blocking tags** in `findings.md`" in text(), name


def test_build_review_task_asks_for_no_tags() -> None:
    """The build reviewer gives labels, not tags."""
    assert "Non-blocking tags" not in reviewer_task()


# The steps fix `fix` findings, one round per gate cycle.


# The steps ask `ask` findings before the gate.


# The gates list only `decide` and leftover `fix` findings.


# The Places table.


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
