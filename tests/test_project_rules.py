# Copyright (C) 2026 Theo van Oostrum
"""Craft has its own project rules in `docs/engineering.md`, and `Stacks` is `none`."""

import ast
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.skill_text import (
    CLAUDE_MD,
    CRAFT_CONFIG,
    ROOT,
    RULE_NAME,
    adr,
    section,
    table_row,
)

PROJECT_RULES = ROOT / "docs" / "engineering.md"
RULE_SECTIONS = {
    "Skill text": [
        "One word for a concept.",
        "One instruction per sentence.",
        "Keep fixed formats.",
        "Load files explicitly.",
        "Never route around a refusal.",
        "Script what needs no judgement.",
    ],
    "Public repo": [
        "Only craft's own text in the repo.",
        "Version each rubric change.",
    ],
    "Hooks, scripts, and CI": [
        "Test a hook as Claude Code runs it.",
        "Fix the lint, do not ignore it.",
        "No extra tokens.",
        "Keep smoke cases in the repo and in budget.",
        "Share test helpers in the helper modules.",
    ],
}
# A rule from an approved lesson, as `craft:merge` writes it (CRAFT-109).
LESSON_SOURCE = re.compile(
    r"Source: lesson, https://github\.com/[\w.-]+/[\w.-]+/pull/\d+$"
)
LESSON_RULE = (
    "- **Name the owner of each check.** Each check says which step runs it. "
    "Source: lesson, https://github.com/vanoostrum/craft/pull/70"
)
# Each `## In CLAUDE.md` bullet, with a phrase that its `CLAUDE.md` line holds.
CLAUDE_RULES = {
    "Use uv.": "managed with **uv**",
    "All checks pass.": "All must pass.",
    "Run the checks with the skills.": "Run the checks with the `project-verify` skill",
    "Tests first.": "Write tests first.",
    "Test seams.": "**Test seams.**",
    "PRs target dev.": "PRs target `dev`",
    "Unknown skills.": "**Unknown skills.**",
    "Every change through craft.": "Every code change goes through craft.",
}
# A test file's module name: a test file never imports from another one.
TEST_MODULE = re.compile(r"tests\.test_\w+")
LINK = re.compile(r"\(\.\./CLAUDE\.md\?plain=1#L(?P<line>\d+)\)")
BOLD = re.compile(r"\*\*.+?\*\*")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# A sentence this short, such as "All must pass.", is a phrase, not a copy.
MIN_COPY_WORDS = 4


def project_rules() -> str:
    """Return the text of craft's `docs/engineering.md`."""
    return PROJECT_RULES.read_text(encoding="utf-8")


def with_lessons() -> str:
    """Return craft's rules after `craft:merge` wrote two approved lessons.

    One lesson goes into a topic section, and one into a new `## Lessons`
    section before `## In CLAUDE.md`, as the `docs/engineering.md` format in
    `craft:rules` says.
    """
    text = project_rules().replace(
        "\n\n## Public repo\n", f"\n{LESSON_RULE}\n\n## Public repo\n", 1
    )
    lessons = LESSON_RULE.replace("Name the owner", "Name the reader")
    return text.replace(
        "\n## In CLAUDE.md\n", f"\n## Lessons\n\n{lessons}\n\n## In CLAUDE.md\n", 1
    )


# Each check below runs on craft's rules as they are, and with approved lessons.
TEXTS = pytest.mark.parametrize(
    "rules", [project_rules, with_lessons], ids=["as-is", "with-lessons"]
)


def headings(text: str) -> list[str]:
    """Return the `##` headings of `text`, in order."""
    return [m.group(1) for m in re.finditer(r"^## (.+)$", text, re.MULTILINE)]


def rule_bullets(text: str, heading: str) -> list[str]:
    """Return the rule bullets of the `## <heading>` section, one string each."""
    body = section(text, heading)
    return [f"- {chunk.strip()}" for chunk in body.split("\n- ")[1:]]


def all_rule_bullets(text: str) -> list[str]:
    """Return the rule bullets of every section but `## In CLAUDE.md`."""
    return [
        bullet
        for heading in headings(text)
        if heading != "In CLAUDE.md"
        for bullet in rule_bullets(text, heading)
    ]


def claude_lines() -> list[str]:
    """Return the lines of `CLAUDE.md`, so that line n is at index n - 1."""
    return CLAUDE_MD.read_text(encoding="utf-8").splitlines()


# Criterion 1: `Stacks` is `none`.


def test_craft_config_names_no_stack() -> None:
    """Craft has no stack profile, so `Stacks` is `none`."""
    assert table_row(CRAFT_CONFIG.read_text(encoding="utf-8"), "Stacks") == (
        "| Stacks | none |"
    )


# Criterion 2: the format of `docs/engineering.md`.


def test_project_rules_start_with_the_title_and_the_layer_order() -> None:
    """The title comes first, then the line that puts the project rules first."""
    lines = [line for line in project_rules().splitlines() if line]
    assert lines[0] == "# Engineering rules"
    assert "project rules win over the profile and the shared rules" in lines[1]


@TEXTS
def test_project_rules_have_the_sections_in_order(rules: Callable[[], str]) -> None:
    """The rule sections come in order, then `## Lessons` if any, then CLAUDE.md."""
    found = headings(rules())
    assert found in (
        [*RULE_SECTIONS, "In CLAUDE.md"],
        [*RULE_SECTIONS, "Lessons", "In CLAUDE.md"],
    )


@TEXTS
def test_project_rules_hold_their_rules(rules: Callable[[], str]) -> None:
    """Each section holds its rules in order; an approved lesson may join them."""
    text = rules()
    for heading, names in RULE_SECTIONS.items():
        found = [
            m.group(1) for b in rule_bullets(text, heading) if (m := RULE_NAME.match(b))
        ]
        assert [name for name in found if name in names] == names, heading


@TEXTS
def test_each_rule_ends_with_its_source(rules: Callable[[], str]) -> None:
    """Each rule bullet ends with a `Source:` part: a sentence, or a lesson's PR."""
    for bullet in all_rule_bullets(rules()):
        assert "Source: " in bullet, bullet
        assert bullet.endswith(".") or LESSON_SOURCE.search(bullet), bullet


@TEXTS
def test_project_rules_replace_no_rule_and_set_no_threshold(
    rules: Callable[[], str],
) -> None:
    """No rule overrides a shared rule, and craft keeps the shared thresholds."""
    text = rules()
    assert "Replaces:" not in text
    assert "## Metrics" not in text


# Criterion 3: each source exists.


@TEXTS
def test_each_source_path_exists(rules: Callable[[], str]) -> None:
    """Each path in a `Source:` part is a file of the repo; a lesson cites its PR."""
    for bullet in all_rule_bullets(rules()):
        if LESSON_SOURCE.search(bullet):
            continue
        sources = bullet.split("Source: ", 1)[1]
        paths = re.findall(r"`([^`]+)`", sources)
        assert paths, bullet
        for path in paths:
            assert (ROOT / path).is_file(), path


def test_with_lessons_adds_a_rule_and_a_lessons_section() -> None:
    """The second text really holds a lesson rule in a topic and in `## Lessons`."""
    text = with_lessons()
    assert LESSON_RULE in section(text, "Skill text")
    assert "Name the reader" in section(text, "Lessons")


# Criterion 4: `## In CLAUDE.md` links the lines and copies none of them.


def test_in_claude_md_links_each_rule_line() -> None:
    """Each bullet links its line of `CLAUDE.md`, and that line holds the rule."""
    bullets = rule_bullets(project_rules(), "In CLAUDE.md")
    names = [m.group(1) for b in bullets if (m := RULE_NAME.match(b))]
    assert names == list(CLAUDE_RULES)
    lines = claude_lines()
    for bullet, phrase in zip(bullets, CLAUDE_RULES.values(), strict=True):
        link = LINK.search(bullet)
        assert link, bullet
        assert phrase in lines[int(link.group("line")) - 1], bullet


def test_project_rules_copy_no_sentence_of_claude_md() -> None:
    """Outside the bold names, no sentence of `CLAUDE.md` is in the rules."""
    rules = BOLD.sub("", project_rules())
    for line in claude_lines():
        for sentence in SENTENCE_END.split(BOLD.sub("", line).strip(" -")):
            if len(sentence.split()) >= MIN_COPY_WORDS:
                assert sentence not in rules, sentence


@pytest.mark.parametrize(
    ("name", "title", "pointer"),
    [
        (
            "0001",
            "# The eval smoke suite is the app driver, and `evals` is a required check",
            (
                "Changed by `docs/adr/0014`: the `evals` job is off, and the `verify` "
                "skill runs the smoke suite locally. The suite stays the app driver."
            ),
        ),
        (
            "0011",
            "# Engineering rules in three layers, loaded by each step",
            (
                "Narrowed by `docs/adr/0016`: for a PR that changes the project "
                "rules, the review reads the base branch copy of `docs/engineering.md`."
            ),
        ),
    ],
)
def test_a_changed_adr_points_to_the_adr_that_changed_it(
    name: str, title: str, pointer: str
) -> None:
    """The line after the unchanged title names the ADR that changed the decision."""
    lines = adr(name).splitlines()
    assert lines[0] == title
    assert lines[2] == pointer


def test_smoke_case_rule_states_the_budget() -> None:
    """The smoke-case rule states the limits of a case, and no cap on local runs."""
    name = "- **Keep smoke cases in the repo and in budget.**"
    bullets = rule_bullets(project_rules(), "Hooks, scripts, and CI")
    rule = next(b for b in bullets if b.startswith(name))
    for sentence in (
        "A smoke case does not reach Linear or GitHub.",
        "Each smoke case sets `runs: 1`, a low `max_turns`, and a `timeout_seconds`.",
        "Local runs have no cost cap.",
        "The `evals` job ran the suite within `--max-cost-usd 1`.",
        "The cap comes back with the job.",
    ):
        assert sentence in rule
    assert rule.endswith(
        "Source: `docs/adr/0001-eval-smoke-suite-is-the-app-driver.md`, "
        "`docs/adr/0014-evals-job-is-off.md`."
    )


def imported_test_modules(path: Path) -> list[str]:
    """Return each test module that the Python file at `path` imports from."""
    modules = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.append(node.module)
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
    return [name for name in modules if TEST_MODULE.fullmatch(name)]


def test_no_test_file_imports_another_test_file() -> None:
    """Shared helpers live in the helper modules, never in a test file."""
    found = {
        path.name: imports
        for path in sorted((ROOT / "tests").rglob("*.py"))
        if (imports := imported_test_modules(path))
    }
    assert found == {}
