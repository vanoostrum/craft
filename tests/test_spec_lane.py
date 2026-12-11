# Copyright (C) 2026 Theo van Oostrum
"""Each ticket's spec runs in a fresh session that gets a brief of its blockers."""

from tests.skill_text import numbered_step, section, skill, table_row


def test_spec_lane_runs_in_a_new_session() -> None:
    """The spec lane starts `craft:spec` in a new session, like the build lane."""
    row = table_row(section(skill("next"), "Lanes"), "Spec")
    assert "new session" in row
    assert "this session" not in row


def test_spec_lane_passes_a_blocker_brief() -> None:
    """The spec lane's prompt carries a brief of the tickets that block the ticket."""
    step = numbered_step(section(skill("next"), "Steps"), "Spec lane.")
    assert "Brief:" in step
    assert "blocks" in step


def test_spec_reads_the_brief() -> None:
    """`craft:spec` takes the brief of the blocking tickets as input."""
    assert "brief" in section(skill("spec"), "Input")
