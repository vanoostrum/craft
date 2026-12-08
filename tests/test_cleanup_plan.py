# Copyright (C) 2026 Theo van Oostrum
"""A codebase review files one ticket per module and ends in a cleanup plan.

CRAFT-289, `docs/adr/0017`.
"""

from tests.skill_text import (
    GLOSSARY,
    RULES,
    adr,
    glossary_row,
    item,
    numbered_step,
    one_shot,
    section,
    skill,
    spec_one_shot_step,
    step,
    table_row,
)

SENTENCE = (
    "`Standing approval: craft may squash-merge each pull request for a ticket of"
    " one-shot plan <PLAN-KEY> into <base> of <owner/repo> once its fresh review"
    " passes and its required checks are green, in any thread, without asking me"
    " again.`"
)
CLEANUP_PLAN = "**Cleanup plan** in `craft:rules`"


def scope() -> str:
    """Return `## Codebase scope` of `craft:review`."""
    return section(skill("review"), "Codebase scope")


def scope_intro() -> str:
    """Return the paragraphs of `## Codebase scope` before its first step."""
    return scope().split("\n1. ", 1)[0]


def tickets() -> str:
    """Return the **Tickets.** item of step 7 of the codebase scope."""
    return item(scope(), "Tickets.")


def end_part(name: str) -> str:
    """Return the bullet `name` of the **End.** step of the codebase scope."""
    return item(numbered_step(scope(), "End."), name)


def rules_one_shot() -> str:
    """Return the One-shot mode section of `craft:rules`."""
    return section(skill("rules"), "One-shot mode")


def cleanup_plan_item() -> str:
    """Return the **Cleanup plan.** item of One-shot mode in `craft:rules`."""
    return numbered_step(rules_one_shot(), "Cleanup plan.")


def next_item(label: str) -> str:
    """Return the numbered item `label` of the One-shot section of `craft:next`."""
    return numbered_step(one_shot(), label)


# Criterion 1: one cleanup ticket per module.


def test_scope_intro_files_one_ticket_per_module() -> None:
    """Places: the opening paragraph names the module ticket and the plan."""
    assert (
        "and files the findings of each module as one cleanup ticket, and ends with "
        "a one-shot cleanup plan of them, as step 8 says."
    ) in scope_intro()


def test_scope_intro_changes_nothing_until_its_end() -> None:
    """Places: no ticket move, comment, gate, branch, or commit until the end."""
    assert (
        "Until its end, it moves no ticket, posts no step comment, has no gate, makes "
        "no branch, and makes no commit. Its end makes the cleanup plan and asks for "
        "its merge approval, as step 8 says."
    ) in scope_intro()


def test_a_finding_with_no_match_goes_into_the_module_ticket() -> None:
    """Criterion 1: a finding with no open or canceled match."""
    assert (
        "A finding with no open or canceled match goes into the module ticket."
    ) in tickets()


def test_a_module_with_such_a_finding_gets_one_ticket() -> None:
    """Criterion 1: one new ticket, in Backlog, with no priority."""
    assert (
        "A module with at least one such finding gets one new ticket in the "
        "project's Linear project and team, in **Backlog**, with no priority."
    ) in tickets()


def test_the_module_ticket_title() -> None:
    """Criterion 1: `Clean up <module>`."""
    assert "Its title is `Clean up <module>`, such as `Clean up src/`." in tickets()


def test_the_module_ticket_lists_each_finding() -> None:
    """Criterion 1: one numbered item per finding, with label, places, and why."""
    assert (
        "Its description has one numbered item per finding: the finding line with "
        "its label, every place with file and line, and the why. It also has the "
        "run's head and a link to the document."
    ) in tickets()


def test_the_module_ticket_has_only_the_cleanup_label() -> None:
    """Criterion 1 and decision 15: no `lens` label on the ticket."""
    text = tickets()
    assert "Its only label is `cleanup`." in text
    assert "Create the label when the team does not have it yet." in text
    assert "also `lens`" not in text


# Criterion 2: the match stays per finding.


def test_the_match_reads_the_listed_findings() -> None:
    """Criterion 2 and decision 25: a listed finding with the same rule or smell."""
    assert (
        "a ticket with the label `cleanup` in the project's Linear project that "
        "lists a finding with the same rule or smell, which shares a place with the "
        "new finding"
    ) in tickets()


def test_the_module_section_names_the_module_ticket() -> None:
    """Criterion 2: the document's module section in `findings.md`."""
    layout = section((RULES / "findings.md").read_text("utf-8"), "Codebase review")
    assert (
        "each with its label and its module ticket key, `reused <key>`, or "
        "`canceled before: <key>`"
    ) in layout


def test_the_done_step_writes_the_module_ticket_key() -> None:
    """Criterion 2: the review's own **Done.** item names the module ticket."""
    assert (
        "each finding that holds with its module ticket key, `reused <key>`, or "
        "`canceled before: <key>`"
    ) in item(scope(), "Done.")


# Criterion 3: the plan ticket.


def test_the_last_run_creates_the_plan_ticket() -> None:
    """Criterion 3 and decisions 11 and 13: title, place, and state."""
    assert (
        "In the run that sets the document to `Status: done`, when the document has "
        "at least one module ticket, from this run or an earlier one, create the "
        "plan ticket `Plan: Codebase cleanup <YYYY-MM-DD>` in the project's Linear "
        "project and team, in **Specifying**, with the date of the document's title."
    ) in end_part("Plan.")


def test_the_plan_ticket_links_the_document_and_lists_the_tickets() -> None:
    """Criterion 3: plan document, path order, and mode."""
    assert (
        "Its description links the document as the plan document, and lists the "
        "module tickets in path order, each with its mode."
    ) in end_part("Plan.")


def test_the_plan_ticket_steers_one_shot() -> None:
    """Criterion 3: `## Steering` with `mode=one-shot` and the defaults."""
    assert (
        "It has `## Steering` with `mode=one-shot` and the defaults of the other "
        "arguments, as Steering in `craft:rules` says."
    ) in end_part("Plan.")


def test_a_production_module_ticket_is_gated() -> None:
    """Criterion 3, decision 7, and Review focus 5: staging or production."""
    assert (
        "A module ticket that sets up or changes staging or production, or depends "
        "on one, is listed with `mode=gated`, as **Gated tickets** in step 4 of "
        "`craft:plan` says."
    ) in end_part("Plan.")


def test_a_run_with_modules_left_makes_no_plan() -> None:
    """Criterion 3 and Review focus 2: the plan waits for the last run."""
    assert "A run that ends with modules left creates no plan." in end_part("Plan.")


# Criterion 4: the end message.


def test_the_end_message_gives_the_plan_and_the_sentence() -> None:
    """Criterion 4 and decision 14: the sentence names only the ticket PRs."""
    assert (
        "When the run made a plan, add the plan ticket link and this merge approval "
        f"sentence, filled in and ready to copy: {SENTENCE}"
    ) in end_part("Message.")


def test_the_sentence_names_no_plan_pr() -> None:
    """Decision 14: a cleanup plan has no plan PR."""
    assert "plan PR" not in SENTENCE


def test_no_module_ticket_means_nothing_to_plan() -> None:
    """Criterion 4 and Review focus 1: no finding filed, no plan."""
    assert (
        "When the document is done with no module ticket, say that there is nothing "
        "to plan."
    ) in end_part("Message.")


# Criterion 5: the owner's answer.


def test_the_sentence_is_recorded_on_the_plan_ticket() -> None:
    """Criterion 5: the `🤖 Approved: plan` comment."""
    assert (
        "When the owner replies with the sentence, post `🤖 Approved: plan (merge "
        "approval in chat, message <message id>)` on the plan ticket, with the id "
        "of the owner's message."
    ) in end_part("Approval.")


def test_the_approval_moves_the_backlog_module_tickets() -> None:
    """Criterion 5 and decision 12: sub-issues in Todo, with Steering."""
    assert (
        "Move each module ticket that is still in **Backlog** to **Todo**, as a "
        "sub-issue of the plan ticket, with a copy of the plan ticket's "
        "`## Steering`, and `mode=gated` where **Plan** set it."
    ) in end_part("Approval.")


def test_a_module_ticket_that_left_backlog_stays() -> None:
    """Criterion 5 and decision 20: a Paths row."""
    assert (
        "A module ticket that left **Backlog** stays where it is, outside the plan."
    ) in end_part("Approval.")


def test_the_approval_runs_next_on_the_plan_ticket() -> None:
    """Criterion 5: `craft:next` starts the spec lane."""
    assert (
        f"Then run `craft:next` on the plan ticket, as {CLEANUP_PLAN} says."
    ) in end_part("Approval.")


def test_a_bare_approve_asks_once() -> None:
    """Criterion 5 and Review focus 3: one ask, `🤖 merge approval: asked`."""
    assert (
        'When the owner answers with a bare "approve" or 👍, ask once in the same '
        "chat for the sentence, ready to copy, and post `🤖 merge approval: asked` "
        "on the plan ticket. Do not ask again. The module tickets stay in "
        "**Backlog** until the sentence arrives."
    ) in end_part("Bare approve.")


def test_another_sentence_says_what_differs() -> None:
    """Criterion 5 and Review focus 4: another plan, repo, or base."""
    assert (
        "A sentence that names another plan, repo, or base is not the merge "
        "approval. Say what differs, and wait for the right one. The module tickets "
        "stay in **Backlog**."
    ) in end_part("Other sentence.")


def test_done_when_covers_the_cleanup_plan() -> None:
    """Places: **Done when** for `scope=codebase`."""
    assert (
        "With a cleanup plan, it is done when the merge approval is recorded and "
        "`craft:next` runs on the plan ticket."
    ) in section(skill("review"), "Done when")


def test_next_runs_craft_next_after_the_merge_approval() -> None:
    """Places: **Next**."""
    assert (
        "After the merge approval of its cleanup plan, a codebase review runs "
        "`craft:next` on the plan ticket."
    ) in section(skill("review"), "Next")


def test_another_session_moves_the_module_tickets() -> None:
    """Criterion 5 and decision 17: Resume records the sentence in any session."""
    assert (
        "For a cleanup plan, it first moves the module tickets that are still in "
        "**Backlog** to **Todo**, as step 8 of **Codebase scope** in `craft:review` "
        f"says. Then it runs `craft:next` on the plan ticket, as {CLEANUP_PLAN} says."
    ) in item(one_shot(), "A missing merge approval.")


# Criterion 6: the rules of a cleanup plan, written once in `craft:rules`.


def test_the_cleanup_plan_item_tells_a_cleanup_plan() -> None:
    """Criterion 6 and decision 21: how a step tells a cleanup plan."""
    assert (
        "A cleanup plan is a plan ticket with `mode=one-shot` that links a "
        "`Codebase review: <date>` document. That document is its plan document."
    ) in cleanup_plan_item()


def test_the_cleanup_plan_item_names_how_it_starts() -> None:
    """Criterion 6: a codebase review makes it."""
    assert (
        "A codebase review makes a one-shot plan too, as step 8 of **Codebase "
        "scope** in `craft:review` says."
    ) in cleanup_plan_item()


def test_the_cleanup_plan_item_gives_the_scope() -> None:
    """Criterion 6 and decision 18: the findings of the sub-issues."""
    assert (
        "Its scope is the findings of the module tickets that are sub-issues of the "
        "plan ticket, and a finding that a module spec lists as `Not fixed:` or "
        "`Already fixed:` counts as covered. It has no main flows and no plan PR."
    ) in cleanup_plan_item()


def test_the_cleanup_plan_item_gives_the_build_order() -> None:
    """Criterion 6 and decision 24: path order."""
    assert (
        "Its build order is the path order of the module tickets on the plan ticket."
    ) in cleanup_plan_item()


def test_the_cleanup_plan_item_starts_the_spec_lane_from_any_session() -> None:
    """Criterion 5 and decision 19: the call after the owner's sentence."""
    assert (
        "The `craft:next` call that follows the owner's merge approval sentence of "
        "a cleanup plan starts its spec lane, in any session."
    ) in cleanup_plan_item()


def test_the_cleanup_plan_item_skips_an_unapproved_plan() -> None:
    """Criterion 9 and decision 17."""
    assert (
        "`craft:next` skips a cleanup plan ticket with no `🤖 Approved: plan` comment."
    ) in cleanup_plan_item()


def test_one_shot_mode_names_the_second_way_in() -> None:
    """Places: the intro of One-shot mode."""
    assert (
        "A codebase review is the second way into one-shot mode: its one approval "
        "is the merge approval sentence in its end message, with no plan gate and "
        "no **Up front** list, as **Cleanup plan** below says."
    ) in rules_one_shot().split("\n1. ", 1)[0]


def test_one_shot_merge_approval_names_the_codebase_review() -> None:
    """Criterion 10 and Places: One-shot mode item 3."""
    assert (
        "the owner's own reply at the plan gate, or to the end message of a "
        "codebase review for a cleanup plan, with a sentence that names the plan PR "
        "and the ticket PRs of the plan, or for a cleanup plan only the ticket PRs, "
        "the repo, and the base branch."
    ) in numbered_step(rules_one_shot(), "Build lane.")


def test_the_gate_records_a_cleanup_plan_approval() -> None:
    """Places: **The gate** in `craft:rules`."""
    assert (
        "as **Merge approval** in `craft:plan` says, or as step 8 of **Codebase "
        "scope** in `craft:review` says for a cleanup plan."
    ) in skill("rules")


def test_the_steering_mode_row_points_to_the_cleanup_plan() -> None:
    """Places: the `mode` row of Steering."""
    row = table_row(skill("rules").replace("  | ", "| "), "`mode=<gated|one-shot>`")
    assert "A cleanup plan runs as **Cleanup plan** in **One-shot mode** says." in row


def test_flow_names_the_module_tickets_and_the_plan() -> None:
    """Places: the Flow paragraph of the codebase review."""
    flow = section(skill("rules"), "Flow")
    assert (
        "and files one `cleanup` ticket per module, but fixes nothing. At the end it "
        "makes a cleanup plan of them, and asks the owner for its merge approval."
    ) in flow


def test_flow_keeps_the_one_shot_rules_for_the_plan() -> None:
    """Places: the review itself stays outside the ticket flow."""
    flow = section(skill("rules"), "Flow")
    assert (
        "The rules below about tickets, gates, step comments, Steering, and git do "
        "not apply to the review itself. Its cleanup plan and the module tickets "
        "follow the one-shot rules."
    ) in flow


def test_next_reads_the_plan_document_of_a_cleanup_plan() -> None:
    """Criterion 6: **Input** of `craft:next`."""
    assert (
        "the plan document is the `Plan: <name>` document that the plan ticket "
        f"links, or that of a cleanup plan as {CLEANUP_PLAN} says."
    ) in section(skill("next"), "Input")


def test_next_sorts_a_cleanup_plan_by_its_build_order() -> None:
    """Criterion 6: step 2 of `craft:next`."""
    assert (
        "then by the build order in the table of the ticket's plan document, or of "
        f"a cleanup plan as {CLEANUP_PLAN} says."
    ) in numbered_step(skill("next"), "Sort")


def test_next_skips_an_unapproved_cleanup_plan() -> None:
    """Criterion 9: the intro of One-shot in `craft:next`."""
    assert (
        f"Skip a cleanup plan ticket as {CLEANUP_PLAN} says."
        in one_shot().split("Terms for this section", 1)[0]
    )


def test_next_terms_let_the_cleanup_plan_call_start_the_spec_session() -> None:
    """Decision 19: Terms of One-shot in `craft:next`."""
    assert (
        "`craft:build`, `craft:review`, and `craft:merge` cannot, except the call "
        f"that {CLEANUP_PLAN} names."
    ) in one_shot()


def test_spec_lane_callers_name_the_cleanup_plan_call() -> None:
    """Decision 19: **Spec lane.** of One-shot in `craft:next`."""
    text = next_item("Spec lane.")
    assert f"or by the call that {CLEANUP_PLAN} names, start one new" in text
    assert (
        "`craft:next` from `craft:build`, `craft:review`, or `craft:merge` never "
        f"starts it, except the call that {CLEANUP_PLAN} names."
    ) in text


def test_spec_reads_the_plan_document_of_a_cleanup_plan() -> None:
    """Criterion 6: step 3 of `craft:spec`."""
    assert (
        "For a cleanup plan, the plan document is the one that **Cleanup plan** in "
        "`craft:rules` names."
    ) in step(skill("spec"), "Grill.")


def test_the_spec_loop_takes_a_cleanup_plan_in_its_build_order() -> None:
    """Criterion 6: **Loop.** of One-shot in `craft:spec`."""
    assert (
        f"take the first one in build order, for a cleanup plan as {CLEANUP_PLAN} says,"
    ) in spec_one_shot_step("Loop.")


def test_the_spec_reviewer_reads_the_cleanup_plan_item() -> None:
    """Criterion 6: the task in `spec-review.md`."""
    assert (
        "For a cleanup plan, read **Cleanup plan** in `craft:rules` for its plan "
        "document, its scope, and its flows."
    ) in (RULES / "spec-review.md").read_text("utf-8")


# Criterion 7: one criterion per finding, never split, Not fixed lines.

NEVER_SPLIT = (
    "A cleanup ticket has one criterion per finding, and is never proposed for a split."
)


def test_the_spec_gate_never_splits_a_cleanup_ticket() -> None:
    """Criterion 7 and decision 4: step 8 of `craft:spec`."""
    assert NEVER_SPLIT in step(skill("spec"), "Gate.")


def test_the_one_shot_write_never_splits_a_cleanup_ticket() -> None:
    """Criterion 7 and decision 4: **Write.** of One-shot in `craft:spec`."""
    assert NEVER_SPLIT in spec_one_shot_step("Write.")


def test_out_of_scope_lists_the_findings_not_fixed() -> None:
    """Criterion 7 and decisions 9 and 10: step 5 of `craft:spec`."""
    assert (
        "For a cleanup ticket, list each finding that the spec does not fix as "
        "`Not fixed: <finding> — <reason>`, or `Already fixed: <finding> — <PR "
        "link>` when an earlier PR fixed it."
    ) in step(skill("spec"), "Write the spec")


# Criterion 8: `craft:merge` files the Not fixed findings.


def not_fixed() -> str:
    """Return the **Not fixed findings.** part of step 6 of `craft:merge`."""
    return item(skill("merge"), "Not fixed findings.")


def test_merge_files_one_ticket_for_the_not_fixed_findings() -> None:
    """Criterion 8 and decision 23: any merged `cleanup` ticket."""
    assert (
        "When the merged ticket has the label `cleanup`, and its `## Spec` lists "
        "`Not fixed: <finding> — <reason>` lines under **Out of scope**, file one "
        "new cleanup ticket in the ticket's Linear project and team, in "
        "**Backlog**, with no priority."
    ) in not_fixed()


def test_the_not_fixed_ticket_title() -> None:
    """Decision 22: the merged ticket's title, then `: not fixed in #<n>`."""
    assert (
        "Its title is the merged ticket's title, without a `: not fixed in #<n>` "
        "ending, then `: not fixed in #<PR number>`."
    ) in not_fixed()


def test_the_not_fixed_ticket_description() -> None:
    """Decision 22: label, items, PR link, and merged ticket link."""
    text = not_fixed()
    assert "Its only label is `cleanup`." in text
    assert (
        "Its description has one numbered item per finding, from the merged "
        "ticket's description: the finding line with its label, every place, the "
        "why, and the reason. It also has the PR link and a link to the merged "
        "ticket."
    ) in text


def test_the_not_fixed_ticket_is_linked_and_filed_once() -> None:
    """Criterion 8: linked, no ticket for Already fixed, none on a retry."""
    assert (
        "Link the new ticket from the merged ticket. File no ticket for `Already "
        "fixed:` lines. File none when the merged ticket already links one, so a "
        "retry files no second ticket."
    ) in not_fixed()


def test_the_not_fixed_step_runs_after_the_merge() -> None:
    """Criterion 8: inside step 6, which runs only after **Merge**."""
    assert "**Not fixed findings.**" in numbered_step(
        skill("merge"), "Close the fixed cleanup tickets."
    )


# Criterion 10: the build thread merges on the review's merge approval.


def test_merge_takes_the_sentence_from_the_codebase_review() -> None:
    """Criterion 10: step 1 of `craft:merge`."""
    assert (
        "with the sentence from the plan gate in `craft:plan`, or from the end "
        "message of a codebase review for a cleanup plan."
    ) in step(skill("merge"), "Check the gate.")


def test_merge_escalation_asks_for_the_cleanup_sentence() -> None:
    """Places: **Escalation** of `craft:merge`."""
    assert (
        "also asks for the merge approval sentence from the plan gate in "
        "`craft:plan`, or for a cleanup plan the sentence from the end message of "
        "the codebase review, filled in and ready to copy."
    ) in section(skill("merge"), "Escalation")


# Domain docs.


def test_glossary_cleanup_ticket() -> None:
    """Domain docs: **Cleanup ticket**."""
    assert (
        "A Backlog ticket with the label `cleanup`. A codebase review files one per "
        "module, with every finding of that module that has no match. A build review "
        "files one per `pre-existing` finding, with the label `pre-existing` too. "
        "`craft:merge` files one for the `Not fixed:` findings of a merged cleanup "
        "ticket. It goes through craft from `craft:spec`, like any ticket, or in the "
        "cleanup plan of its codebase review."
    ) in glossary_row("Cleanup ticket")


def test_glossary_cleanup_plan() -> None:
    """Domain docs: the new term points to the item."""
    assert (
        "The one-shot plan that a codebase review makes of its module tickets when "
        "its document is done, as **Cleanup plan** in `craft:rules` says."
    ) in glossary_row("Cleanup plan")


def test_glossary_codebase_review_files_module_tickets() -> None:
    """Domain docs: **Codebase review**."""
    assert (
        "and files the findings of each module as one cleanup ticket. When no module "
        "is `not reached` and the document has at least one module ticket, it makes "
        "a cleanup plan of them."
    ) in glossary_row("Codebase review")


def test_glossary_merge_approval_covers_a_cleanup_plan() -> None:
    """Domain docs: **Merge approval**."""
    assert (
        "The owner's own chat message at a one-shot plan gate, or at the end of a "
        "codebase review for its cleanup plan, that lets craft merge the plan PR, "
        "where the plan has one, and each ticket PR of that plan into its base "
        "branch of its repo once review passes and checks are green."
    ) in glossary_row("Merge approval")


def test_glossary_has_one_cleanup_plan_row() -> None:
    """Domain docs: the new term has one row."""
    assert GLOSSARY.read_text("utf-8").count("\n| Cleanup plan |") == 1


def test_adr_0017_records_the_cleanup_plan() -> None:
    """Domain docs: ADR 0017 and its rejected options."""
    text = adr("0017")
    assert text.startswith("# A codebase review ends in a cleanup plan\n")
    assert "We rejected a `mode=one-shot` flag on `craft:next`" in text
    assert "We rejected a standing approval in `.claude/craft.md`" in text
    assert "We kept one build at a time" in text
    assert "rejected a cleanup mode with no grill" in text
