# Copyright (C) 2026 Theo van Oostrum
"""A ticket gets 5 failed attempts before craft moves it to Needs human."""

from pathlib import Path

import pytest

from tests.skill_text import SKILLS, skill


@pytest.mark.parametrize("name", ["review", "plan"])
def test_steps_escalate_after_five_failed_attempts(name: str) -> None:
    """The steps with an Escalation line stop after 5 failed attempts."""
    assert "After 5 failed attempts" in skill(name)


@pytest.mark.parametrize(
    "path", sorted(SKILLS.rglob("*.md")), ids=lambda p: str(p.relative_to(SKILLS))
)
def test_no_skill_keeps_the_old_limit(path: Path) -> None:
    """No skill file still stops after 3 failed attempts."""
    text = path.read_text(encoding="utf-8")
    for phrase in ("3 failed attempts", "third FAIL", "third failure"):
        assert phrase not in text
