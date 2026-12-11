# Copyright (C) 2026 Theo van Oostrum
"""The upload hook splits a session into craft steps, each with its ticket.

A step's Skill call, or a step that the owner types as a slash command, starts
a segment. A spec session splits further per ticket, on moves to Specifying.
"""

from pathlib import Path
from typing import Any

import pytest

from tests.skill_text import flow_steps, git, load_script
from tests.transcripts import (
    HOOKS,
    ONE_SHOT_SEGMENTS,
    OPUS,
    PLAN,
    SONNET,
    A,
    B,
    configured_env,
    gcloud_calls,
    in_dir,
    metadata,
    move,
    one_shot_spec_lines,
    prompt,
    reply,
    run_hook,
    session_with,
    skill_block,
    slash_command,
    stamp,
    tokens,
    wait_for_log,
    wait_for_uploads,
    write_jsonl,
)

BRANCH_TICKET = "LIBRAG-12"
STATE_ID = "12c9a27c-cde3-413e-a70a-ebdeb48c7f23"


def assert_no_upload(tmp_path: Path, log: str) -> None:
    """Assert that the hook called no Google tool and logged no upload."""
    assert gcloud_calls(tmp_path) == []
    assert " uploaded " not in log


def assert_skipped(tmp_path: Path) -> None:
    """Wait until the background process skips the session, then assert no upload."""
    log = wait_for_log(
        tmp_path, lambda text: " skipped " in text, "the hook did not skip the session"
    )
    assert "no craft step" in log
    assert_no_upload(tmp_path, log)


def test_splits_the_session_into_craft_steps(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """A craft step's Skill call starts a segment with its ticket, times, tokens."""
    run_hook(configured_env(tmp_path), transcript, project)
    wait_for_uploads(tmp_path, 1)

    build, review, merge = metadata(tmp_path)["segments"]

    # Totals of the `transcript` fixture in conftest.py: the build's reply m1 is
    # written as three lines and counts once (100), plus m2 (20): 120 in 2
    # replies. The review's m3 is 300. The merge's m4 and m5 are 7 + 5 = 12.
    assert (build["step"], build["ticket"]) == ("build", "LIBRAG-12")
    assert (build["started_at"], build["ended_at"]) == (stamp(1), stamp(5))
    assert build["tokens"] == tokens(SONNET, 120, 2)
    assert (review["step"], review["ticket"]) == ("review", "LIBRAG-12")
    assert review["tokens"] == tokens(OPUS, 300, 1)
    assert (merge["step"], merge["ticket"]) == ("merge", "LIBRAG-12")
    assert (merge["started_at"], merge["ended_at"]) == (stamp(20), stamp(21))
    assert merge["tokens"] == tokens(OPUS, 12, 2)


def test_assigns_subagents_to_their_step(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """A subagent goes to the step of its `Agent` call, or else of its start time."""
    run_hook(configured_env(tmp_path), transcript, project)
    wait_for_uploads(tmp_path, 1)

    build, review, merge = metadata(tmp_path)["segments"]

    # The subagent transcripts of the `transcript` fixture: a1 has one reply of
    # 40 tokens, and b2 one reply of 50.
    assert build["subagents"] == [
        {
            "agent_id": "a1",
            "role": "app driver",
            "started_at": stamp(3),
            "ended_at": stamp(3),
            "tokens": tokens(SONNET, 40, 1),
        }
    ]
    assert [s["agent_id"] for s in review["subagents"]] == ["b2"]
    assert review["subagents"][0]["role"] is None
    assert review["subagents"][0]["tokens"] == tokens(OPUS, 50, 1)
    assert merge["subagents"] == []


def test_failed_skill_call_starts_no_segment(tmp_path: Path, project: Path) -> None:
    """A Skill call that returns an error, such as an unknown skill, is no step."""
    session = tmp_path / "failed.jsonl"
    call = skill_block("craft:next")
    error = {
        "type": "user",
        "timestamp": stamp(2),
        "message": {
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "is_error": True,
                    "content": "Unknown skill: craft:next",
                }
            ]
        },
    }
    write_jsonl(session, [in_dir(project, reply(1, "m1", OPUS, 9, call)), error])
    run_hook(configured_env(tmp_path), session, project, "SessionEnd")

    assert_skipped(tmp_path)


def test_step_without_a_ticket(tmp_path: Path, project: Path) -> None:
    """A step without a ticket argument, on a branch without one, has no ticket."""
    git(project, "checkout", "-q", "-b", "claude/thread")
    plain = tmp_path / "plain.jsonl"
    write_jsonl(
        plain, [in_dir(project, reply(1, "m1", OPUS, 9, skill_block("craft:next")))]
    )
    run_hook(configured_env(tmp_path), plain, project)
    wait_for_uploads(tmp_path, 1)

    data = metadata(tmp_path)
    assert data["tickets"] == []
    assert data["branch"] == "claude/thread"
    assert [(s["step"], s["ticket"]) for s in data["segments"]] == [("next", None)]


@pytest.mark.parametrize("event", ["Stop", "SubagentStop", "SessionEnd"])
@pytest.mark.parametrize("name", ["craft:rules", "craft:bstack", "pstack:tdd"])
def test_session_without_a_step_uploads_nothing(
    tmp_path: Path, project: Path, event: str, name: str
) -> None:
    """A session that loads craft skills but runs no step is not uploaded."""
    chat = tmp_path / "chat.jsonl"
    write_jsonl(
        chat,
        [
            in_dir(project, reply(1, "m1", OPUS, 9, skill_block(name))),
            reply(2, "m2", OPUS, 9, {"type": "text", "text": "Hi."}),
        ],
    )
    run_hook(configured_env(tmp_path), chat, project, event)

    assert_skipped(tmp_path)


@pytest.mark.parametrize("step", flow_steps())
def test_each_step_skill_starts_a_segment(
    tmp_path: Path, project: Path, step: str
) -> None:
    """Each step of the **Flow** table starts a segment with its step name."""
    session = tmp_path / "step.jsonl"
    write_jsonl(session, [in_dir(project, reply(1, "m1", OPUS, 9, skill_block(step)))])
    run_hook(configured_env(tmp_path), session, project)
    wait_for_uploads(tmp_path, 1)

    assert [s["step"] for s in metadata(tmp_path)["segments"]] == [
        step.removeprefix("craft:")
    ]


def test_hooks_list_the_steps_of_the_flow_table() -> None:
    """`STEPS`, the hooks' one list of step skills, names the **Flow** table's steps."""
    lines = load_script(HOOKS / "transcript_lines.py")
    assert set(lines.STEPS) == set(flow_steps())


@pytest.mark.parametrize("name", ["sous:build", "factory-build", "factory:build"])
def test_old_step_names_are_no_step(tmp_path: Path, project: Path, name: str) -> None:
    """The names from before craft 2.0 and before the plugin no longer count."""
    session = tmp_path / "old.jsonl"
    write_jsonl(session, [in_dir(project, reply(1, "m1", OPUS, 9, skill_block(name)))])
    run_hook(configured_env(tmp_path), session, project, "SessionEnd")

    assert_skipped(tmp_path)


def test_slash_command_starts_a_segment(
    tmp_path: Path, project: Path, outside: Path
) -> None:
    """A step that the owner types as a slash command counts, with its ticket."""
    session = tmp_path / "local.jsonl"
    write_jsonl(
        session,
        [
            in_dir(project, reply(1, "m1", OPUS, 9, {"type": "text", "text": "Hi."})),
            in_dir(project, slash_command("craft:build", 2, "CRAFT-12")),
            reply(3, "m2", SONNET, 20, {"type": "text", "text": "Building."}),
        ],
    )
    run_hook(configured_env(tmp_path), session, outside)
    wait_for_uploads(tmp_path, 1)

    segments = metadata(tmp_path)["segments"]
    assert [(s["step"], s["ticket"]) for s in segments] == [
        (None, "LIBRAG-12"),
        ("build", "CRAFT-12"),
    ]
    assert segments[1]["tokens"] == tokens(SONNET, 20, 1)


def test_slash_command_in_text_blocks_starts_a_segment(
    tmp_path: Path, project: Path, outside: Path
) -> None:
    """A typed step in a list of text blocks counts, after blocks that are no object."""
    typed = slash_command("craft:build", 2, "CRAFT-12")
    text = {"type": "text", "text": typed["message"]["content"]}
    typed["message"]["content"] = ["not an object", 7, text]
    session = tmp_path / "local.jsonl"
    write_jsonl(
        session,
        [
            in_dir(project, typed),
            reply(3, "m2", SONNET, 20, {"type": "text", "text": "Building."}),
        ],
    )
    run_hook(configured_env(tmp_path), session, outside)
    wait_for_uploads(tmp_path, 1)

    segments = metadata(tmp_path)["segments"]
    assert [(s["step"], s["ticket"]) for s in segments] == [("build", "CRAFT-12")]


def test_other_slash_commands_are_no_step(tmp_path: Path, project: Path) -> None:
    """A slash command that is not a craft step, such as `/craft:rules`, is no step."""
    session = tmp_path / "local.jsonl"
    write_jsonl(
        session,
        [
            in_dir(project, slash_command("craft:rules", 1)),
            in_dir(project, slash_command("clear", 2)),
        ],
    )
    run_hook(configured_env(tmp_path), session, project, "SessionEnd")

    assert_skipped(tmp_path)


def spec_session(
    tmp_path: Path, project: Path, lines: list[dict[str, Any]]
) -> list[tuple[str, str]]:
    """Run a spec session on PLAN with `lines` from minute 2, return (step, ticket)."""
    first = reply(1, "m1", OPUS, 1, skill_block("craft:spec", PLAN))
    segments = session_with(tmp_path, project, [first, *lines])
    return [(s["step"], s["ticket"]) for s in segments]


def test_one_shot_spec_session_charges_each_ticket(
    tmp_path: Path, project: Path
) -> None:
    """Each ticket's span is its own segment; the work in between goes to the plan."""
    subagents = tmp_path / "session" / "subagents"
    subagents.mkdir(parents=True)
    write_jsonl(subagents / "agent-s1.jsonl", [reply(5, "x1", OPUS, 50)])

    segments = session_with(tmp_path, project, one_shot_spec_lines(scout=True))

    assert [(s["step"], s["ticket"]) for s in segments] == ONE_SHOT_SEGMENTS
    assert metadata(tmp_path)["tickets"] == sorted([A, B, PLAN])
    assert [s["started_at"] for s in segments] == [
        stamp(1),
        stamp(3),
        stamp(8),
        stamp(9),
        stamp(11),
    ]
    spec_a = segments[1]
    # The reply that moves A out still counts toward A: its result starts the next.
    # A's tokens: the scout call's reply 30 and the move's reply 1.
    assert spec_a["tokens"] == tokens(OPUS, 31, 2)
    assert [s["agent_id"] for s in spec_a["subagents"]] == ["s1"]
    assert spec_a["subagents"][0]["role"] == "spec scout"
    assert segments[4]["tokens"] == tokens(OPUS, 7, 1)


@pytest.mark.parametrize(
    "case",
    [
        (A, f"Run craft:spec on the one-shot plan {PLAN}.", "", A),
        ("", f"Run craft:spec on the one-shot plan {PLAN}.", "", PLAN),
        ("", "<session-context>…</session-context> one-shot plan CRAFT-40", "", PLAN),
        ("", "Spec the next ticket.", f"one-shot plan {B}", BRANCH_TICKET),
        ("", "", "", BRANCH_TICKET),
    ],
    ids=[
        "arguments",
        "one-shot prompt",
        "cloud thread prompt",
        "prompt after the call",
        "branch",
    ],
)
def test_session_ticket(
    tmp_path: Path, project: Path, case: tuple[str, str, str, str]
) -> None:
    """The first spec call's key, else the one-shot prompt's, else the branch's."""
    args, before, after, expected = case
    first = prompt(0, before)
    if before.startswith("<session-context>"):
        # A cloud project thread writes its first prompt as an `isMeta` line.
        first["isMeta"] = True
    lines = [first] if before else []
    lines += [reply(1, "m1", OPUS, 1, skill_block("craft:spec", args))]
    lines += [prompt(2, after)] if after else []
    lines += [reply(3, "m3", OPUS, 1, skill_block("craft:design"))]
    segments = session_with(tmp_path, project, lines)

    assert [(s["step"], s["ticket"]) for s in segments] == [
        ("spec", expected),
        ("design", expected),
    ]


SESSION_SPEC = ("spec", PLAN)

PATHS = {
    "session ticket, move of another ticket in": (
        move(2, A, "Specifying"),
        [SESSION_SPEC, ("spec", A)],
    ),
    "session ticket, move of itself in": (
        move(2, PLAN, "Specifying"),
        [SESSION_SPEC],
    ),
    "session ticket, move of itself out": (
        move(2, PLAN, "Ready to build"),
        [SESSION_SPEC],
    ),
    "session ticket, move of another ticket out": (
        move(2, A, "Todo"),
        [SESSION_SPEC],
    ),
    "current ticket to Ready to build": (
        [*move(2, A, "Specifying"), *move(4, A, "Ready to build")],
        [SESSION_SPEC, ("spec", A), SESSION_SPEC],
    ),
    "current ticket to Needs human": (
        [*move(2, A, "Specifying"), *move(4, A, "Needs human")],
        [SESSION_SPEC, ("spec", A), SESSION_SPEC],
    ),
    "current ticket back to Todo": (
        [*move(2, A, "Specifying"), *move(4, A, "Todo")],
        [SESSION_SPEC, ("spec", A), SESSION_SPEC],
    ),
    "current ticket, move of another ticket in": (
        [*move(2, A, "Specifying"), *move(4, B, "Specifying")],
        [SESSION_SPEC, ("spec", A), ("spec", B)],
    ),
    "move in after a design call": (
        [
            *move(2, A, "Specifying"),
            reply(4, "m4", OPUS, 1, skill_block("craft:design")),
            *move(5, B, "Specifying"),
        ],
        [SESSION_SPEC, ("spec", A), ("design", A), ("spec", B)],
    ),
    "current ticket, move of itself in again": (
        [*move(2, A, "Specifying"), *move(4, A, "specifying")],
        [SESSION_SPEC, ("spec", A)],
    ),
    "current ticket, move of another ticket out": (
        [*move(2, A, "Specifying"), *move(4, B, "Todo")],
        [SESSION_SPEC, ("spec", A)],
    ),
    "same ticket twice": (
        [
            *move(2, A, "Specifying"),
            *move(4, A, "Ready to build"),
            *move(6, A, "Specifying"),
        ],
        [SESSION_SPEC, ("spec", A), SESSION_SPEC, ("spec", A)],
    ),
    "failed move": (
        move(2, A, "Specifying", error=True),
        [SESSION_SPEC],
    ),
    "failed move out": (
        [*move(2, A, "Specifying"), *move(4, A, "Todo", error=True)],
        [SESSION_SPEC, ("spec", A)],
    ),
    "move with a state id": (
        move(2, A, STATE_ID),
        [SESSION_SPEC],
    ),
    "move of an id that is no key": (
        move(2, "04923b2d-0105", "Specifying", result_id="04923b2d-0105"),
        [SESSION_SPEC],
    ),
    "move of an id with the key in the result": (
        move(2, "04923b2d-0105", "Specifying", result_id=A),
        [SESSION_SPEC, ("spec", A)],
    ),
    "move with update_issue": (
        move(2, A, "Specifying", name="mcp__linear__update_issue"),
        [SESSION_SPEC, ("spec", A)],
    ),
    "a call of another tool": (
        move(2, A, "Specifying", name="mcp__Linear__get_issue"),
        [SESSION_SPEC],
    ),
    "step call without a key": (
        [
            *move(2, A, "Specifying"),
            reply(4, "m4", OPUS, 1, skill_block("craft:spec")),
            reply(5, "m5", OPUS, 1, skill_block("craft:next")),
        ],
        [SESSION_SPEC, ("spec", A), ("spec", A), ("next", A)],
    ),
    "step call with a key": (
        [
            *move(2, A, "Specifying"),
            reply(4, "m4", OPUS, 1, skill_block("craft:design", B)),
            reply(5, "m5", OPUS, 1, skill_block("craft:next")),
        ],
        [SESSION_SPEC, ("spec", A), ("design", B), ("next", A)],
    ),
}


@pytest.mark.parametrize(("lines", "expected"), PATHS.values(), ids=PATHS.keys())
def test_spec_session_paths(
    tmp_path: Path,
    project: Path,
    lines: list[dict[str, Any]],
    expected: list[tuple[str, str]],
) -> None:
    """Each path of the current ticket in a spec session gives its segments."""
    assert spec_session(tmp_path, project, lines) == expected


@pytest.mark.parametrize(("step", "args"), [("plan", ""), ("plan", PLAN), ("build", A)])
def test_other_sessions_do_not_split(
    tmp_path: Path, project: Path, step: str, args: str
) -> None:
    """A session that does not start with a spec ignores moves to Specifying."""
    lines = [
        reply(1, "m1", OPUS, 1, skill_block(f"craft:{step}", args)),
        *move(2, PLAN, "Specifying"),
        *move(4, A, "Specifying"),
        reply(6, "m6", OPUS, 1, skill_block("craft:next")),
    ]
    segments = session_with(tmp_path, project, lines)

    assert [(s["step"], s["ticket"]) for s in segments] == [
        (step, args or BRANCH_TICKET),
        ("next", BRANCH_TICKET),
    ]
