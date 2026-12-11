# Copyright (C) 2026 Theo van Oostrum
"""`craft:audit` **Patterns** and **Proposals**, and their parts of the report.

These tests check the text of the audit step, and the proposal terms of
`GLOSSARY.md`. The scripts have their own tests.
"""

from tests.skill_text import (
    AUDIT,
    GLOSSARY,
    REVIEWER_CASE_NOTE,
    after,
    audit_step,
    frontmatter,
    in_order,
    section,
    skill,
    unjudged,
)

# **Patterns** and **Proposals**.


def test_patterns_come_from_the_script() -> None:
    """Criteria 2 to 4: the model does not find patterns by hand."""
    text = audit_step("Patterns")
    assert "`python3 <audit>/scripts/patterns.py find scores.md previous.md`" in text
    assert "or without `previous.md` when there is no previous report" in text
    assert (
        "`<kind> | <rubric> | <rubric version> | <craft version> | <item> | <value> "
        "| <why>`"
    ) in text
    assert "in the kind order `process logic`, `check`, `trend`" in text


def test_the_pattern_rule() -> None:
    """Q1 to Q3: audit-wide rows, partials count, Process logic by itself."""
    text = audit_step("Patterns")
    assert "at least 3 tickets with fail or partial" in text
    assert "a minor problem counts only as part of a pattern" in text
    assert "is a pattern by itself" in text
    assert "each need Judged of at least 3" in text
    for name in unjudged():
        assert (
            "The Phase score and Check rows give no trend, and neither does the "
            f"`{name}` row, which counts bugs from before the PR and does not "
            "judge the craft process."
        ) in text
    assert "with one that has no audit-wide rows, there is no trend pattern" in text


def test_an_old_process_logic_row_before_a_release_is_no_pattern() -> None:
    """Criterion 6, CRAFT-99 criterion 10: the pattern's craft version, by number."""
    text = audit_step("Patterns")
    assert (
        "Leave out the pattern when its craft version is before the Released in of a "
        "**Done** proposal for the same rubric and item"
    ) in text
    assert (
        "Compare the two by number, as `version_order` in `scores.py` does, after one "
        "leading `v` is dropped from Released in, so `v2.10.0` is after 2.9.2."
    ) in text


def test_a_process_logic_item_is_one_pattern() -> None:
    """CRAFT-99 criterion 10: one pattern per rubric and item."""
    text = audit_step("Patterns")
    assert "It gives one pattern per rubric and item" in text
    assert "the line names the newest of those craft versions and its result" in text


def test_at_most_one_proposal_per_rubric_and_item() -> None:
    """CRAFT-99 criterion 10: the Cap rule, and Moved since the release."""
    text = audit_step("Proposals")
    assert "one per pattern, and at most one per rubric and item" in text
    assert (
        "For a released Process logic proposal, Moved uses only Process logic "
        "results at or after its Released in"
    ) in text
    assert "`no data (no result since release)`" in text
    assert "`released` may have a leading `v`." in text


def test_four_kinds_of_proposal_block_a_pattern() -> None:
    """Criterion 6, Review focus 2 and 6: open, unreleased, tracked, canceled."""
    text = audit_step("Proposals")
    assert (
        "A pattern gets no new ticket while a proposal for the same rubric and item, "
        "at any rubric version, blocks it."
    ) in text
    for case in (
        "open: any state but **Done** and **Canceled**",
        "**Done** and not released yet",
        "**Done**, released, and still tracked",
        ("**Canceled**, and the rubric has the same rubric version as at the proposal"),
    ):
        assert case in text, case
    assert '"Already proposed:"' in text
    assert "with the proposal that blocks it" in text


def test_a_pattern_after_untracked_done_proposals_gets_a_new_one() -> None:
    """Criterion 6: the change did not fix it, so a new proposal links the old."""
    text = audit_step("Proposals")
    assert (
        "When the only earlier proposals for the item are **Done** and no longer "
        "tracked, the pattern gets a new proposal, which links the earlier one"
    ) in text


def test_at_most_10_new_proposals_in_find_order() -> None:
    """Criterion 6 and Review focus 5: 12 patterns give 10 tickets and 2 over."""
    text = audit_step("Proposals")
    assert "At most 10 new proposals per audit, one per pattern" in text
    assert "in the order that `find` prints them" in text
    assert "after the patterns that a blocking proposal covers are left out" in text
    assert '"Over the cap of 10:"' in text


def test_the_proposal_ticket() -> None:
    """Criterion 7: team, project, Backlog, label, title, and sections in order."""
    text = after(audit_step("Proposals"), "**Proposal ticket.**")
    assert (
        "in the `CRAFT` team and the Craft Linear project, in **Backlog**, with the "
        "label `audit`"
    ) in text.replace("Create it in", "in")
    assert "Create the label in the team when it does not exist" in text
    assert "Its title names only the craft change" in text
    parts = [
        "`Proposed by [Audit: <today>](<report link>).`",
        "`## Goal`",
        "`## Measure`",
        "`## Evidence`",
        "`## Steering`",
    ]
    assert in_order(text, parts)
    assert "`Measure: <rubric> | <rubric version> | <item>`" in text
    assert "`Value at proposal: <value> (<Judged> judged)`" in text
    assert (
        "`## Steering`: the same lines as the `## Steering` of a **Reviewer case "
        "ticket** in **Escapes**, with the same note from `docs/adr/0009`."
    ) in text
    assert REVIEWER_CASE_NOTE not in text


def test_proposals_stay_in_linear_and_change_only_craft() -> None:
    """Criterion 7 and the constraints."""
    text = audit_step("Proposals")
    assert "It changes only craft, never a project's code (`docs/adr/0010`)" in text
    assert (
        "The audit writes proposals only to Linear: never to a repository, a PR, or a "
        "file."
    ) in text
    assert "no new subagent" in text


def test_the_skill_names_proposals_outside_the_flow_and_when_done() -> None:
    """Criterion 7: the description, Outside the ticket flow, and Done when."""
    assert (
        "proposal tickets in Backlog" in frontmatter(AUDIT / "SKILL.md")["description"]
    )
    assert "the proposal tickets, the reviewer case tickets, and the labels" in section(
        skill("audit"), "Outside the ticket flow"
    )
    done = section(skill("audit"), "Done when")
    assert (
        "the new proposals of step 14 exist in **Backlog** with the label `audit`"
        in done
    )


def test_the_earlier_proposals_that_are_listed() -> None:
    """Criterion 8: which ones, Released in, tracking, and `moved`."""
    text = audit_step("Proposals")
    assert (
        "lists the earlier proposals that are open, **Done** and not released, or "
        "released and still tracked. It lists no **Canceled** proposal"
    ) in text
    assert "`git tag --contains <merge_commit_sha>`" in text
    assert "the first release tag `v<version>` of `vanoostrum/craft`" in text
    assert "until the 4th audit report dated after the day of its release time" in text
    assert "patterns.py moved --ran" in text
    assert "`No rubric` always counts as run" in text


def test_the_report_has_a_proposals_section() -> None:
    """Criterion 9: after `## Escapes`, before `## Tickets`, with its parts."""
    text = audit_step("Report")
    assert text.index("`## Escapes`") < text.index("`## Proposals`")
    assert text.index("`## Proposals`") < text.index("`## Tickets`")
    proposals = after(text, "`## Proposals`", "`## Tickets`")
    assert in_order(
        proposals,
        (
            "`### New`",
            '"Already proposed:"',
            '"Over the cap of 10:"',
            "`### Earlier proposals`",
        ),
    )
    assert "the count of patterns and of new proposals" in text


def test_the_message_lists_the_new_proposals_and_what_moved() -> None:
    """Criterion 9."""
    text = audit_step("Message")
    assert "the new proposals, each with its title and link" in text
    assert "how many earlier proposals moved better and how many worse" in text


def test_a_rubric_argument_limits_the_patterns() -> None:
    """Criterion 9: the rubric that ran and the `No rubric` rows."""
    assert (
        "patterns come only from the rubric that ran and from the `No rubric` escape "
        "rows"
    ) in audit_step("Patterns")
    assert "`no data (rubric not run)`" in audit_step("Proposals")


PROPOSAL_GLOSSARY_ROWS = (
    (
        "| Pattern | A problem that an audit finds across tickets or audits: a check "
        "that fails or is partial on at least 3 audited tickets in one audit; a "
        "measure or escape rate whose audit-wide row is worse than at the last audit, "
        "two audits in a row, except the "
        f"{unjudged()[0].removeprefix('Finding labels: ')} count, which does not "
        "judge the craft process; or a Process logic check that fails or is "
        "partial at "
        "one or more craft versions, which is one pattern per rubric and item. A "
        "minor problem counts only as part of a pattern. Only a pattern leads to a "
        "proposal. |"
    ),
    (
        "| Proposal | A change to a craft skill or step that an audit proposes from a "
        "pattern, with the measure it should move and that measure's value at the "
        "proposal. It is a ticket in **Backlog** with the label `audit`. It links the "
        "audit report, and its ticket and spec may describe the evidence behind it, "
        "with short examples. Its title names only the craft change. Its PR, branch, "
        "and repo files quote only craft's own skill text and summary numbers, and a "
        "`note=` on the ticket tells every step so (`docs/adr/0009`). Later audits "
        "report how its measure moved after its release. |"
    ),
    (
        "| Audit-wide row | A row of `## Scores` with the craft version `all`: the "
        "Phase score, a per-ticket check, a measure value, or an escape row, over all "
        "tickets of one audit that its rows per craft version count. The Pattern rule "
        "compares these rows between audits. |"
    ),
)


def test_the_glossary_has_the_proposal_terms() -> None:
    """Criterion 10: Pattern, Proposal, and Audit-wide row after Phase score."""
    lines = GLOSSARY.read_text(encoding="utf-8").splitlines()
    for line in PROPOSAL_GLOSSARY_ROWS:
        assert line in lines, line
    phase = next(
        i for i, line in enumerate(lines) if line.startswith("| Phase score |")
    )
    assert lines[phase + 1] == PROPOSAL_GLOSSARY_ROWS[2]
