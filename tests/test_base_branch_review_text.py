# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-128: the build review reads the project rules from the base branch.

One test per sentence of the spec's **Places** table, in the skill text, the
glossary, the ADR, and the `verify` skill.
"""

from tests.skill_text import (
    ROOT,
    VERIFY_SKILL,
    build_review,
    findings,
    glossary_row,
    layout,
    reviewer_task,
    rules_bullet,
    section,
    skill,
    step,
    subsection,
)

ADR = (
    ROOT
    / "docs"
    / "adr"
    / "0016-the-build-review-reads-the-project-rules-from-the-base-branch.md"
)


def review_step() -> str:
    """Return the step **Review in a fresh agent.** of `craft:review`, task left out."""
    text = step(skill("review"), "Review in a fresh agent.")
    return "\n".join(
        line for line in text.splitlines() if not line.strip().startswith(">")
    )


def check_step() -> str:
    """Return the step **Check the findings.** of `craft:review`."""
    return step(skill("review"), "Check the findings.")


# Criterion 4: `craft:review` **Steps** and **Review in a fresh agent**.


def test_steps_define_review_and_scratch() -> None:
    """Criterion 4: `<review>` and `<scratch>` are defined, outside every repository."""
    steps = section(skill("review"), "Steps")
    assert (
        "In these steps, `<review>` is the base directory of this skill, and "
        "`<scratch>` is a folder outside every repository, such as one from "
        "`mktemp -d`." in steps
    )


def test_the_rule_files_are_the_base_branch_copies() -> None:
    """Criterion 4: the reviewer gets `docs/engineering.md` of the base branch."""
    assert (
        "The rule files are `<rules>/engineering.md`, each profile that `Stacks` "
        "names, and `docs/engineering.md` as the base branch holds it, as "
        "**Engineering rules** in `craft:rules` says." in review_step()
    )
    assert "in the PR branch checkout" not in review_step()


def test_the_step_runs_the_script_and_gives_its_paths() -> None:
    """Criterion 4: the step runs `base_rules.py`, never the PR branch copies."""
    assert (
        "First run `python3 <review>/scripts/base_rules.py <base branch> "
        "<scratch>/base`: it writes `docs/engineering.md` and `CLAUDE.md` of the "
        "latest commit of the base branch, and prints the path of each copy or its "
        "skip. Give the reviewer the paths it prints, also the path of the base copy "
        "of `CLAUDE.md`, and never the PR branch copies." in review_step()
    )


def test_a_script_failure_runs_it_once_more_then_stops() -> None:
    """Criterion 4, Review focus 5: two failures stop the review, with no fallback."""
    assert (
        "When the script fails, run it once more. When it fails again, post "
        "`🤖 review: failed — could not read the base branch rules: <reason>` on "
        "the ticket, tell the owner in chat, and stop. The ticket stays in "
        '**In Review**, and the owner\'s "review" loads `craft:review` again. Do '
        "not read the PR branch copies instead. This is not a failed attempt."
        in review_step()
    )


def test_the_skips_name_no_claude_md() -> None:
    """Criterion 4: `no CLAUDE.md` joins the other skips in the step comment."""
    assert (
        "Leave out a missing file, and name each skip in the step comment, as "
        "**Skips** in `craft:rules` says, and also `no CLAUDE.md` when the script "
        "prints it: the `🤖 Gate: merge` comment" in review_step()
    )


# Criterion 5: the reviewer task.


def test_the_task_checks_the_test_seam_rule_in_the_base_copy() -> None:
    """Criterion 5: the test seam rule comes from the base copy of `CLAUDE.md`."""
    task = reviewer_task()
    assert (
        "Check that the tests follow the test seam rule in the base copy of "
        "`CLAUDE.md` that you got:" in task
    )


def test_the_task_cites_the_in_claude_md_bullet_when_it_got_the_file() -> None:
    """Criterion 5: the citation follows the base copy that the reviewer got."""
    assert (
        "It cites the `## In CLAUDE.md` bullet of `docs/engineering.md` by its bold "
        "name when you got that file, and otherwise `CLAUDE.md` and the bold name of "
        "its line, such as `CLAUDE.md` **Test seams**." in reviewer_task()
    )


def test_the_task_reports_a_project_rule_change() -> None:
    """Criterion 5, Review focus 2: a rule change that the spec does not ask for."""
    assert (
        "The rule files you got are the base branch copies. If the PR changes the "
        "project rules, report each change that the spec does not ask for, as "
        "**Project rule change** in `findings.md` says." in reviewer_task()
    )


# Criterion 6: **Check the findings**.


def test_the_checker_gets_the_base_copy_of_claude_md() -> None:
    """Criterion 6: the checker reads the same base copies as the reviewer."""
    assert (
        "the absolute paths of the rule files that the reviewer got and of the base "
        "copy of `CLAUDE.md`," in check_step()
    )


# Criterion 7: `findings.md`.


def test_the_blocking_list_names_a_project_rule_change() -> None:
    """Criterion 7: the blocking list has the bullet, right after the metric bullet."""
    blocking = section(findings(), "Blocking and non-blocking findings")
    metric = "unless the spec has an exception for its rule: a `rule` finding;\n"
    assert (
        metric + "- in the build review only, a project rule change that the spec "
        "does not ask for: a `spec` finding, as **Project rule change** says;"
        in blocking
    )


def project_rule_change() -> str:
    """Return the bullet **Project rule change.** of `## Build review`."""
    return build_review().split("- **Project rule change.** ", 1)[1].split("\n", 1)[0]


def test_project_rule_change_follows_new_duplicate() -> None:
    """Criterion 7: the new bullet sits right after **New duplicate**."""
    text = build_review()
    duplicate = text.index("- **New duplicate.**")
    change = text.index("- **Project rule change.**")
    assert "\n- " not in text[duplicate:change].rstrip("\n")


def test_project_rule_change_says_the_review_reads_the_base_copies() -> None:
    """Criterion 7: the reviewer and the checker read the base branch copies."""
    assert project_rule_change().startswith(
        "The reviewer and the finding checker read `docs/engineering.md` and "
        "`CLAUDE.md` as the base branch holds them."
    )


def test_project_rule_change_says_what_counts() -> None:
    """Criterion 7: what a project rule change is."""
    assert (
        "A project rule change is a change to `docs/engineering.md`, also a new one, "
        "or to the text of a `CLAUDE.md` line that the base copy's `## In CLAUDE.md` "
        "lists, or, with no base `docs/engineering.md`, to the test seam line."
        in project_rule_change()
    )


def test_project_rule_change_not_asked_for_is_blocking() -> None:
    """Criterion 7, Review focus 1 and 2: what the spec asks for, and the finding."""
    assert (
        "Each one that the spec does not ask for in its **Scope**, **Places**, "
        "**Domain docs**, or a criterion is a blocking `spec` finding that names the "
        "file and the rule." in project_rule_change()
    )


def test_project_rule_change_is_read_from_the_pr_diff() -> None:
    """Criterion 7: a rule the base gained after the branch was cut is no change."""
    assert (
        "The reviewer reads each change from the PR diff, from the merge base to the "
        "head." in project_rule_change()
    )


def test_project_rule_change_lets_approved_lesson_bullets_pass() -> None:
    """Criterion 7, Review focus 4: approved lesson bullets get no finding."""
    assert (
        "A bullet that ends with `Source: lesson, <this PR's URL>` is no finding when "
        "it came in with an `Add the approved rules` commit, and the merge gate is "
        "approved as **The gate** in `craft:rules` says, by a `🤖 Approved: merge …` "
        'comment or an owner comment that says "approve", after a `🤖 Gate: merge` '
        "comment whose **Proposed rules** hold its bold name." in project_rule_change()
    )


def test_project_rule_change_lets_moved_links_pass() -> None:
    """Criterion 7, Review focus 3: a link that follows its moved line is no finding."""
    assert (
        "An `## In CLAUDE.md` link whose line number moves to the same unchanged line "
        "is no finding." in project_rule_change()
    )


def test_the_functional_part_checks_project_rule_changes() -> None:
    """Criterion 7: the **Functional part** bullet names project rule changes."""
    assert (
        "The **Functional part** checks the PR against its spec: the criteria, "
        "**Review focus**, the **Paths** rows, the **Places** rows, app evidence, "
        "the gallery, scope, project rule changes, and bugs." in build_review()
    )


def test_the_layout_names_project_rule_changes() -> None:
    """Criterion 7: **Layout** item 1 names project rule changes."""
    assert (
        "1. `### Functional part`: the criteria table, each **Review focus** line, "
        "each **Paths** row, each **Places** row, the app evidence, the gallery, the "
        "scope, project rule changes, and bugs." in layout()
    )


def test_the_rule_bullet_cites_by_the_base_copy() -> None:
    """Criterion 7: the `rule` bullet cites by the base copy that the reviewer got."""
    assert (
        "It cites the `## In CLAUDE.md` bullet of `docs/engineering.md` by its bold "
        "name when the reviewer got the base copy of that file, and otherwise "
        "`CLAUDE.md` and the bold name of the line that holds the rule, such as "
        "`CLAUDE.md` **Test seams**." in build_review()
    )


# Criterion 8: `craft:rules` **Read the rules.**


def test_read_the_rules_names_the_base_branch_copy() -> None:
    """Criterion 8: the reviewer gets `docs/engineering.md` of the base branch."""
    text = rules_bullet("Read the rules")
    assert (
        "`craft:review` gives the fresh reviewer the absolute path of each of these "
        "files, with `<rules>` written out as the base directory of `craft:rules`, "
        "because the subagent does not know `<rules>`, and with `docs/engineering.md` "
        "as the base branch holds it, as **Review in a fresh agent** in "
        "`craft:review` says." in text
    )


def test_read_the_rules_keeps_spec_subagents_on_written_out_paths() -> None:
    """Criterion 8: a subagent of `craft:spec` gets no base copies."""
    assert (
        "A subagent of `craft:spec` gets the absolute paths with `<rules>` written "
        "out in the same way." in rules_bullet("Read the rules")
    )


# Criterion 9: the glossary and ADR 0016.


def test_the_glossary_has_project_rule_change_after_project_rules() -> None:
    """Criterion 9: the new term follows **Project rules**."""
    lines = (ROOT / "GLOSSARY.md").read_text(encoding="utf-8").splitlines()
    after = lines[lines.index(glossary_row("Project rules")) + 1]
    assert after == glossary_row("Project rule change")
    assert (
        "A change in a PR to `docs/engineering.md`, or to the text of a `CLAUDE.md` "
        "line that the base copy's `## In CLAUDE.md` lists, or, when the base has no "
        "`docs/engineering.md`, to the test seam line. The build review reports one "
        "that the spec does not ask for as a blocking `spec` finding." in after
    )


def test_the_glossary_project_rules_are_read_from_the_base() -> None:
    """Criterion 9: **Project rules** says where the build review reads them."""
    assert (
        "The build review reads them as the base branch holds them (`docs/adr/0016`)."
        in glossary_row("Project rules")
    )


def test_the_glossary_functional_part_names_project_rule_changes() -> None:
    """Criterion 9: **Functional part** names project rule changes."""
    assert "the gallery, scope, project rule changes, and bugs." in glossary_row(
        "Functional part"
    )


def test_adr_0016_records_the_choice() -> None:
    """Criterion 9: ADR 0016 holds the decision, its reason, and the rejected option."""
    text = ADR.read_text(encoding="utf-8")
    assert text.startswith(
        "# The build review reads the project rules from the base branch\n"
    )
    for phrase in (
        (
            "read `docs/engineering.md` and `CLAUDE.md` as the latest commit of the "
            "base branch holds them, not as the PR branch holds them."
        ),
        (
            "unless its spec asks for the change or the owner approved the rule at "
            "this PR's merge gate."
        ),
        "A reviewer that read the PR branch copy would then pass the code.",
        "This narrows `docs/adr/0011`",
        "We chose the base branch over the merge base",
        "We rejected reading the PR branch copy and flagging only the change",
        "its new rules hold from the next PR on.",
    ):
        assert phrase in " ".join(text.split()), phrase


# Criterion 10: the `verify` **Case format**.


def test_the_case_format_states_the_base_branch_rules() -> None:
    """Criterion 10: a reviewer case prompt states the rules as the base holds them."""
    text = (ROOT / VERIFY_SKILL).read_text(encoding="utf-8")
    assert (
        "It states the rule files, with `docs/engineering.md` and the test seam rule "
        "as the base branch holds them, because a case cannot run the "
        "`base_rules.py` script." in subsection(text, "Case format")
    )
