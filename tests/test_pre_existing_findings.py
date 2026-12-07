# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-127: a build review files a pre-existing bug as a cleanup ticket.

The label `pre-existing` in `findings.md`, the filing step in `craft:review`,
the copy forward, the merge gate, the fix, the merge, the done report, the
audit, the glossary, ADR 0012, and the reviewer case format.
"""

import re

from tests.skill_text import (
    ROOT,
    SKILLS,
    VERIFY_SKILL,
    after,
    build_fix,
    build_review,
    findings,
    follow_up_review,
    glossary_row,
    layout,
    numbered_step,
    reviewer_task,
    section,
    skill,
    step,
    subsection,
    table_row,
)

ADR = ROOT / "docs" / "adr" / "0012-technical-findings-block-only-on-written-rules.md"
RUBRIC = SKILLS / "audit" / "rubrics" / "review.md"
# The line endings of a `pre-existing` finding, in `findings.md` and `craft:review`.
ENDINGS = (
    "` — <key>`",
    "` — reused <key>`",
    "` — canceled before: <key>`",
    "` — not filed: <reason>`",
)
# The five lists of the merge gate, in order.
GATE_LISTS = (
    "**Lens findings**",
    "**Non-blocking findings**",
    "**Proposed rules**",
    "**Pre-existing findings**",
    "**Dropped findings**",
)


def pre_existing_bullet() -> str:
    """Return the `pre-existing` bullet of `## Build review` in `findings.md`."""
    return build_review().split("- **`pre-existing`.**", 1)[1].split("\n- **", 1)[0]


def filing_step() -> str:
    """Return the **File pre-existing findings.** step of `craft:review`."""
    return numbered_step(skill("review"), "File pre-existing findings.")


def in_order(text: str, parts: tuple[str, ...]) -> bool:
    """Return whether each part is in `text`, in this order."""
    positions = [text.find(part) for part in parts]
    return -1 not in positions and positions == sorted(positions)


# Criterion 1: the label in `findings.md`.


def test_the_labels_table_has_a_pre_existing_row() -> None:
    """Decision 4: always non-blocking."""
    row = table_row(subsection(build_review(), "Labels"), "`pre-existing`")
    assert (
        "A bug or security issue in code that the PR does not change or reach, and "
        "that is at the merge base too. One finding per bug."
    ) in row
    assert "| Always non-blocking. |" in row


def test_the_functional_part_gives_the_label() -> None:
    """Decision 5: it belongs to the Functional part."""
    assert (
        "Its findings have the label `spec`, or `pre-existing` for a bug in code "
        "that the PR did not introduce."
    ) in build_review()


def test_the_bullet_defines_a_pre_existing_finding() -> None:
    """Decision 2: not changed, not reached, at the merge base too."""
    assert (
        "A bug or a security issue that a user or a later step hits on a normal "
        "path, whose every place is in code that the PR does not change, that the "
        "PR's change does not call or reach, and that is in the code at the merge "
        "base too."
    ) in pre_existing_bullet()


def test_a_bug_that_the_pr_reaches_is_a_spec_finding() -> None:
    """Review focus 3: old code that the new code calls blocks the PR."""
    assert (
        "A bug that the PR makes worse, or that the PR's change calls or reaches, is "
        "a `spec` finding against the PR, blocking as **Blocking** says."
    ) in pre_existing_bullet()


def test_only_bugs_and_security_issues_are_pre_existing() -> None:
    """Decision 3: a rule break or a lens problem in old code gives no finding."""
    assert (
        "Only bugs and security issues: a rule break or a `lens` problem in code "
        "that the PR did not change gives no finding."
    ) in pre_existing_bullet()


def test_a_named_security_issue_in_old_code_is_pre_existing() -> None:
    """Decision 6: the PR did not break the rule."""
    assert (
        "A security issue in such code is a `pre-existing` finding also when a "
        "written rule names it, such as **No secrets in the code**: the PR did not "
        "break the rule."
    ) in pre_existing_bullet()


def test_one_finding_per_bug() -> None:
    """Decision 5: one finding names every place of the bug."""
    assert (
        "It is one finding per bug, and names every place of that bug."
        in pre_existing_bullet()
    )


def test_a_pre_existing_finding_never_changes_the_verdict() -> None:
    """Decision 4: in **Non-blocking**, counted in `<m>`."""
    assert (
        "It is always non-blocking: it is in **Non-blocking** and counts in the "
        "verdict line, so it never changes PASS or FAIL."
    ) in pre_existing_bullet()


def test_an_unasked_fix_is_outside_the_scope() -> None:
    """Decision 18: **Blocking** keeps "a change outside the scope"."""
    assert (
        "A fix of it that the owner did not ask for is a change outside the scope."
        in pre_existing_bullet()
    )
    assert "- a change outside the scope;" in findings()


def test_blocking_bugs_are_in_code_that_the_pr_changes_or_reaches() -> None:
    """The **Blocking** list: a bug the PR did not introduce does not block."""
    text = section(findings(), "Blocking and non-blocking findings")
    for part in (
        (
            "- a bug that a user or a later step hits on a normal path, in code that "
            "the PR adds or changes, or that its change reaches;"
        ),
        (
            "- a security issue in code that the PR adds or changes, or that its "
            "change reaches;"
        ),
    ):
        assert part in text, part


def test_a_finding_that_fits_two_labels_takes_the_first() -> None:
    """The two-label order, and old code is never `rule` or `spec`."""
    text = subsection(build_review(), "Labels")
    assert (
        "A finding that fits two labels takes the first of `rule`, `spec`, `lens`, "
        "`pre-existing`: it is one finding, not two. A bug in code that the PR did "
        "not change or reach is `pre-existing`, never `rule` or `spec`."
    ) in text


def test_the_rule_bullet_sends_old_security_issues_to_pre_existing() -> None:
    """The `rule` bullet on security issues."""
    assert (
        "A security issue in code that the PR adds or changes, or that its change "
        "reaches, is a `rule` finding when a written rule names it, such as **No "
        "secrets in the code**, and a blocking `spec` finding otherwise. In other "
        "code it is a `pre-existing` finding."
    ) in build_review()


# Criterion 2: the reviewer task.


def test_the_reviewer_can_give_the_label() -> None:
    """Step 2 names five labels."""
    assert (
        "give each finding one label: `spec`, `rule`, `lens`, `lesson`, or "
        "`pre-existing`."
    ) in reviewer_task()


def test_the_reviewer_task_defines_pre_existing() -> None:
    """Decision 2, and the reviewer shows the bug at the merge base."""
    assert (
        "A `pre-existing` finding is a bug or a security issue whose every place is "
        "in code that the PR does not change, that the PR's change does not call or "
        "reach, and that is in the code at the merge base too: show it there."
    ) in reviewer_task()


def test_the_reviewer_task_blocks_only_on_bugs_the_pr_adds_or_reaches() -> None:
    """The blocking sentence of the task."""
    assert (
        "bugs and security issues that the PR adds or reaches, missing tests, and "
        "changes outside the scope are blocking; a bug in other code is a "
        "non-blocking `pre-existing` finding."
    ) in reviewer_task()


# Criterion 3: the checker gets new `pre-existing` findings.


def test_the_finding_check_bullet_names_pre_existing() -> None:
    """`findings.md` **Finding check** bullet in **Build review**."""
    assert (
        "The review step runs **Finding check** on each `spec`, `rule`, `lens`, and "
        "`pre-existing` finding of a build review before it posts it"
    ) in build_review()


def test_check_the_findings_gives_the_checker_pre_existing_findings() -> None:
    """Step 3 of `craft:review`: the three sentences."""
    text = step(skill("review"), "Check the findings.")
    for part in (
        "the review's new `spec`, `rule`, `lens`, and `pre-existing` findings",
        (
            "In a full review, every `spec`, `rule`, `lens`, and `pre-existing` "
            "finding is new."
        ),
    ):
        assert part in text, part


# Criteria 4 to 7: the filing step.


def test_the_filing_step_sits_between_check_and_post() -> None:
    """Decision 7: after **Check the findings**, before **Post the review**."""
    text = skill("review")
    assert in_order(
        text,
        (
            "3. **Check the findings.**",
            "4. **File pre-existing findings.**",
            "5. **Post the review**",
            "6. **If FAIL:**",
            "7. **If PASS:**",
        ),
    )


def test_the_filing_step_files_only_findings_that_hold() -> None:
    """Criterion 4: only a new finding that holds, at the places that hold."""
    assert (
        "For each new `pre-existing` finding that holds after **Check the "
        "findings**, with only the places that hold, file a cleanup ticket as "
        "**Tickets.** in **Codebase scope** step 7 says, with the fields below in "
        "place of its own."
    ) in filing_step()


def test_the_filing_step_points_to_the_match_rules() -> None:
    """Criterion 4: no copy of the open, canceled, and done rules."""
    text = filing_step()
    assert (
        "The open, canceled, and done rules of **Tickets.** hold for the match." in text
    )
    assert "A done match does not count" not in text


def test_the_match_takes_any_cleanup_ticket_with_the_same_problem() -> None:
    """Review focus 2, Decision 9: also a ticket from a codebase review."""
    assert (
        "**Match.** Any ticket with the label `cleanup` in the project's Linear "
        "project, from a codebase review or a build review, that shares a place "
        "with the finding and is about the same problem, as you judge it."
    ) in filing_step()


def test_the_ticket_fields() -> None:
    """Decision 9: title, description, and labels."""
    text = filing_step()
    for part in (
        (
            "**Title.** `Clean up <place>: <bug>`, where `<bug>` says the bug in a few "
            "words, such as `Clean up src/cli.py:parse_args: crashes on an empty list`."
        ),
        (
            "**Description.** The finding line, its label, every place with file and "
            "line, the why, the PR head that the review read, and the PR link."
        ),
        "**Labels.** `cleanup` and `pre-existing`.",
        (
            "**Open match.** It gets the comment `🤖 build review: <PR link>`, and no "
            "new ticket."
        ),
    ):
        assert part in text, part


def test_the_line_ends_with_its_ticket() -> None:
    """Decision 10: the ending of each outcome."""
    assert (
        "End the finding's line in the review to post with its ticket: ` — <key>` "
        "for a new ticket, ` — reused <key>` for an open match, or ` — canceled "
        "before: <key>` for a canceled match."
    ) in filing_step()


def test_a_dropped_finding_gets_no_ticket() -> None:
    """Criterion 6, Review focus 4."""
    assert (
        "A `pre-existing` finding that the finding check dropped is in **Dropped**, "
        "and gets no ticket."
    ) in filing_step()


def test_a_failed_call_is_tried_once_more_and_a_refusal_never() -> None:
    """Criterion 7, Review focus 5, Decision 11."""
    text = filing_step()
    for part in (
        "When a Linear call fails, try it once more.",
        "When Linear refuses a call, do not try it again.",
        (
            "After a refusal or a second failure, end the line with ` — not filed: "
            "<reason>`, and go on: the review is posted."
        ),
    ):
        assert part in text, part


def test_a_later_round_files_no_second_ticket() -> None:
    """Review focus 1: a copied finding keeps its first ticket."""
    text = filing_step()
    assert (
        "A full review files each `pre-existing` finding that holds, and a "
        "follow-up review only the ones on its `New findings:` line."
    ) in text
    assert (
        "A `pre-existing` finding copied forward keeps its ticket and is not filed "
        "again, so a later round files no second ticket for the same bug."
    ) in text


def test_the_layout_names_the_line_endings() -> None:
    """Criterion 7: `findings.md` **Layout**."""
    assert (
        "A `pre-existing` finding ends with its ticket: ` — <key>`, ` — reused "
        "<key>`, ` — canceled before: <key>`, or ` — not filed: <reason>`."
    ) in layout()


# Criterion 8: the follow-up review.


def test_the_follow_up_review_copies_pre_existing_findings_forward() -> None:
    """Decision 12: copied with its label and its ticket."""
    text = follow_up_review()
    assert (
        "A build follow-up review also copies each earlier non-blocking `spec`, "
        "`lens`, `pre-existing`, and `lesson` finding forward with its label, and "
        "a `pre-existing` finding with its ticket, as still open"
    ) in text


def test_a_copied_pre_existing_finding_can_be_gone() -> None:
    """Decision 12: `gone` when the fix changed its code."""
    assert (
        "When the fix removed or changed the code that a copied `spec`, `lens`, or "
        "`pre-existing` finding is about"
    ) in follow_up_review()


def test_a_copied_pre_existing_finding_is_not_checked_or_filed_again() -> None:
    """Decision 12."""
    assert (
        "A copied `pre-existing` finding is not checked or filed again."
        in follow_up_review()
    )


# Criterion 9: the merge gate.


def test_at_the_gate_has_five_lists() -> None:
    """`findings.md` **At the gate**."""
    text = after(section(findings(), "At the gate"), "At the merge gate")
    assert "go into five lists" in text
    assert in_order(text, GATE_LISTS)
    assert (
        "**Pre-existing findings** for the `pre-existing` findings, each with its "
        "ticket"
    ) in text
    assert "`**Pre-existing findings:** none`" in text


def test_the_owner_can_turn_a_pre_existing_finding_into_feedback() -> None:
    """Decision 13."""
    assert (
        "The owner can turn any lens, non-blocking, or pre-existing finding into "
        "feedback, which the build fixes."
    ) in section(findings(), "At the gate")


def test_if_pass_posts_five_lists() -> None:
    """`craft:review` **If PASS**."""
    text = step(skill("review"), "If PASS:")
    assert "in five lists" in text
    assert in_order(text, GATE_LISTS)
    assert "**Pre-existing findings** with the ticket of each" in text


# Criterion 10: the fix and the merge.


def test_the_fix_names_the_ticket_and_posts_nothing_on_it() -> None:
    """`craft:build` **Fix**."""
    assert (
        "For an item of owner feedback on a `pre-existing` finding, the fix summary "
        "names its ticket. Post nothing on the ticket: `craft:merge` does after the "
        "merge."
    ) in build_fix()


def close_step() -> str:
    """Return the **Close the fixed cleanup tickets.** step of `craft:merge`."""
    return numbered_step(skill("merge"), "Close the fixed cleanup tickets.")


def test_the_close_step_runs_right_after_file_the_lessons() -> None:
    """So **After an escalation**, which goes on from there, runs it too."""
    assert in_order(
        skill("merge"),
        (
            "5. **File the lessons.**",
            "6. **Close the fixed cleanup tickets.**",
            "7. **Check the branch is gone.**",
        ),
    )
    assert "Run this step only after **Merge** merged the PR." in close_step()


def test_a_full_fix_moves_the_ticket_to_done() -> None:
    """Decision 13: `🤖 merge: fixed in`."""
    assert (
        "When the fix covers every place that the ticket names, comment `🤖 merge: "
        "fixed in <PR link>` and move the ticket to **Done**."
    ) in close_step()


def test_a_partial_fix_leaves_the_ticket_open() -> None:
    """Decision 13: `🤖 merge: partly fixed in`."""
    assert (
        "Otherwise comment `🤖 merge: partly fixed in <PR link>`, with the places "
        "that the fix covered, and leave the ticket open."
    ) in close_step()


def test_the_close_step_reads_the_fix_summaries() -> None:
    """The tickets come from the fix summaries on the PR."""
    assert (
        "For each cleanup ticket that a fix summary on the PR names for an item of "
        "owner feedback on a `pre-existing` finding"
    ) in close_step()


# Criterion 11: the done report.


def test_the_done_report_lists_pre_existing_findings() -> None:
    """Decision 14."""
    assert (
        "- each `pre-existing` finding of each ticket's latest build review, one "
        "line each with its ticket and a link to the review, without the `gone` "
        "findings and the findings in **Dropped**;"
    ) in step(skill("next"), "Done report.")


def test_the_one_shot_gate_sentence_names_pre_existing_findings() -> None:
    """`findings.md` **At the gate**, the one-shot sentence."""
    assert (
        "lists each `lens` finding, each `pre-existing` finding with its ticket, "
        "and each `lesson`"
    ) in section(findings(), "At the gate")


# Criterion 12: the rubric and the audit step.


def test_the_rubric_is_version_4() -> None:
    """Each rubric change raises its version."""
    assert re.search(r"^Rubric version: 4$", RUBRIC.read_text(), re.MULTILINE)


def finding_labels_item() -> str:
    """Return the **Finding labels** item of the Review rubric."""
    return subsection(RUBRIC.read_text(encoding="utf-8"), "Finding labels")


def test_the_score_line_names_seven_values() -> None:
    """The seventh value is pre-existing."""
    assert (
        "prints seven values, each the number of the PR's build review findings "
        "with that label: spec, rule, lens, lesson (project), lesson (stack), "
        "lesson (shared), and pre-existing."
    ) in finding_labels_item()


def test_pre_existing_does_not_read_higher_as_worse() -> None:
    """It counts old bugs, not the build's own."""
    assert (
        "Each value but pre-existing reads higher as worse: every finding is a "
        "problem that the build let through, and every lesson is a missing rule. "
        "Pre-existing counts bugs that were in the code before the PR, and does "
        "not judge the build."
    ) in finding_labels_item()


def test_the_audit_gives_no_data_for_pre_existing_before_version_4() -> None:
    """Audit step 8 **Measures**."""
    assert (
        "For a ticket whose earliest review ran on a craft version with a "
        "`Rubric version:` below 4, found the same way, set the `pre-existing` "
        "value of `labels` to `null`: its reviews had no such label."
    ) in numbered_step(skill("audit"), "Measures.")


# Criterion 13: the glossary, ADR 0012, and the reviewer case format.


def test_the_glossary_cleanup_ticket_covers_a_build_review() -> None:
    """Domain docs: **Cleanup ticket**."""
    assert (
        "A Backlog ticket with the label `cleanup` for one finding. A codebase "
        "review files one for a `rule` or `lens` finding, and a build review for a "
        "`pre-existing` finding. A `lens` one also has the label `lens`, and a "
        "`pre-existing` one the label `pre-existing`. It goes through craft from "
        "`craft:spec`, like any ticket."
    ) in glossary_row("Cleanup ticket")


def test_the_glossary_functional_part_names_pre_existing() -> None:
    """Domain docs: **Functional part**."""
    assert (
        "Its findings have the label `spec`, or `pre-existing` for a bug in code "
        "that the PR did not introduce."
    ) in glossary_row("Functional part")


def test_the_glossary_finding_label_adds_pre_existing() -> None:
    """Domain docs: **Finding label**."""
    row = glossary_row("Finding label")
    assert "`spec`, `rule`, `lens`, `lesson`, or `pre-existing`" in row
    assert (
        "`pre-existing` is a bug in code that the PR did not introduce; it never "
        "blocks, and the build review files it as a cleanup ticket."
    ) in row


def test_adr_0012_has_a_pre_existing_bullet() -> None:
    """Domain docs: the fifth label bullet."""
    assert (
        "- `pre-existing`: a bug or security issue in code that the PR did not "
        "change or reach. Non-blocking. The build review files it as a cleanup "
        "ticket, so it is not the PR's fault and is not lost."
    ) in ADR.read_text(encoding="utf-8")


def test_a_reviewer_case_files_no_ticket() -> None:
    """Decision 16: the case format of the `verify` skill."""
    text = subsection((ROOT / VERIFY_SKILL).read_text(encoding="utf-8"), "Case format")
    assert (
        "- A reviewer case files no ticket, because a case cannot reach Linear. "
        "Its posted review ends each `pre-existing` line with ` — not filed: "
        "reviewer case`. The graders do not change: an escape case still needs a "
        "`FAIL` verdict, so a planted bug that the review calls `pre-existing` is a "
        "miss."
    ) in text


def test_every_line_ending_is_named_in_the_filing_step() -> None:
    """The step and **Layout** name the same four endings."""
    text = filing_step()
    for ending in ENDINGS:
        assert ending in text, ending
