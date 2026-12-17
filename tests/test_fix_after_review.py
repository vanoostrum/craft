# Copyright (C) 2026 Theo van Oostrum
"""A fix after a review FAIL runs in its own build.

The session loads `craft:build` again with the Skill tool before it fixes, and
`craft:review` again after, so the upload hook records the fix in a `build`
segment, and the audit's Build rubric sees all build work (CRAFT-94).
"""

from pathlib import Path
from typing import Any

import pytest

from tests.transcripts import (
    OPUS,
    SECOND,
    SONNET,
    in_dir,
    prompt,
    reply,
    skill_block,
    uploaded_segments,
    write_jsonl,
)

TICKET = "LIBRAG-30"


WORK = {"build": 40.0, "review": 10.0, "merge": 5.0}


def fix_session(tmp_path: Path, project: Path, steps: list[str]) -> Path:
    """Write a build session with one Skill call per step, each with the ticket.

    Each step starts 100 seconds after the one before. A wake comes 1 second
    before its Skill call, and the step works `WORK[step]` seconds after it.
    """
    lines: list[dict[str, Any]] = []
    for number, step in enumerate(steps):
        base = 100.0 * (number + 1)
        model = SONNET if step == "build" else OPUS
        call = skill_block(f"craft:{step}", TICKET)
        call["id"] = f"call-{number}"
        lines += [
            prompt((base - 1) * SECOND, f"Wake {number}."),
            reply(base * SECOND, f"c{number}", model, 9, call),
            reply((base + WORK[step]) * SECOND, f"w{number}", model, 9),
        ]
    lines[0] = in_dir(project, lines[0])
    session = tmp_path / "fix.jsonl"
    write_jsonl(session, lines)
    return session


@pytest.mark.parametrize(
    "steps",
    [
        ["build", "review", "build", "review", "merge"],
        ["build", "review", "build", "review", "build", "review", "merge"],
    ],
    ids=["one FAIL", "two FAILs"],
)
def test_each_fix_round_gets_its_own_build_segment(
    tmp_path: Path, project: Path, steps: list[str]
) -> None:
    """Each Skill call starts a segment, and the fix work counts in its build."""
    segments = uploaded_segments(
        tmp_path, fix_session(tmp_path, project, steps), project
    )

    assert [(s["step"], s["ticket"]) for s in segments] == [
        (step, TICKET) for step in steps
    ]
    for segment, step in zip(segments, steps, strict=True):
        # 1 second from the wake into the Skill call, then the step's own work.
        assert float(segment["work_seconds"]) == 1 + WORK[step]
