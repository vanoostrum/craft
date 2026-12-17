# Copyright (C) 2026 Theo van Oostrum
"""The craft step skills run on the models that `models.md` lists."""

import re

import pytest

from tests.helpers import SKILLS, section
from tests.skill_text import models, skill

STEP_ROW = re.compile(r"^\| [^|]+ \| `craft:([a-z]+)` \| ([a-z-]+) \|$", re.MULTILINE)
MODEL_HEADER = re.compile(
    r"\A---\n.*?^model: ([a-z-]+)$.*?^---$", re.DOTALL | re.MULTILINE
)


def step_models() -> dict[str, str]:
    """Return the model per craft step skill from the models table."""
    return dict(STEP_ROW.findall(section(models(), "Steps")))


def test_every_step_is_in_the_table() -> None:
    """Each skill with a `model:` header is a step with a row in the models table."""
    names = (path.parent.name for path in SKILLS.glob("*/SKILL.md"))
    skills = {name for name in names if MODEL_HEADER.search(skill(name))}
    assert set(step_models()) == skills


@pytest.mark.parametrize(("name", "model"), sorted(step_models().items()))
def test_step_header_matches_the_table(name: str, model: str) -> None:
    """The skill's `model:` header is the model the table names."""
    header = MODEL_HEADER.search(skill(name))
    assert header is not None, f"{name} has no model: header"
    assert header.group(1) == model
