# Copyright (C) 2026 Theo van Oostrum
"""Craft has its own project rules in `docs/engineering.md`, and `Stacks` is `none`."""

import re

from tests.skill_text import ROOT, section, table_row

PROJECT_RULES = ROOT / "docs" / "engineering.md"
CRAFT_CONFIG = ROOT / ".claude" / "craft.md"
CLAUDE_MD = ROOT / "CLAUDE.md"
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
        "Share test helpers in `tests/skill_text.py`.",
    ],
}
RULE_COUNT = 13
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
BULLET = re.compile(r"^- \*\*(?P<name>.+?)\*\* ", re.MULTILINE)
LINK = re.compile(r"\(\.\./CLAUDE\.md\?plain=1#L(?P<line>\d+)\)")
BOLD = re.compile(r"\*\*.+?\*\*")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# A sentence this short, such as "All must pass.", is a phrase, not a copy.
MIN_COPY_WORDS = 4


def project_rules() -> str:
    """Return the text of craft's `docs/engineering.md`."""
    return PROJECT_RULES.read_text(encoding="utf-8")


def rule_bullets(heading: str) -> list[str]:
    """Return the rule bullets of the `## <heading>` section, one string each."""
    body = section(project_rules(), heading)
    return [f"- {chunk.strip()}" for chunk in body.split("\n- ")[1:]]


def claude_lines() -> list[str]:
    """Return the lines of `CLAUDE.md`, so that line n is at index n - 1."""
    return CLAUDE_MD.read_text(encoding="utf-8").splitlines()


# Criterion 1: `Stacks` is `none`.


def test_craft_config_names_no_stack() -> None:
    """Craft has no stack profile, so `Stacks` is `none`."""
    assert table_row(CRAFT_CONFIG.read_text(encoding="utf-8"), "Stacks") == (
        "| Stacks | none |"
    )


def test_craft_config_keeps_the_required_checks() -> None:
    """The metric report adds no required check (`docs/adr/0012`)."""
    row = table_row(CRAFT_CONFIG.read_text(encoding="utf-8"), "Required CI checks")
    assert row == "| Required CI checks | `checks`, `evals` |"


# Criterion 2: the format of `docs/engineering.md`.


def test_project_rules_start_with_the_title_and_the_layer_order() -> None:
    """The title comes first, then the line that puts the project rules first."""
    lines = [line for line in project_rules().splitlines() if line]
    assert lines[0] == "# Engineering rules"
    assert "project rules win over the profile and the shared rules" in lines[1]


def test_project_rules_have_the_sections_in_order() -> None:
    """The three rule sections come in order, and `## In CLAUDE.md` is last."""
    headings = re.findall(r"^## (.+)$", project_rules(), re.MULTILINE)
    assert headings == [*RULE_SECTIONS, "In CLAUDE.md"]


def test_project_rules_hold_the_thirteen_rules() -> None:
    """Each section holds its rules, each a bullet that starts with its bold name."""
    for heading, names in RULE_SECTIONS.items():
        bullets = rule_bullets(heading)
        found = [m.group("name") for b in bullets if (m := BULLET.match(b))]
        assert found == names, heading
    assert sum(len(names) for names in RULE_SECTIONS.values()) == RULE_COUNT


def test_each_rule_ends_with_its_source() -> None:
    """Each rule bullet ends with a `Source:` part."""
    for heading in RULE_SECTIONS:
        for bullet in rule_bullets(heading):
            assert "Source: " in bullet, bullet
            assert bullet.endswith("."), bullet


def test_project_rules_replace_no_rule_and_set_no_threshold() -> None:
    """No rule overrides a shared rule, and craft keeps the shared thresholds."""
    text = project_rules()
    assert "Replaces:" not in text
    assert "## Metrics" not in text


# Criterion 3: each source exists.


def test_each_source_path_exists() -> None:
    """Each path in a `Source:` part is a file of the repo, ADRs by full name."""
    for heading in RULE_SECTIONS:
        for bullet in rule_bullets(heading):
            sources = bullet.split("Source: ", 1)[1]
            paths = re.findall(r"`([^`]+)`", sources)
            assert paths, bullet
            for path in paths:
                assert (ROOT / path).is_file(), path


# Criterion 4: `## In CLAUDE.md` links the lines and copies none of them.


def test_in_claude_md_links_each_rule_line() -> None:
    """Each bullet links its line of `CLAUDE.md`, and that line holds the rule."""
    bullets = rule_bullets("In CLAUDE.md")
    names = [m.group("name") for b in bullets if (m := BULLET.match(b))]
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
