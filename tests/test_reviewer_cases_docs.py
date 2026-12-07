# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-126 criterion 10: the glossary, ADR 0015, the rule, and the docs."""

from tests.skill_text import GLOSSARY, ROOT, bullet, glossary_row, section

ADR = ROOT / "docs" / "adr" / "0015-reviewer-cases-run-before-a-release.md"
TERMS = (
    "Reviewer set",
    "Reviewer case",
    "Escape case",
    "Clean case",
    "Reviewer case ticket",
)


def test_the_glossary_has_the_reviewer_set_terms_after_feature_map() -> None:
    """The five new rows follow **Feature map**, in order."""
    lines = GLOSSARY.read_text(encoding="utf-8").splitlines()
    start = lines.index(glossary_row("Feature map")) + 1
    assert [line.split(" | ", 1)[0][2:] for line in lines[start : start + 5]] == list(
        TERMS
    )
    assert "The CI job `reviewer-cases` runs them before a release" in glossary_row(
        "Reviewer set"
    )
    assert "scored on the posted review" in glossary_row("Reviewer case")
    assert "It passes when the posted review fails and names the bug." in (
        glossary_row("Escape case")
    )
    assert "passes with 0 blocking findings" in glossary_row("Clean case")
    assert (
        "titled `Add a reviewer case for <ticket> (<repo>#<n>)` or `(<gate> gate)`"
    ) in glossary_row("Reviewer case ticket")


def test_adr_0015_records_when_reviewer_cases_run() -> None:
    """The ADR says when the set runs, what it scores, and what a regression does."""
    text = ADR.read_text(encoding="utf-8")
    assert text.startswith("# Reviewer cases run before a release\n")
    for phrase in (
        "runs the whole set on the `dev` to `main` PR of a release",
        "It is not a required check: the release thread reads its result.",
        "ADR 0014 turned `evals` off",
        "the **Review** step model",
        (
            "a change to the `fresh reviewer` or `finding checker` model alone is "
            "not scored"
        ),
        'until the owner says "release anyway"',
        "A case that misses runs once more first",
        "capped at $3",
        "the set starts empty",
        "(`docs/adr/0009`)",
    ):
        assert phrase in text, phrase


def test_the_project_rules_keep_reviewer_cases_in_the_repo() -> None:
    """The new rule comes right after the rule on smoke cases."""
    text = (ROOT / "docs" / "engineering.md").read_text(encoding="utf-8")
    hooks = section(text, "Hooks, scripts, and CI")
    assert hooks.index("**Keep smoke cases in the repo and in budget.**") < (
        hooks.index("**Keep reviewer cases in the repo.**")
    )
    rule = bullet(hooks, "Keep reviewer cases in the repo.")
    assert "does not reach Linear or GitHub" in rule
    assert "holds only synthetic code or craft's own text" in rule
    assert "uses only free graders" in rule
    assert "Source: `docs/adr/0015-reviewer-cases-run-before-a-release.md`." in rule


def test_claude_md_names_the_reviewer_set_and_its_job() -> None:
    """The project table has the folder row and the new CI row."""
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert (
        "| `plugins/craft/reviewer-evals/` | The reviewer set: `claude plugin eval` "
        "cases that score `craft:review`. The CI job `reviewer-cases` runs them "
        "before a release (`docs/adr/0015`). |"
    ) in text
    assert (
        "| `.github/workflows/ci.yml` | CI: the `checks` job, the `reviewer-cases` "
        "job for the reviewer set (`docs/adr/0015`), and the `evals` job for the "
        "smoke suite, which is off (`docs/adr/0014`). |"
    ) in text


def test_readme_names_the_reviewer_cases_wait_and_the_verify_skill() -> None:
    """Release step 3 and the **Development** line on the `verify` skill."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    release = section(text, "Release")
    step_3 = release.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
    assert (
        "The thread waits for the `reviewer-cases` job on that PR before it turns on "
        "auto-merge. A case that passed at the last scored release and misses now "
        'stops the release until the owner says "release anyway" (`docs/adr/0015`).'
    ) in step_3
    assert (
        "Prove a change in a real session with the `verify` skill. It runs the smoke "
        "suite in `plugins/craft/evals/`, says how to add and run a reviewer case in "
        "`plugins/craft/reviewer-evals/`, and says how to try a step by hand."
    ) in section(text, "Development")
