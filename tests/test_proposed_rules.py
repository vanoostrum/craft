# Copyright (C) 2026 Theo van Oostrum
"""A `lesson` becomes a proposed rule at the merge gate, and Watched lens feedback."""

import re

from tests.skill_text import (
    ROOT,
    build_review,
    bullet,
    engineering_rules,
    findings,
    item,
    numbered_step,
    reviewer_task,
    section,
    skill,
    step,
)

DOC = "`Watched lens feedback`"
GATE_SENTENCE = (
    '"approve" merges the PR and does for every proposed rule what its line says; '
    "to change the wording or to drop a rule, reply with feedback"
)
KIND_ORDER = (
    "`shared` when the problem does not depend on the project or the stack; "
    "else `stack <stack>` when `Stacks` names a profile for the file of the "
    "finding; else `project <Linear project>`"
)
WIDEST = (
    "takes the widest kind among all the entries it names, the older entries and "
    "the entry of this PR, in the order `shared`, `stack`, `project`"
)


def watched() -> str:
    """Return the **Watched lens feedback** section of `craft:rules`."""
    return section(skill("rules"), "Watched lens feedback")


def lesson() -> str:
    """Return the `lesson` bullet of `## Build review`, with its sub-bullets."""
    rest = build_review().split("- **`lesson`.**", 1)[1]
    end = re.search(r"\n\n(?! )", rest)
    return rest[: end.start()] if end else rest


def fix() -> str:
    """Return the **Fix** section of `craft:build`."""
    return section(skill("build"), "Fix")


def merge_step(name: str) -> str:
    """Return the numbered step of `craft:merge` whose bold name is `name`."""
    return numbered_step(skill("merge"), name)


def glossary_row(term: str) -> str:
    """Return the glossary row of `term`."""
    text = (ROOT / "GLOSSARY.md").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.startswith(f"| {term} |"))


def adr(name: str) -> str:
    """Return the text of the ADR whose file name starts with `name`."""
    return next((ROOT / "docs" / "adr").glob(f"{name}-*.md")).read_text("utf-8")


# Criterion 1: `craft:rules` names Watched lens feedback.


def test_rules_name_the_document_and_its_place() -> None:
    """The document is `Watched lens feedback` in the Linear project `Craft`."""
    text = watched()
    assert f"the Linear document {DOC} in the Linear project `Craft`" in text


def test_rules_give_the_three_kinds_and_where_each_counts() -> None:
    """Review focus 4: `project`, `stack`, and `shared` each count somewhere else."""
    kinds = bullet(watched(), "Kinds.")
    assert "`project <Linear project>` counts again only in the same project" in kinds
    assert (
        "`stack <stack>` counts again in any project whose `Stacks` names that "
        "profile for the file of the finding" in kinds
    )
    assert "`shared` counts again in any project" in kinds


def test_rules_give_the_entry_format() -> None:
    """An entry is the kind, the bold smell, one sentence, and the PR link."""
    entry = bullet(watched(), "Entry format.")
    assert (
        "its kind in backticks, the smell or principle in bold, one sentence on "
        "the problem, and the PR link" in entry
    )
    assert "`` - `stack python-fastapi` **Shotgun Surgery**: " in entry


def test_rules_hold_the_kind_rule_in_its_order() -> None:
    """Review focus 5: `shared` first, and `Stacks` `none` gives no `stack`."""
    kind = bullet(watched(), "Kind rule.")
    assert KIND_ORDER in kind
    assert "the file is the file that the feedback is about" in kind
    assert "feedback about no file is `shared` or `project`" in kind
    assert "A project with `Stacks` `none` never gets a `stack` entry or lesson" in kind
    assert WIDEST in bullet(watched(), "Widest kind.")


def test_rules_say_who_writes_reads_and_removes() -> None:
    """Build writes an entry, the reviewer reads, and merge removes entries."""
    who = bullet(watched(), "Who.")
    assert "**Fix** in `craft:build` adds an entry" in who
    assert "The fresh reviewer of `craft:review` reads the document in full" in who
    assert "`craft:merge` removes the entries of a lesson after the merge" in who


def test_rules_handle_two_documents() -> None:
    """Every step reads both; entries go to the oldest; removal where they are."""
    two = bullet(watched(), "Two documents.")
    assert "every step reads both" in two
    assert "Craft adds entries only to the oldest" in two
    assert "An entry is removed from the document that holds it" in two


def test_every_project_reads_and_writes_the_document() -> None:
    """**One project's tickets** lets each project read and write the document."""
    text = item(skill("rules"), "One project's tickets.")
    assert f"The document {DOC} in the Linear project `Craft`" in text
    assert "a step in any project reads it and writes it" in text


def test_project_rules_format_allows_a_lesson_source_and_orders_sections() -> None:
    """`Source: lesson, <PR URL>`; topics, `## Lessons`, `## Metrics`, CLAUDE.md."""
    text = item(engineering_rules(), "`docs/engineering.md` format.")
    assert "`Source: lesson, <PR URL>` for a rule from a lesson" in text
    order = ["`## <topic>`", "`## Lessons`", "`## Metrics`", "`## In CLAUDE.md`"]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


# Criterion 2: **Fix** in `craft:build` adds an entry.


def test_fix_adds_an_entry_for_lens_feedback() -> None:
    """Owner feedback on a `lens` finding adds an entry, also a second one."""
    text = fix()
    assert (
        "For each item of owner feedback on a `lens` finding, also add an entry to "
        "**Watched lens feedback**" in text
    )
    assert "in the entry format from `craft:rules`" in text
    assert "with its kind by the **Kind rule**" in text
    assert "also when an entry of the same kind is already there" in text


def test_fix_reads_again_and_creates_only_when_none() -> None:
    """Parallel build threads: read again, create only when a new search finds none."""
    text = fix()
    assert "Right before you write, search the Craft project for the document" in text
    assert "add your bullet to that latest content" in text
    assert "Create the document only when that new search finds none" in text


def test_fix_keeps_its_general_steps_outside_the_watched_entry() -> None:
    """Every fix runs verify, CI, the fix summary, and the follow-up review."""
    paragraphs = fix().split("\n\n")
    general = next(p for p in paragraphs if "Run steps 4 to 8" in p)
    assert not general.startswith("**Watched entry.**")
    assert "load `craft:review` again" in general
    watched_entry = next(p for p in paragraphs if p.startswith("**Watched entry.**"))
    assert "Run steps 4 to 8" not in watched_entry


def test_fix_merges_a_second_document_into_the_oldest() -> None:
    """Two documents: entries move into the oldest; the newer keeps only a link."""
    text = fix()
    assert "move the entries of the newer one into the oldest" in text
    assert "leave the newer one empty, apart from a link to the oldest" in text


# Criterion 3: three kinds and three sources of a `lesson`.


def test_lesson_has_three_kinds() -> None:
    """A `lesson` is marked `project`, `stack`, or `shared`."""
    assert "marked `project`, `stack`, or `shared`" in lesson()
    row = next(
        line for line in build_review().splitlines() if line.startswith("| `lesson` |")
    )
    assert "marked `project`, `stack`, or `shared`" in row


def test_lesson_is_never_fixed_and_waits_for_the_gate() -> None:
    """Gate feedback 1: a lesson is a named rule that only the owner decides on."""
    text = lesson()
    assert "Give the proposed rule as a bold name and one sentence" in text
    assert "the build never fixes it" in text
    assert "it does not change the verdict" in text
    assert "the owner decides on it at the merge gate, as a proposed rule" in text


def test_lesson_has_three_sources() -> None:
    """A blocking `rule` finding, technical feedback, and repeated `lens` feedback."""
    text = lesson()
    assert "A `lesson` has three sources" in text
    assert (
        "a blocking `rule` finding, when a more specific rule for this project or "
        "stack would have stopped the problem" in text
    )
    assert (
        "technical owner feedback at the merge gate that is not about a `lens` "
        "finding" in text
    )
    assert "Feedback on a `spec` finding or on the behavior is no lesson" in text
    assert (
        "a `lens` feedback item in a fix summary of the same kind of problem as an "
        "older entry in **Watched lens feedback** that counts for this project" in text
    )
    assert "An older entry is one with the link of another PR" in text


def test_lens_lesson_names_every_entry() -> None:
    """Review focus 4: the lesson names each older entry and this PR's entry."""
    text = lesson()
    assert (
        "names every older entry of the same kind that counts for this project, and "
        "the entry that this fix added" in text
    )
    assert "with no such older entry gives no lesson" in text


def test_lesson_line_gives_kind_and_source() -> None:
    """The line has `(shared)` too, and `from feedback <n>, <fix summary link>`."""
    text = build_review()
    assert (
        "A `lesson` adds `(project)`, `(stack)`, or `(shared)` after its label" in text
    )
    assert "— from 3 ``" in text
    assert "— from feedback 2, <fix summary link>, <PR URL>, <PR URL> ``" in text


def test_reviewer_reads_the_document_and_writes_lessons() -> None:
    """The reviewer reads the document in full, both when there are two."""
    task = reviewer_task()
    assert (
        f"Read the Linear document {DOC} in the Linear project `Craft` in full" in task
    )
    assert "both documents when there are two with that title" in task
    assert (
        "Write each `lesson` as the `lesson` bullet of `## Build review` says" in task
    )


# Criterion 4: **Proposed rules** at the merge gate.


def test_at_the_gate_lists_proposed_rules() -> None:
    """**Proposed rules** replaces **Lessons**, with the line and the sentence."""
    text = section(findings(), "At the gate")
    assert "**Lessons**" not in text
    assert "then **Proposed rules** for the `lesson` findings" in text
    assert (
        "the lesson's number, its kind, the bold name and its sentence, and what "
        "approval does" in text
    )
    assert (
        "the rule goes into `docs/engineering.md`, and a stack or shared rule also "
        "into a rule change ticket" in text
    )
    assert (
        "In a project without `docs/engineering.md`, the line says that approval "
        "files a rule change ticket instead" in text
    )
    assert GATE_SENTENCE in text


def test_merge_gate_step_posts_proposed_rules() -> None:
    """Step 5 of `craft:review` lists **Proposed rules** as **At the gate** says."""
    text = step(skill("review"), "If PASS:")
    assert "**Lessons**" not in text
    assert (
        "with the line of each proposed rule and the approve sentence from "
        "**At the gate**" in text
    )
    assert "Leave out each `gone` finding" in text


# Criterion 5: feedback on a proposed rule is `noted`; a dropped one is `gone`.


def test_ripple_check_notes_the_new_wording_or_dropped() -> None:
    """The `noted` line gives the new wording or `dropped`; items are numbered."""
    text = section(findings(), "Ripple check")
    assert "as `noted`, with the new wording or the word `dropped`" in text
    assert "Number each item of owner feedback from 1" in text


def test_follow_up_review_copies_forward_or_marks_gone() -> None:
    """Review focus 2: the owner's wording is copied; a dropped lesson is `gone`."""
    text = section(findings(), "Follow-up review")
    assert "`noted` for an item on a `lesson`, with the new wording or the word" in text
    assert "copy it forward with the owner's wording" in text
    assert "mark it `gone` with the reason `dropped by the owner`" in text
    assert "that is the only `gone` lesson" in text
    assert (
        "keeps its source as written: `from <n>` with a link to the review that "
        "holds it, or `from feedback <n>, <fix summary link>` with the PR links of "
        "its entries" in text
    )


def test_gate_and_fix_say_the_same_about_noted() -> None:
    """**The gate** in `craft:rules` and **Fix** in `craft:build` agree."""
    gate = skill("rules").split("Any other reply from the owner is feedback.", 1)[1]
    gate = gate.split("\n- **", 1)[0]
    assert "The `noted` line gives the new wording or the word `dropped`" in gate
    text = fix()
    assert "as `noted`, with the new wording or the word `dropped`" in text
    assert "Number each item of owner feedback in the fix summary, from 1" in text


# Criterion 6: `craft:merge` writes the approved rules before Check CI.


def test_write_step_sits_between_the_gate_and_ci() -> None:
    """The new step comes after **Check the gate** and before **Check CI**."""
    text = section(skill("merge"), "Steps")
    order = [
        "1. **Check the gate.**",
        "2. **Write the approved rules.**",
        "3. **Check CI.**",
        "4. **Merge.**",
        "5. **File the lessons.**",
    ]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


def test_write_step_writes_each_rule_that_is_not_gone() -> None:
    """Each proposed rule goes into its section with `Source: lesson, <PR URL>`."""
    text = merge_step("Write the approved rules.")
    assert "add each proposed rule of the latest review that is not `gone`" in text
    assert "in a `## Lessons` section" in text
    assert "`Source: lesson, <PR URL>`" in text
    assert "commit with the message `Add the approved rules`" in text
    assert "the `Craft-Issue:` trailer" in text
    assert "The approved wording needs no new review" in text


def test_retry_does_not_review_again_or_write_twice() -> None:
    """Review focus 3: the rule commit is not a commit after the gate."""
    gate = merge_step("Check the gate.")
    assert (
        "A commit with the message `Add the approved rules` from **Write the "
        "approved rules** that changes only `docs/engineering.md` does not count "
        "as a commit after the gate" in gate
    )
    text = merge_step("Write the approved rules.")
    assert "Skip a rule whose bold name is already in the file" in text
    assert "Leave the Metrics report in the PR body as it is" in text


def test_write_step_waits_for_ci_without_touching_metrics() -> None:
    """Gate feedback 3: the wait keeps Metrics, and a red check is a failed merge."""
    text = merge_step("Write the approved rules.")
    assert "Wait for CI" not in text
    assert (
        "poll the required checks on the new head in a subagent on the "
        "`CI polling and log reading` model from `models.md`" in text
    )
    assert "A required check that fails on the rule commit is a failed merge" in text
    assert "follow **Escalation**" in text


# Criterion 7: the step after **Merge** files tickets and removes entries.


def test_file_step_runs_only_after_a_merged_pr() -> None:
    """Review focus 3: a merge that fails leaves Linear unchanged."""
    text = merge_step("File the lessons.")
    assert "Run this step only after **Merge** merged the PR" in text
    assert "A merge that fails or waits does not reach this step" in text
    assert "Linear stays unchanged" in text


def test_file_step_files_stack_and_shared_tickets() -> None:
    """The title, label, and description of a stack or shared lesson's ticket."""
    text = merge_step("File the lessons.")
    assert (
        "`Change profiles/<stack>.md rule **<name>**` with the label `profile`" in text
    )
    assert "`Change engineering.md rule **<name>**` with no label" in text
    assert "in the Linear project `Craft`, in **Backlog**" in text
    assert (
        "the rule's file and bold name, the proposed wording, the finding it came "
        "from, and the PR link" in text
    )


def test_file_step_dedupes_by_file_and_bold_name() -> None:
    """Review focus 1: one ticket per rule; each PR is evidence; no repeat."""
    text = merge_step("File the lessons.")
    assert "The rule's file and bold name are the dedupe key" in text
    assert (
        "add a comment with the PR link as evidence, and file no second ticket" in text
    )
    assert "If that ticket already links this PR, add nothing" in text


def test_file_step_removes_the_entries_of_each_lesson() -> None:
    """Review focus 2: entries go, except those of a dropped lesson."""
    text = merge_step("File the lessons.")
    assert (
        "whose rule was written, or whose rule change ticket was filed or got this "
        "PR as evidence" in text
    )
    assert "remove every **Watched lens feedback** entry that the lesson names" in text
    assert "from the document that holds it" in text
    assert "Skip an entry that is already gone" in text
    assert "Keep the entries of a `gone` lesson" in text
    assert "For each `lesson` of the latest review that is not `gone`" in text


def test_reviewer_picks_the_kind_and_reuses_the_bold_name() -> None:
    """The reviewer uses the Kind rule, Widest kind, and an open ticket's name."""
    task = reviewer_task()
    assert "Pick its kind by the **Kind rule**, `shared` first" in task
    assert "by **Widest kind** for a lesson from several entries" in task
    assert "reuse the bold name of an open rule change ticket for the same rule" in task
    text = lesson()
    assert "**Kind rule**" in text
    assert "**Widest kind**" in text
    assert "reuse its bold name" in text


# Criterion 8: one-shot mode, and a project without `docs/engineering.md`.


def test_one_shot_and_no_project_rules_write_no_rule() -> None:
    """No rule is written, and no file is created."""
    text = merge_step("Write the approved rules.")
    assert (
        "Write no rule in one-shot mode, or in a project without "
        "`docs/engineering.md`, and create no file" in text
    )


def test_project_lesson_without_a_rule_becomes_a_ticket() -> None:
    """A project lesson ticket lives in the project's Linear project, deduped."""
    text = merge_step("File the lessons.")
    assert (
        "**Project lesson, in one-shot mode or with no `docs/engineering.md`.**" in text
    )
    assert "in the project's Linear project, in **Backlog**" in text
    assert "titled `Change docs/engineering.md rule **<name>**`" in text
    assert "search the open tickets of the Linear project where the ticket goes" in text


def test_stack_lesson_without_project_rules_gets_only_its_ticket() -> None:
    """In a gated project without `docs/engineering.md`, no project copy."""
    text = merge_step("Write the approved rules.")
    assert (
        "A stack or shared lesson then gets no project copy, only its rule change "
        "ticket" in text
    )


# Criterion 9: the done report lists the lessons.


def test_one_shot_gate_text_names_the_lessons_in_the_done_report() -> None:
    """Gate feedback 4: the one-shot line of **At the gate** names the lessons."""
    text = section(findings(), "At the gate").split("In one-shot mode", 1)[1]
    assert "lists each `lens` finding and each `lesson`" in text


def test_done_report_lists_lessons_per_ticket() -> None:
    """Each lesson of each ticket's latest build review, with its ticket link."""
    report = step(skill("next"), "Done report.")
    line = next(line for line in report.splitlines() if "`lesson`" in line)
    assert "each ticket's latest build review" in line
    assert (
        "one line each with its kind, the bold name, and the link to its rule "
        "change ticket" in line
    )


# Criterion 10: the glossary and the ADRs.


def test_glossary_has_the_new_and_changed_terms() -> None:
    """**Proposed rule**, **Watched lens feedback**, and the changed terms."""
    assert "A `lesson` at the merge gate" in glossary_row("Proposed rule")
    assert "The Linear document in the Craft project" in glossary_row(
        "Watched lens feedback"
    )
    les = glossary_row("Lesson")
    assert "marked `project`, `stack`, or `shared`" in les
    assert "from technical owner feedback at the merge gate" in les
    assert "an older entry in **Watched lens feedback**" in les
    ticket = glossary_row("Rule change ticket")
    assert "`craft:spec` files one" in ticket
    assert "`craft:merge` files one" in ticket
    assert "`Change docs/engineering.md rule **<name>**`" in ticket
    assert "for a rule from a lesson, the PR it came from" in glossary_row(
        "Project rules"
    )


def test_adrs_name_the_three_kinds_and_a_lesson_source() -> None:
    """ADR 0012 has three kinds and sources; ADR 0011 lets a rule link its PR."""
    line = next(
        line for line in adr("0012").splitlines() if line.startswith("- `lesson`:")
    )
    assert "marked `project`, `stack`, or `shared`" in line
    assert "from technical owner feedback at the merge gate" in line
    assert "for the second time for the same kind of problem" in line
    assert "for a rule from a lesson, the PR it came from" in adr("0011")
