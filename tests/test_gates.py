# Copyright (C) 2026 Theo van Oostrum
"""A 👍 on the gate message in chat approves a gate."""

import pytest

from tests.skill_text import rules_bullet, skill

GATE_STEPS = ["plan", "spec", "review"]


def test_gate_rule_accepts_a_thumbs_up() -> None:
    """The rule for the gate counts a 👍 reaction in chat as approval."""
    rule = rules_bullet("The gate")
    assert "👍" in rule
    assert "🤖 Approved: <gate> (👍 in chat)" in rule


@pytest.mark.parametrize("name", GATE_STEPS)
def test_pass_step_offers_a_thumbs_up(name: str) -> None:
    """Each step that stops at a gate tells the owner that 👍 approves."""
    text = skill(name)
    assert "👍" in text
