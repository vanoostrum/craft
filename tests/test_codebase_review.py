# Copyright (C) 2026 Theo van Oostrum
"""`craft:review scope=codebase` reviews a whole repo and files cleanup tickets."""

import re

import pytest

from tests.skill_text import (
    EVALS,
    GLOSSARY,
    ROOT,
    RULES,
    SHARED,
    after,
    build_review,
    findings,
    frontmatter,
    glossary_row,
    grader_passes,
    intro,
    item,
    quoted_task,
    section,
    skill,
    subsection,
    table_row,
)

# Words that tie a text to the codebase review; `## Finding check` has none.
CODEBASE_WORDS = ("codebase", "module", "cleanup", "whole repo", "Codebase review")


def scope() -> str:
    """Return `## Codebase scope` of `craft:review`."""
    return section(skill("review"), "Codebase scope")


def codebase_review() -> str:
    """Return `## Codebase review` of `findings.md`."""
    return section(findings(), "Codebase review")


def finding_check() -> str:
    """Return `## Finding check` of `findings.md`."""
    return section(findings(), "Finding check")


def scope_step(name: str) -> str:
    """Return the numbered step of `## Codebase scope` whose bold name is `name`."""
    return item(scope(), name)


def reviewer_task() -> str:
    """Return the quoted task that the codebase review gives each module reviewer."""
    return quoted_task(scope_step("Reviewer."))


# Criterion 1: the codebase scope needs no ticket and changes none.


def test_review_input_names_the_codebase_scope() -> None:
    """Places: **Input** names `scope=codebase` with no ticket."""
    text = section(skill("review"), "Input")
    assert "or `scope=codebase` with no ticket, for a codebase review" in text
    assert "see **Codebase scope**" in text


def test_review_description_names_the_codebase_scope() -> None:
    """Criterion 1: the skill description says when to run the codebase scope."""
    description = frontmatter(RULES.parent / "review" / "SKILL.md")["description"]
    assert "scope=codebase" in description
    assert "Run craft:review scope=codebase" in description


def test_ticket_steps_point_to_the_codebase_scope() -> None:
    """Places: the PR steps say to follow **Codebase scope** instead."""
    text = section(skill("review"), "Steps")
    assert text.lstrip().startswith(
        "The steps below review one PR. For `scope=codebase`, follow "
        "**Codebase scope** instead."
    )


def test_codebase_scope_needs_no_ticket_and_changes_none() -> None:
    """Criterion 1: no ticket, no PR, no move, no step comment, no branch, no commit."""
    text = scope()
    assert "it needs no ticket and no PR" in text
    for part in (
        "It moves no ticket",
        "posts no step comment",
        "has no gate",
        "makes no branch",
        "makes no commit",
    ):
        assert part in text
    assert "It fixes nothing" in text


def test_done_when_and_next_name_the_codebase_scope() -> None:
    """Places: **Done when** and **Next** cover a codebase review."""
    review = skill("review")
    assert (
        "For `scope=codebase`: no module of the document is `not reached`, or the "
        "run sent its end message with the modules left."
    ) in section(review, "Done when")
    assert "A codebase review has no next step." in section(review, "Next")


# Criterion 2: the Flow table and the paragraph outside the ticket flow.


def test_flow_has_a_codebase_review_row() -> None:
    """Criterion 2: a Flow row for `craft:review scope=codebase`, with no lane."""
    flow = section(skill("rules"), "Flow")
    row = next(line for line in flow.splitlines() if "scope=codebase` |" in line)
    assert row.endswith("| — | — |")


def test_rules_put_the_codebase_review_outside_the_ticket_flow() -> None:
    """Criterion 2: no ticket, no gate, no step comment, no branch, no commit."""
    flow = section(skill("rules"), "Flow")
    assert (
        "`craft:review scope=codebase` runs outside the ticket flow, when the owner "
        'says "Run craft:review scope=codebase".'
    ) in flow
    assert (
        "It has no ticket, no gate, and no step comment, and makes no branch and no "
        "commit. The rules below about tickets, gates, step comments, Steering, and "
        "git do not apply to it."
    ) in flow
    assert "but fixes nothing" in flow


# Criterion 3: the run's head is the latest commit of the base branch.


def test_run_checks_out_the_base_branch_and_records_the_head() -> None:
    """Criterion 3: fetch and check out the base branch; its commit is the head."""
    text = scope_step("Head.")
    assert "Fetch the base branch from `.claude/craft.md`" in text
    assert "check out its latest commit" in text
    assert "That commit is the run's head. Record it in the document." in text


def test_runs_row_records_the_head() -> None:
    """Criterion 3 and Decision 18b: each **Runs** row has the head."""
    assert "| Run | Date | Head | Metric report | Rule files |" in codebase_review()


# Criteria 4 to 7: the modules come from the script.


def test_codebase_scope_runs_the_module_script() -> None:
    """Criterion 4: the step prints the modules with `codebase_modules.py`."""
    text = scope_step("Modules.")
    assert "python3 <review>/scripts/codebase_modules.py --files" in text
    assert (RULES.parent / "review" / "scripts" / "codebase_modules.py").is_file()


# Criterion 8: one fresh reviewer per module, with the rule files and the report.


def test_one_reviewer_per_module_one_at_a_time() -> None:
    """Criterion 8: by default one reviewer reviews one module at a time."""
    text = scope_step("Cluster.")
    assert "one fresh reviewer reviews one module at a time" in text
    assert "one reviewer for one module is not a cluster" in text


def test_reviewer_gets_the_files_rule_files_and_report() -> None:
    """Criterion 8: module files, rule file paths, and the codebase form."""
    text = scope_step("Reviewer.")
    assert "on the `fresh reviewer` model from `models.md`" in text
    assert "the module's name and files" in text
    assert "the absolute path of `<rules>/engineering.md`" in text
    assert "of the module's profile when it has one" in text
    assert "of `docs/engineering.md` when it exists" in text
    assert "the path of `codebase-metrics.md`" in text


def test_verify_subagent_saves_the_codebase_form() -> None:
    """Decision 10: the verify subagent returns the codebase form at the head."""
    text = scope_step("Metric report.")
    assert "on the `verify` model" in text
    assert "returns the codebase form of the metric report" in text
    assert "Save it to `codebase-metrics.md` in the scratch directory." in text
    assert "`none yet`" in text
    assert "`Metric report: none — <reason>`" in text


# Criterion 9: a cluster only when the owner asks for one.


def test_cluster_is_asked_for_and_waits_for_the_owner() -> None:
    """Criterion 9: number, roles, why, token use; then stop."""
    text = scope_step("Cluster.")
    assert "When the owner's start message asks for more than one reviewer" in text
    assert "as **Non-negotiables** in `craft:bstack` says" in text
    for part in ("the number of agents", "their roles", "why they help", "token use"):
        assert part in text
    assert "Then stop until the owner answers." in text


def test_cluster_answer_sets_the_number_of_reviewers() -> None:
    """Criterion 9: approval runs up to that number; a decline runs one at a time."""
    text = scope_step("Cluster.")
    assert "After approval, review up to that number of modules at once." in text
    assert "After a decline, review one module at a time." in text


def test_bstack_names_the_codebase_review_exception() -> None:
    """Criterion 9: **In a craft step** of `craft:bstack` allows that one ask."""
    text = " ".join(section(skill("bstack"), "In a craft step").split())
    assert (
        "The codebase review, `craft:review scope=codebase`, runs outside the ticket "
        "flow, and the owner starts it. When the owner's start message asks for more "
        "than one reviewer at a time, ask for that cluster as **Non-negotiables** says."
    ) in text


# Criterion 10: a Technical part only.


def test_module_reviewer_writes_a_technical_part_only() -> None:
    """Criterion 10: labels `rule` and `lens`; no verdict, `spec`, or `lesson`."""
    text = codebase_review()
    assert "The module reviewer writes a Technical part only" in text
    assert "with the labels `rule` and `lens`" in text
    assert "no `spec` finding, no `lesson`, no verdict line" in text
    task = reviewer_task()
    assert "Write no verdict line, no `spec` finding, and no `lesson`." in task


def test_codebase_layout_lists_what_the_reviewer_read() -> None:
    """Criterion 10: rule files, duplicate search, metric line, and Files read."""
    layout = subsection(codebase_review(), "Codebase layout")
    assert "the rule files read, the duplicate search, the `Metric report:` line" in (
        layout
    )
    assert "or `Metric report: none` with the reason" in layout
    assert "**Files read**" in layout
    assert "It has no verdict line." in layout


def test_codebase_review_has_no_follow_up_and_no_blocking_lists() -> None:
    """Decision 15: one numbered list per module, nothing blocks."""
    text = codebase_review()
    assert "A codebase review has no follow-up review." in text
    assert "A codebase review blocks nothing." in text
    assert "with no **Blocking** and **Non-blocking** lists" in text


# Criterion 11 and Review focus 5: values over the threshold, not crossings.


def test_values_over_the_threshold_are_rule_findings() -> None:
    """Criterion 11 and Review focus 5: a value over its threshold, untouched."""
    text = item(codebase_review(), "Metric report.")
    assert "reports values over the threshold, not crossings" in text
    assert "is a `rule` finding, also when no PR touched it: it has no base value" in (
        text
    )
    assert "A value equal to the threshold is not over it." in text
    assert "`docs/engineering.md`, then the profile" in text


def test_metric_finding_names_value_and_threshold() -> None:
    """Criterion 11: the example finding has the value and the threshold."""
    text = item(codebase_review(), "Metric report.")
    assert (
        "`` 2. `rule` — `engineering.md` **Keep a function to one read**: "
        "`src/cli.py:parse_args` complexity 13, threshold 10 — <why> ``"
    ) in text
    assert "A function over both `complexity` and `crap` is one finding" in text


def test_metric_report_has_no_head_check_and_none_gives_no_finding() -> None:
    """Decision 10: the head is the run's head; `none` and `Not measured` are quiet."""
    text = item(codebase_review(), "Metric report.")
    assert "the review has no `Head:` check" in text
    assert "`Metric report: none` and a `Not measured` line give no finding." in text


# Criterion 12: an existing duplicate.


def test_existing_duplicate_is_one_finding_per_clone() -> None:
    """Criterion 12: against **Reuse before you write**; first place reports it."""
    text = item(codebase_review(), "Existing duplicate.")
    assert "`engineering.md` **Reuse before you write**" in text
    assert "It names both places, with file and line." in text
    assert "only the module that holds the clone's first place, in path order" in text
    assert (
        "A `duplication` value over its threshold and an existing duplicate on the "
        "same clone are one finding."
    ) in text
    assert "reports no finding for that clone" in text


def test_duplication_row_names_the_existing_duplicate() -> None:
    """Places: the `duplication` row names the rule for an existing duplicate."""
    row = table_row(SHARED.read_text(encoding="utf-8"), "`duplication`")
    assert (
        "**Reuse before you write.** for an existing duplicate that a codebase "
        "review finds."
    ) in row


# Criterion 13: rules at the head, no spec exceptions.


def test_clean_up_what_you_touch_gives_no_finding() -> None:
    """Criterion 13: the one rule about a change gives no finding."""
    text = item(codebase_review(), "Rules at the head.")
    assert (
        "`engineering.md` **Clean up what you touch** gives no finding in a codebase "
        "review"
    ) in text


@pytest.mark.parametrize(
    "rule",
    [
        "Leave no dead code",
        "Keep a file to one read",
        "Keep a function to one read",
        "Make the code pass, not the test",
        "Add dependencies on purpose",
    ],
)
def test_rules_worded_about_a_change_hold_at_the_head(rule: str) -> None:
    """Criterion 13: each named rule holds at the head too."""
    text = item(codebase_review(), "Rules at the head.")
    assert (
        "Each other rule gives a `rule` finding when the code at the head breaks"
        in (text)
    )
    assert f"**{rule}**" in text
    assert "hold at the head too" in text


def test_no_spec_exception_in_a_codebase_review() -> None:
    """Criterion 13 and Decision 14: no spec exception applies."""
    assert "A codebase review applies no spec exception" in item(
        codebase_review(), "No spec exceptions."
    )
    assert "no spec exception applies" in reviewer_task()


def test_rule_exception_holds_in_a_build_review_only() -> None:
    """Criterion 13 and Places: **Rule exception** in `craft:rules`."""
    text = item(skill("rules"), "Rule exception.")
    assert (
        "In a build review, a break of that rule is no finding. A codebase review "
        "applies no spec exception."
    ) in text


# Criterion 14: Watched lens feedback.


def test_codebase_review_does_not_read_watched_lens_feedback() -> None:
    """Criterion 14: no read, and no entries from its `lens` findings."""
    assert (
        "A codebase review does not read **Watched lens feedback**, and its `lens` "
        "findings add no entries to it."
    ) in scope()
    assert "Do not read the Linear document `Watched lens feedback`." in (
        reviewer_task()
    )
    assert "Its `lens` findings add no entries" in item(
        codebase_review(), "Watched lens feedback."
    )


# Criterion 15: the document.


def test_document_title_and_place() -> None:
    """Criterion 15 and a Paths row: the title, the date, and ` (2)`."""
    text = item(scope(), "New.")
    assert "create the document `Codebase review: <YYYY-MM-DD>`" in text
    assert "in the project's Linear project, with the run's start date in UTC" in text
    assert "When a document of that title exists, add ` (2)`, ` (3)`" in text


def test_new_document_has_every_module_not_reached() -> None:
    """Paths: a new document lists each module as `not reached`."""
    text = item(scope(), "New.")
    assert "Write `Status: running`, the first row of **Runs**, and **Modules**" in (
        text
    )
    assert "with the status `not reached`" in text


def test_document_layout() -> None:
    """Criterion 15: status, Runs, Modules, and one section per done module."""
    layout = after(codebase_review(), "The Linear document")
    assert "`Status: running`, or `Status: done`" in layout
    assert "| Module | Profile | Files | Lines | Status |" in layout
    assert "The status is `not reached`, `done`, or `gone`" in layout
    assert "one `## <module>` section per `done` module" in layout
    assert "its ticket key, `reused <key>`, or `canceled before: <key>`" in layout
    assert "**Dropped**" in layout


def test_runs_row_has_the_metric_line_and_rule_files() -> None:
    """Decision 18b: the metric line with `Head:` and `Not measured`, and the skips."""
    layout = after(codebase_review(), "The Linear document")
    assert (
        "its `Metric report:` line with the report's `Head:` and its `Not measured` "
        "lines, and the rule files it read, with their skips"
    ) in layout


# Criterion 16: progress per module.


def test_module_is_done_right_after_its_tickets() -> None:
    """Criterion 16 and Paths: section and `done` right after the tickets."""
    text = item(scope(), "Done.")
    assert "Right after the tickets, write the module's section" in text
    assert "Then set the module's status to `done`." in text
    assert "So a run that stops keeps what it did." in text


def test_document_is_done_when_no_module_is_left() -> None:
    """Criterion 16 and Paths: no module `not reached` sets the status `done`."""
    text = scope_step("End.")
    assert "When no module is `not reached`, set the document's status to `done`." in (
        text
    )


# Criterion 17 and Review focus 3: a later run continues the document.


def test_later_run_continues_a_document_with_modules_left() -> None:
    """Criterion 17 and Review focus 3: continue, with a new Runs row."""
    text = item(scope(), "Continue.")
    assert "When it has a module that is `not reached`, continue that document." in (
        text
    )
    assert "Add a row to **Runs**." in text
    assert "and read the newest" in item(scope(), "Document.")


def test_done_module_is_never_reviewed_again() -> None:
    """Criterion 17 and Review focus 3: a `done` module stays done."""
    text = item(scope(), "Continue.")
    assert "Its module list stays: its first run fixed it." in text
    assert "A `done` module is never reviewed again" in text
    assert "For each module that is `not reached`, in path order" in (
        scope_step("Review each module.")
    )


def test_continue_compares_the_module_list_with_the_script() -> None:
    """Paths and Criterion 17: the script, not the prose, says what a module holds."""
    text = item(scope(), "Continue.")
    assert "write its module names to `listed.txt` in the scratch directory" in text
    assert (
        "run `python3 <review>/scripts/codebase_modules.py --files --compare "
        "<scratch>/listed.txt` at the head"
    ) in text
    assert "The script decides which files each listed module holds" in text
    assert "such as `src/ (files)`" in text
    assert "for a part `F (files)`" not in text, "no second copy of the rule"


def test_module_without_files_becomes_gone() -> None:
    """Paths: a `not reached` module with no file at the head becomes `gone`."""
    text = item(scope(), "Continue.")
    assert "or as `gone` when it holds no file at the head" in text
    assert "Set each `not reached` module that it prints as `gone`" in text


def test_new_file_gets_a_new_module() -> None:
    """Paths: a file that no module holds goes into a new `not reached` module."""
    text = item(scope(), "Continue.")
    assert "each new module of the files that no listed module holds as `new`" in text
    assert "Add each `new` module with the status `not reached`." in text


def test_kept_module_is_reviewed_with_the_files_the_script_prints() -> None:
    """Criterion 17: a `kept` module's reviewer gets the files at the head."""
    text = item(scope(), "Continue.")
    assert (
        "A `not reached` module that is `kept` is reviewed with the files that the "
        "script prints for it."
    ) in text


# Criteria 18 and 19, and Review focus 4: tickets and dedupe.


def test_ticket_form() -> None:
    """Criterion 18: Backlog, project, title, description, and labels."""
    text = item(scope(), "Tickets.")
    assert "in **Backlog**, with no priority" in text
    assert "Its title is `Clean up <place>: <rule or smell>`" in text
    assert "the finding's first place in path order" in text
    assert (
        "Its description has the finding line, its label, every place with file and "
        "line, the why, the run's head, and a link to the document."
    ) in text
    assert "Its labels are `cleanup`, and also `lens` for a `lens` finding." in text
    assert "Create a label that the team does not have yet." in text


def test_only_findings_that_hold_get_tickets() -> None:
    """Criterion 18 and a Paths row: a finding that holds is filed or matched."""
    text = item(scope(), "Tickets.")
    assert "For each finding that holds, with only the places that hold" in text


def test_match_is_same_rule_and_shared_place() -> None:
    """Criterion 19: the same rule or smell, and a shared place."""
    text = item(scope(), "Tickets.")
    assert "a ticket with the label `cleanup` in the project's Linear project" in text
    assert "with the same rule or smell, that shares a place with the finding" in text
    assert "the same file, and the same function where both name one" in text


def test_open_match_gets_a_comment_and_no_ticket() -> None:
    """Criterion 19 and Review focus 4: an open match is reused."""
    text = item(scope(), "Tickets.")
    assert (
        "An open match gets the comment `🤖 codebase review: <document link>`, and no "
        "new ticket."
    ) in text


def test_canceled_match_gets_no_ticket() -> None:
    """Criterion 19 and Paths: a canceled match is listed, not refiled."""
    text = item(scope(), "Tickets.")
    assert "A canceled match gets no new ticket." in text
    assert "`canceled before: <key>`" in text


def test_done_match_does_not_count() -> None:
    """Criterion 19 and Paths: a done match gives a new ticket."""
    text = item(scope(), "Tickets.")
    assert "A done match does not count. With no other match, file a new ticket." in (
        text
    )


# Criterion 20: the end message.


def test_end_message() -> None:
    """Criterion 20 and Paths: link, modules done and left, tickets, another run."""
    text = scope_step("End.")
    assert "Send one chat message" in text
    assert "the document link" in text
    assert "the modules done and the modules left" in text
    assert "the tickets filed and reused" in text
    assert "With modules left, say that another" in text


# Criterion 22: the finding check before any ticket.


def test_finding_check_runs_before_the_tickets() -> None:
    """Criterion 22: one checker per module, with head, rule files, and report."""
    review = scope()
    assert review.index("**Finding check.**") < review.index("**Tickets.**")
    text = item(scope(), "Finding check.")
    assert "Start one fresh `finding checker`" in text
    assert "as `## Finding check` in `findings.md` says" in text
    assert "the module's findings, the run's head" in text
    assert "the absolute paths of the rule files" in text
    assert "the path of `codebase-metrics.md`" in text


def test_finding_check_answers_holds_or_dropped() -> None:
    """Criterion 22: reread each place at the head; `holds` or `dropped`."""
    text = item(finding_check(), "Check.")
    assert "rereads each place that the finding cites, at the head" in text
    assert "It answers `holds` or `dropped`, with a reason" in text
    assert "holds at those places only" in text
    assert "the checker does not measure" in text


def test_dropped_finding_gets_no_action() -> None:
    """Criterion 22 and Paths: a dropped finding is listed under **Dropped**."""
    text = item(finding_check(), "Result.")
    assert "The step acts only on a finding that holds" in text
    assert "with only the places that hold" in text
    assert "It lists each dropped finding under **Dropped**, with its reason." in text


def test_finding_check_names_its_inputs() -> None:
    """Decision 25: findings, head, rule files, and metric report."""
    text = item(finding_check(), "Inputs.")
    for part in ("The findings", "the head", "each rule file", "the metric report"):
        assert part in text


def test_finding_check_is_general() -> None:
    """Criterion 22: no word ties `## Finding check` to the codebase review."""
    text = finding_check()
    for word in CODEBASE_WORDS:
        assert word.lower() not in text.lower(), word


def test_findings_intro_limits_the_finding_check() -> None:
    """Criterion 22 and Places: the first paragraph of `findings.md`."""
    text = intro(findings())
    assert (
        "**Build review** below holds for the build review only, and **Codebase "
        "review** says how its Technical part runs over a whole repo. **Finding "
        "check** holds only where a step calls it: today, the codebase review."
    ) in text


# Criterion 23: the model row and the vote.


def test_models_has_a_finding_checker_row() -> None:
    """Criterion 23 and Places: `finding checker`, `craft:review`, `opus`."""
    models = (RULES / "models.md").read_text(encoding="utf-8")
    assert table_row(models, "finding checker") == (
        "| finding checker | `craft:review` | opus |"
    )


def test_verify_row_names_the_codebase_scope() -> None:
    """Places: the verify subagent also runs in the codebase review."""
    models = (RULES / "models.md").read_text(encoding="utf-8")
    assert table_row(models, "verify") == (
        "| verify | `craft:build`, `craft:review` (codebase scope) | sonnet |"
    )


def test_bstack_names_the_finding_checker() -> None:
    """Criterion 23 and Places: the finding checker is a single-purpose subagent."""
    text = " ".join(section(skill("bstack"), "In a craft step").split())
    assert (
        "(verify, app driver, CI polling, fresh reviewer, finding checker, replan "
        "check, audit judge) are not a cluster."
    ) in text


def test_several_checkers_vote_by_majority() -> None:
    """Criterion 23: in an owner's cluster, more than half must say `holds`."""
    text = item(finding_check(), "Vote.")
    assert "In a cluster that the owner asked for" in text
    assert "A finding then holds when more than half of them say `holds`" in text
    assert "keep the findings that more than half of them say hold" in item(
        scope(), "Finding check."
    )


# Places: the label severities and the metrics intro.


def test_label_severities_hold_for_the_build_review() -> None:
    """Places: the **Labels** table holds for the build review."""
    labels = subsection(build_review(), "Labels")
    assert (
        "The severities in this table hold for the build review. A codebase review "
        "blocks nothing, as **Codebase review** says."
    ) in labels


def test_metrics_intro_names_the_codebase_review() -> None:
    """Places: `## Metrics` of `engineering.md` names both reviews."""
    text = section(SHARED.read_text(encoding="utf-8"), "Metrics")
    assert (
        "The build review judges the change, and the codebase review reports each "
        "value over its threshold, as **Metric report** in `craft:rules` and "
        "**Codebase review** in `findings.md` say."
    ) in text


# Domain docs: the glossary.


@pytest.mark.parametrize(
    ("term", "meaning"),
    [
        ("Codebase review", "started by the owner, outside the ticket flow"),
        ("Codebase review", "continues a document with modules that are `not reached`"),
        ("Module", "a folder directly in the file's longest `Stacks` path"),
        ("Module", "splits one level down into its folders and its own files"),
        ("Finding check", "keeps only the findings that hold"),
        ("Cleanup ticket", "Backlog ticket with the label `cleanup`"),
        ("Technical part", "and the whole of a codebase review"),
        ("Rule exception", "A codebase review applies no spec exception."),
        ("Finding label", "The codebase review uses `rule` and `lens` only."),
        ("Finding label", "`rule` always blocks in a build review;"),
    ],
)
def test_glossary_entries(term: str, meaning: str) -> None:
    """Domain docs: each glossary entry of the spec."""
    assert meaning in glossary_row(term)


def test_glossary_has_no_duplicate_terms() -> None:
    """Domain docs: each new term has one row."""
    rows = re.findall(r"^\| ([^|]+?) \|", GLOSSARY.read_text("utf-8"), re.MULTILINE)
    assert len(rows) == len(set(rows))


# Criterion 21: the smoke case.

CASE = "codebase-review-flags-excess"
MAX_TURNS = 15
TIMEOUT_SECONDS = 600
REVIEW = """### Technical part

Rule files read: `engineering.md`. Duplicate search: none found.
Metric report: Head a1b2c3d.

**Findings**

1. `rule` — `engineering.md` **Keep a function to one read**: \
`src/billing/invoice.py:total_due` complexity 13, crap 13, threshold 10 and 12 — \
split it along its steps.

**Files read**
- `src/billing/invoice.py`: read in full."""


def test_smoke_case_runs_codebase_review_with_few_tools() -> None:
    """Criterion 21: only Read, Glob, Grep, and Skill, once, within limits."""
    meta = frontmatter(EVALS / CASE / "prompt.md")
    assert meta["allowed_tools"] == ["Read", "Glob", "Grep", "Skill"]
    assert meta["runs"] == 1
    assert meta["max_turns"] == MAX_TURNS
    assert meta["timeout_seconds"] == TIMEOUT_SECONDS


def test_smoke_case_prompt_holds_an_untouched_excess() -> None:
    """Criterion 21: the codebase form shows a function over its threshold."""
    prompt = (EVALS / CASE / "prompt.md").read_text(encoding="utf-8")
    assert prompt.splitlines()[6] == "Run craft:review scope=codebase."
    assert "| Metric | Where | Value |" in prompt
    assert "| complexity | src/billing/invoice.py:total_due | 13 |" in prompt
    assert "No PR touched `total_due`" in prompt
    assert "Linear, GitHub, Bash, and subagents are not reachable" in prompt


def test_smoke_case_checks_that_review_loads() -> None:
    """Criterion 21: a grader checks that `craft:review` is loaded."""
    meta = frontmatter(EVALS / CASE / "graders" / "loads-review.md")
    assert meta == {"type": "tool_used", "tool": "Skill", "input_match": "craft:review"}


def test_graders_pass_a_module_review_with_the_finding() -> None:
    """Criterion 21: a `rule` finding, no verdict line, no `lesson`."""
    for grader in ("flags-the-function", "no-verdict-line", "no-lesson"):
        assert grader_passes(CASE, grader, REVIEW), grader


def test_graders_fail_a_review_with_a_verdict_line() -> None:
    """Criterion 21: a verdict line fails the case."""
    review = f"{REVIEW}\n\nFAIL — 1 blocking, 0 non-blocking"
    assert not grader_passes(CASE, "no-verdict-line", review)
    assert not grader_passes(CASE, "no-verdict-line", "**PASS** — 0 blocking")


def test_graders_fail_a_review_with_a_lesson() -> None:
    """Criterion 21: a `lesson` finding fails the case."""
    review = f"{REVIEW}\n2. `lesson` (shared) — **Split long totals**: split. — from 1"
    assert not grader_passes(CASE, "no-lesson", review)


def test_graders_fail_a_review_without_the_finding() -> None:
    """Criterion 21: a review with no `rule` finding for the function fails."""
    assert not grader_passes(CASE, "flags-the-function", "No technical findings")
    mid_line = "Not 1. `rule` — **Keep a function to one read** for `total_due`."
    assert not grader_passes(CASE, "flags-the-function", mid_line)


def test_feature_map_names_the_smoke_case() -> None:
    """Criterion 21: the verify skill's feature map has the case."""
    verify = (ROOT / ".claude" / "skills" / "verify" / "SKILL.md").read_text("utf-8")
    row = table_row(section(verify, "Feature map"), f"`{CASE}`")
    assert "`craft:review scope=codebase`" in row
    assert "no verdict line, and no `lesson`" in row
