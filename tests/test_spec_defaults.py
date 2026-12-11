# Copyright (C) 2026 Theo van Oostrum
"""The spec grill skips near-certain questions and lists them at the gate."""

from tests.skill_text import (
    numbered_step,
    skill,
)


def test_grill_asks_only_uncertain_questions() -> None:
    """The grill asks only when the owner might not pick the recommended answer."""
    grill = numbered_step(skill("spec"), "Grill.")
    assert "certainty is high" in grill
    assert "(default)" in grill


def test_gate_lists_the_defaults() -> None:
    """The spec gate lists the `(default)` decisions on the ticket and in chat."""
    spec_gate = numbered_step(skill("spec"), "Gate.")
    assert "(default)" in spec_gate
    assert "In chat" in spec_gate
