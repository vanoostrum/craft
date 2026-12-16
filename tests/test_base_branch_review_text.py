# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-128: the build review reads the project rules from the base branch.

One test per sentence of the spec's **Places** table, in the skill text, the
glossary, the ADR, and the `verify` skill. A sentence that an older test
already checks gets its new clause in that test instead: the skips sentence in
`test_engineering_rules.py`, the test seam sentences of the reviewer task in
`test_build_review_parts.py`, the checker inputs in
`test_build_finding_check.py`, and the **Functional part**, **Layout**, and
glossary **Functional part** in `test_review_convergence.py`. The `## Build
review` tests, **Project rule change** and the blocking list, are in
`test_build_review_parts.py`.
"""

from tests.skill_text import (
    ROOT,
    VERIFY_SKILL,
    before_task,
    glossary_row,
    numbered_step,
    rules_bullet,
    section,
    skill,
    subsection,
)


def review_step() -> str:
    """Return the step **Review in a fresh agent.** of `craft:review`, task left out."""
    return before_task(numbered_step(skill("review"), "Review in a fresh agent."))


def copy_step() -> str:
    """Return the step **Copy the base rules.** of `craft:review`."""
    return numbered_step(skill("review"), "Copy the base rules.")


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
        "Run `python3 <review>/scripts/base_rules.py <base branch> <scratch>/base`. "
        "It writes `docs/engineering.md` and `CLAUDE.md` of the latest commit of the "
        "base branch, and prints the path of each copy or its skip." in copy_step()
    )
    assert (
        "Give the reviewer the paths that **Copy the base rules** printed, also the "
        "path of the base copy of `CLAUDE.md`, and never the PR branch copies."
        in review_step()
    )


# Criterion 5: the reviewer task.


# Criterion 8: `craft:rules` **Read the rules.**


def test_read_the_rules_names_the_base_branch_copy() -> None:
    """Criterion 8: the reviewer gets `docs/engineering.md` of the base branch."""
    text = rules_bullet("Read the rules")
    assert (
        "`craft:review` gives the fresh reviewer the absolute path of each of these "
        "files, with `<rules>` written out as the base directory of `craft:rules`, "
        "because the subagent does not know `<rules>`, and with `docs/engineering.md` "
        "as the base branch holds it, as **Copy the base rules** in "
        "`craft:review` says." in text
    )


def test_read_the_rules_keeps_spec_subagents_on_written_out_paths() -> None:
    """Criterion 8: a subagent of `craft:spec` gets no base copies."""
    assert (
        "A subagent of `craft:spec` gets the absolute paths with `<rules>` written "
        "out in the same way." in rules_bullet("Read the rules")
    )


# Criterion 9: the glossary and ADR 0016.


def test_the_glossary_project_rules_are_read_from_the_base() -> None:
    """Criterion 9: **Project rules** says where the build review reads them."""
    assert (
        "The build review reads them as the base branch holds them (`docs/adr/0016`)."
        in glossary_row("Project rules")
    )


# Criterion 10: the `verify` **Case format**.


def test_the_case_format_states_the_base_branch_rules() -> None:
    """Criterion 10: a reviewer case prompt states the rules as the base holds them."""
    text = (ROOT / VERIFY_SKILL).read_text(encoding="utf-8")
    assert (
        "It states the rule files, with `docs/engineering.md` and the test seam rule "
        "as the base branch holds them, because a case cannot run the "
        "`base_rules.py` script." in subsection(text, "Case format")
    )


def test_a_one_shot_script_failure_moves_the_ticket_to_needs_human() -> None:
    """Merge gate feedback 1: a one-shot run goes on after two script failures."""
    assert (
        "For `mode=one-shot`, move the ticket to **Needs human** instead, send the "
        "Needs human notice from `craft:next` in place of the chat message, and run "
        "`craft:next`." in copy_step()
    )
