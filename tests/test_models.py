# Copyright (C) 2026 Theo van Oostrum
"""The craft step skills run on the models that `models.md` lists."""

import re
from pathlib import Path

import pytest

from tests.skill_text import (
    before_steps,
    numbered_step,
    section,
    skill,
    table,
    table_row,
)

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "craft" / "skills"
MODELS = SKILLS / "rules" / "models.md"
STEP_ROW = re.compile(r"^\| [^|]+ \| `craft:([a-z]+)` \| ([a-z-]+) \|$", re.MULTILINE)
MODEL_HEADER = re.compile(
    r"\A---\n.*?^model: ([a-z-]+)$.*?^---$", re.DOTALL | re.MULTILINE
)


def step_models() -> dict[str, str]:
    """Return the model per craft step skill from the models table."""
    text = MODELS.read_text(encoding="utf-8")
    steps = text.split("## Steps", 1)[1].split("\n## ", 1)[0]
    return dict(STEP_ROW.findall(steps))


def test_every_step_is_in_the_table() -> None:
    """Each skill with a `model:` header is a step with a row in the models table."""
    skills = {
        path.parent.name
        for path in SKILLS.glob("*/SKILL.md")
        if MODEL_HEADER.search(path.read_text(encoding="utf-8"))
    }
    assert set(step_models()) == skills


@pytest.mark.parametrize(("skill", "model"), sorted(step_models().items()))
def test_step_header_matches_the_table(skill: str, model: str) -> None:
    """The skill's `model:` header is the model the table names."""
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    header = MODEL_HEADER.search(text)
    assert header is not None, f"{skill} has no model: header"
    assert header.group(1) == model


# A subagent model that skill text names (CRAFT-301).
NAMED_MODEL = re.compile(
    r"the `([^`]+)` model from `models\.md`|`([^`]+)` on its model from `models\.md`"
)
BRAINSTORM_SUBAGENTS = (
    "Start every subagent of this step on the `brainstorm subagent` model from"
    " `models.md`, and name that model when you start it."
)


def subagent_rows() -> list[dict[str, str]]:
    """Return the rows of the Subagents table of `models.md`."""
    return table(section(MODELS.read_text(encoding="utf-8"), "Subagents"))


def named_models(text: str) -> set[str]:
    """Return the subagent models that `text` names."""
    return {a or b for a, b in NAMED_MODEL.findall(text)}


def test_brainstorm_runs_on_fable() -> None:
    """The brainstorm step runs on Fable."""
    assert step_models()["brainstorm"] == "fable"


def test_brainstorm_subagents_run_on_the_step_model() -> None:
    """Each subagent that the brainstorm starts runs on the brainstorm's model."""
    started = [r for r in subagent_rows() if "`craft:brainstorm`" in r["Started by"]]
    assert [r["Subagent"] for r in started] == ["brainstorm subagent"]
    assert {r["Model"] for r in started} == {step_models()["brainstorm"]}
    names = named_models(skill("brainstorm"))
    assert names <= {r["Subagent"] for r in started}


@pytest.mark.parametrize(
    "path", sorted(SKILLS.rglob("*.md")), ids=lambda p: str(p.relative_to(SKILLS))
)
def test_named_subagent_models_have_a_row(path: Path) -> None:
    """Each subagent model that skill text names has a row in the Subagents table."""
    rows = {r["Subagent"] for r in subagent_rows()}
    assert named_models(path.read_text(encoding="utf-8")) <= rows


def test_setup_keeps_the_brief_reviewer_on_opus() -> None:
    """The setup builder check runs on the `brief reviewer` model, on opus."""
    models = MODELS.read_text(encoding="utf-8")
    assert (
        table_row(models, "brief reviewer")
        == "| brief reviewer | `craft:setup` | opus |"
    )
    check = numbered_step(skill("setup"), "Builder check.")
    assert "the `brief reviewer` model from `models.md`" in check


def test_brainstorm_names_its_subagent_model() -> None:
    """The brainstorm starts every subagent, the builder check too, on its model."""
    text = skill("brainstorm")
    assert BRAINSTORM_SUBAGENTS in before_steps(text)
    check = numbered_step(text, "Builder check.")
    assert "the `brainstorm subagent` model from `models.md`" in check
