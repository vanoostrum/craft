# Copyright (C) 2026 Theo van Oostrum
"""Each segment that the upload hook writes holds its model, times, version, and brief.

The model is the model of most of the segment's own replies. The times split
the segment's gaps into craft's work and waiting. The craft version comes from
the hook's own `plugin.json`. A brainstorm or setup segment holds its brief.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.transcripts import (
    HOOK,
    HOOKS,
    OPUS,
    SECOND,
    SESSION,
    SONNET,
    call_result,
    configured_env,
    in_dir,
    metadata,
    prompt,
    reply,
    run_hook,
    session_with,
    skill_block,
    slash_command,
    stamp,
    tokens,
    tool_call,
    uploaded_segments,
    versioned_env,
    wait_for_uploads,
    write_jsonl,
)


def step_session(tmp_path: Path, project: Path, lines: list[dict[str, Any]]) -> Path:
    """Write a build session in the project: its step call, then `lines`."""
    session = tmp_path / "step.jsonl"
    first = in_dir(project, reply(1, "m0", OPUS, 9, skill_block("craft:build")))
    write_jsonl(session, [first, *lines])
    return session


def test_each_segment_has_the_new_fields(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """Each segment adds craft version, model, and times to the earlier fields."""
    run_hook(configured_env(tmp_path), transcript, project)
    wait_for_uploads(tmp_path, 1)

    data = metadata(tmp_path)
    assert set(data) == {
        "repo",
        "branch",
        "session_id",
        "tickets",
        "segments",
        "event",
        "uploaded_at",
    }
    for segment in data["segments"]:
        assert set(segment) == {
            "step",
            "ticket",
            "started_at",
            "ended_at",
            "tokens",
            "subagents",
            "craft_version",
            "model",
            "work_seconds",
            "wait_seconds",
            "brief",
        }


def test_model_is_the_model_of_most_replies(tmp_path: Path, project: Path) -> None:
    """A reply written as several lines counts once."""
    session = step_session(
        tmp_path,
        project,
        [
            reply(2, "m1", OPUS, 9, {"type": "text", "text": "One"}),
            reply(2, "m1", OPUS, 9, {"type": "text", "text": "reply"}),
            reply(2, "m1", OPUS, 9, {"type": "text", "text": "in three lines."}),
            reply(3, "m2", SONNET, 9),
            reply(4, "m3", SONNET, 9),
            reply(5, "m4", SONNET, 9),
        ],
    )

    assert uploaded_segments(tmp_path, session, project)[0]["model"] == SONNET


@pytest.mark.parametrize(("earlier", "later"), [(OPUS, SONNET), (SONNET, OPUS)])
def test_a_tie_goes_to_the_latest_reply(
    tmp_path: Path, project: Path, earlier: str, later: str
) -> None:
    """With as many replies per model, the model of the latest reply wins."""
    session = tmp_path / "tie.jsonl"
    write_jsonl(
        session,
        [
            in_dir(project, reply(1, "m1", earlier, 9, skill_block("craft:build"))),
            reply(2, "m2", earlier, 9),
            reply(3, "m3", later, 9),
            reply(4, "m4", later, 9),
        ],
    )

    assert uploaded_segments(tmp_path, session, project)[0]["model"] == later


def test_synthetic_replies_do_not_count(tmp_path: Path, project: Path) -> None:
    """Claude Code's `<synthetic>` replies, such as an error, are not a model."""
    session = step_session(
        tmp_path,
        project,
        [reply(2, "m1", "<synthetic>", 0), reply(3, "m2", "<synthetic>", 0)],
    )

    assert uploaded_segments(tmp_path, session, project)[0]["model"] == OPUS


def test_segment_without_own_replies_has_no_model(
    tmp_path: Path, project: Path
) -> None:
    """A typed step whose only work is a subagent's has no model, and uploads."""
    session = tmp_path / "typed.jsonl"
    subagents = tmp_path / "typed" / "subagents"
    subagents.mkdir(parents=True)
    write_jsonl(session, [in_dir(project, slash_command("craft:build", 1))])
    write_jsonl(subagents / "agent-c3.jsonl", [reply(2, "s1", SONNET, 40)])

    (segment,) = uploaded_segments(tmp_path, session, project)

    assert segment["model"] is None
    assert segment["subagents"][0]["tokens"] == tokens(SONNET, 40, 1)


def test_subagent_replies_do_not_change_the_model(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The build's subagent runs Sonnet, the review's Opus; neither counts."""
    subagents = transcript.parent / SESSION / "subagents"
    write_jsonl(
        subagents / "agent-a1.jsonl",
        [reply(3, f"s{n}", OPUS, 40) for n in range(5)],
    )
    write_jsonl(
        subagents / "agent-b2.jsonl",
        [reply(12, f"t{n}", SONNET, 50) for n in range(5)],
    )

    build, review, merge = uploaded_segments(tmp_path, transcript, project)

    assert (build["model"], review["model"], merge["model"]) == (SONNET, OPUS, OPUS)


def queue(minute: float, operation: str) -> dict[str, Any]:
    """Return a `queue-operation` line, as a cloud session writes it."""
    line = {
        "type": "queue-operation",
        "operation": operation,
        "timestamp": stamp(minute),
    }
    return {**line, "content": "Go on."} if operation == "enqueue" else line


def skill_text_line(minute: float) -> dict[str, Any]:
    """Return the `isMeta` user line that holds a loaded skill's text."""
    return {**prompt(minute, "Base directory for this skill: ..."), "isMeta": True}


def times(segment: dict[str, Any]) -> tuple[float, float]:
    """Return the work and wait seconds of a segment."""
    return float(segment["work_seconds"]), float(segment["wait_seconds"])


def test_gaps_split_into_craft_time_and_waiting(tmp_path: Path, project: Path) -> None:
    """A gap that ends with an incoming message is waiting; other gaps are work.

    The wait before the review's step call belongs to the build, which stopped
    at its gate. The gap into the step call belongs to the review.
    """
    session = tmp_path / "timed.jsonl"
    write_jsonl(
        session,
        [
            in_dir(project, prompt(0, "Build CRAFT-12.")),
            reply(10 * SECOND, "m1", SONNET, 9, skill_block("craft:build")),
            call_result(25 * SECOND, "call-x", "ok"),
            reply(30 * SECOND, "m2", SONNET, 9),
            queue(100 * SECOND, "enqueue"),
            queue(100.5 * SECOND, "dequeue"),
            prompt(101 * SECOND),
            skill_text_line(101.2 * SECOND),
            reply(105 * SECOND, "m3", SONNET, 9),
            queue(150 * SECOND, "enqueue"),
            prompt(151 * SECOND, "approve"),
            reply(160 * SECOND, "m4", OPUS, 9, skill_block("craft:review")),
            reply(170 * SECOND, "m5", OPUS, 9),
        ],
    )

    build, review = uploaded_segments(tmp_path, session, project)

    # Work: 10 into the step call, 15, 5, 0.5 to the dequeue, 0.2, 3.8.
    # Wait: 70 to the enqueue, 0.5 to the typed prompt, 45, and 1.
    assert times(build) == (34.5, 116.5)
    assert times(review) == (19.0, 0.0)


def test_lines_out_of_order_give_no_negative_gap(tmp_path: Path, project: Path) -> None:
    """Lines are sorted by time; lines without a time and subagents do not count."""
    session = tmp_path / "unordered.jsonl"
    subagents = tmp_path / "unordered" / "subagents"
    subagents.mkdir(parents=True)
    attachment = {"type": "attachment", "attachment": {"type": "hook_success"}}
    write_jsonl(
        session,
        [
            in_dir(
                project, reply(10 * SECOND, "m1", SONNET, 9, skill_block("craft:build"))
            ),
            reply(20 * SECOND, "m2", SONNET, 9),
            # Claude Code writes this line after the one above, but it is older.
            # Unsorted, the gap into it would be -0.5 s, and the gap out 10.5 s.
            {**attachment, "timestamp": stamp(19.5 * SECOND)},
            {"type": "last-prompt", "leafUuid": "x"},
            {"type": "tools-used", "tools": ["Skill"]},
            queue(30.001 * SECOND, "enqueue"),
            reply(31.234 * SECOND, "m3", SONNET, 9),
        ],
    )
    write_jsonl(subagents / "agent-d4.jsonl", [reply(25 * SECOND, "s1", OPUS, 9)])

    (build,) = uploaded_segments(tmp_path, session, project)

    # Work: 9.5, 0.5, and 1.233 to the reply. Wait: 10.001 to the enqueue.
    assert times(build) == (11.2, 10.0)


def plugin_copy(tmp_path: Path, manifest: str | None) -> Path:
    """Copy the hooks into a plugin folder whose `plugin.json` holds `manifest`.

    With None, the plugin has no `plugin.json`. Return the copied hook.
    """
    root = tmp_path / "plugin"
    (root / "hooks").mkdir(parents=True, exist_ok=True)
    for module in HOOKS.glob("*.py"):
        (root / "hooks" / module.name).write_bytes(module.read_bytes())
    hook = root / "hooks" / HOOK.name
    set_manifest(hook, manifest)
    return hook


def set_manifest(hook: Path, manifest: str | None) -> None:
    """Write, or with None remove, the `plugin.json` of a copied hook's plugin."""
    path = hook.parents[1] / ".claude-plugin" / "plugin.json"
    path.parent.mkdir(exist_ok=True)
    if manifest is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(manifest, "utf-8")


def release(version: str) -> str:
    """Return a `plugin.json` with a version."""
    return json.dumps({"name": "craft", "version": version})


def versions(tmp_path: Path) -> list[str | None]:
    """Return the craft version of each uploaded segment."""
    return [s["craft_version"] for s in metadata(tmp_path)["segments"]]


def test_craft_version_comes_from_plugin_json(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """Each segment gets the version in the hook's own plugin."""
    hook = plugin_copy(tmp_path, release("3.1.4"))
    run_hook(versioned_env(tmp_path), transcript, project, hook=hook)
    wait_for_uploads(tmp_path, 1)

    assert versions(tmp_path) == ["3.1.4", "3.1.4", "3.1.4"]


@pytest.mark.parametrize(
    "manifest",
    [
        None,
        "{not json",
        json.dumps({"name": "craft"}),
        json.dumps({"name": "craft", "version": 3}),
        json.dumps(["2.9.0"]),
    ],
)
def test_unknown_craft_version_is_null_until_known(
    tmp_path: Path, project: Path, transcript: Path, manifest: str | None
) -> None:
    """A missing or broken `plugin.json` gives null and stores nothing."""
    env = versioned_env(tmp_path)
    hook = plugin_copy(tmp_path, manifest)
    run_hook(env, transcript, project, hook=hook)
    wait_for_uploads(tmp_path, 1)
    assert versions(tmp_path) == [None, None, None]

    set_manifest(hook, release("3.1.4"))
    run_hook(env, transcript, project, hook=hook)
    wait_for_uploads(tmp_path, 2)
    assert versions(tmp_path) == ["3.1.4", "3.1.4", "3.1.4"]


def test_a_release_during_a_session_keeps_earlier_versions(
    tmp_path: Path, project: Path
) -> None:
    """Segments keep the version of their first upload; new ones get the new one."""
    env = versioned_env(tmp_path)
    session = tmp_path / "long.jsonl"
    build = [in_dir(project, reply(1, "m1", SONNET, 9, skill_block("craft:build")))]
    write_jsonl(session, build)
    hook = plugin_copy(tmp_path, release("3.1.4"))
    run_hook(env, session, project, hook=hook)
    wait_for_uploads(tmp_path, 1)

    write_jsonl(session, [*build, reply(5, "m2", OPUS, 9, skill_block("craft:review"))])
    set_manifest(hook, release("3.2.0"))
    run_hook(env, session, project, hook=hook)
    wait_for_uploads(tmp_path, 2)
    assert versions(tmp_path) == ["3.1.4", "3.2.0"]

    for manifest in ("{not json", release("4.0.0")):
        set_manifest(hook, manifest)
        run_hook(env, session, project, hook=hook)
    wait_for_uploads(tmp_path, 4)
    assert versions(tmp_path) == ["3.1.4", "3.2.0"]


def test_a_lost_store_takes_the_current_version(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """In a new container, with no stored version, segments get the current one."""
    env = versioned_env(tmp_path)
    hook = plugin_copy(tmp_path, release("3.1.4"))
    run_hook(env, transcript, project, hook=hook)
    wait_for_uploads(tmp_path, 1)

    state = tmp_path / "tmp" / "craft-transcripts"
    for stored in state.glob(f"{SESSION}.*"):
        if stored.suffix != ".log":
            stored.unlink()
    set_manifest(hook, release("3.2.0"))
    run_hook(env, transcript, project, hook=hook)
    wait_for_uploads(tmp_path, 2)

    assert versions(tmp_path) == ["3.2.0", "3.2.0", "3.2.0"]


# A brainstorm or setup segment records its brief.

BRIEF_URL = (
    "https://linear.app/clearblocks/document/brief-craft-console-v1-959b353787a7"
)
DEV_URL = "https://linear.app/clearblocks/document/brief-dev-environment-0a1b2c3d"


def save(
    minute: float,
    result: dict[str, Any] | str,
    *,
    doc_id: str | None = None,
    error: bool = False,
    name: str = "mcp__Linear__save_document",
) -> list[dict[str, Any]]:
    """Return a document save, with an `id` when it changes a document."""
    call_id = f"save-{minute}"
    tool_input: dict[str, Any] = {"title": "Brief", "content": "..."}
    if doc_id is not None:
        tool_input["id"] = doc_id
    return [
        tool_call(minute, call_id, name, tool_input),
        call_result(minute + 1, call_id, result, error=error),
    ]


def brief(title: str, url: str) -> dict[str, Any]:
    """Return the result of a document save."""
    return {"id": "doc", "title": title, "url": url}


BRIEFS = {
    "created brief": (
        "brainstorm",
        save(2, brief("Brief: Craft Console v1", BRIEF_URL)),
        BRIEF_URL,
    ),
    "setup brief with create_document": (
        "setup",
        save(2, brief("Brief: Dev environment", DEV_URL), name="create_document"),
        DEV_URL,
    ),
    "a created brief wins over a changed one": (
        "setup",
        [
            *save(2, brief("Brief: Dev environment", DEV_URL)),
            *save(4, brief("Brief: Craft Console v1", BRIEF_URL), doc_id="d1"),
        ],
        DEV_URL,
    ),
    "the last of two changed briefs": (
        "brainstorm",
        [
            *save(2, brief("Brief: Dev environment", DEV_URL), doc_id="d1"),
            *save(4, brief("Brief: Craft Console v1", BRIEF_URL), doc_id="d2"),
        ],
        BRIEF_URL,
    ),
    "the last of two created briefs": (
        "brainstorm",
        [
            *save(2, brief("Brief: Dev environment", DEV_URL)),
            *save(4, brief("Brief: Craft Console v1", BRIEF_URL)),
        ],
        BRIEF_URL,
    ),
    "a failed save, then a good one": (
        "brainstorm",
        [
            *save(2, brief("Brief: Dev environment", DEV_URL), doc_id="d", error=True),
            *save(4, brief("Brief: Craft Console v1", BRIEF_URL), doc_id="d"),
        ],
        BRIEF_URL,
    ),
    "only a failed save": (
        "setup",
        save(2, brief("Brief: Dev environment", DEV_URL), error=True),
        None,
    ),
    "a document that is no brief": (
        "brainstorm",
        save(2, brief("Plan: Craft Console v1", BRIEF_URL)),
        None,
    ),
    "a result that is not JSON": (
        "brainstorm",
        save(2, "Saved the document."),
        None,
    ),
    "a result without a url": (
        "brainstorm",
        save(2, {"title": "Brief: Craft Console v1", "url": 3}),
        None,
    ),
    "a read of a brief": (
        "brainstorm",
        save(2, brief("Brief: Craft Console v1", BRIEF_URL), name="get_document"),
        None,
    ),
    "a brief saved in another step": (
        "plan",
        save(2, brief("Brief: Craft Console v1", BRIEF_URL)),
        None,
    ),
}


@pytest.mark.parametrize(
    ("step", "lines", "expected"), BRIEFS.values(), ids=BRIEFS.keys()
)
def test_brief_of_a_segment(
    tmp_path: Path,
    project: Path,
    step: str,
    lines: list[dict[str, Any]],
    expected: str | None,
) -> None:
    """A brainstorm or setup segment holds the URL of the brief that it saved."""
    first = reply(1, "m1", OPUS, 1, skill_block(f"craft:{step}"))
    segments = session_with(tmp_path, project, [first, *lines])

    assert [s["brief"] for s in segments] == [expected]


def test_brief_belongs_to_the_segment_that_saved_it(
    tmp_path: Path, project: Path
) -> None:
    """A brief saved in setup does not go to the brainstorm before it."""
    lines = [
        reply(1, "m1", OPUS, 1, skill_block("craft:brainstorm")),
        *save(2, brief("Brief: Craft Console v1", BRIEF_URL)),
        reply(4, "m4", OPUS, 1, skill_block("craft:setup")),
        *save(5, brief("Brief: Dev environment", DEV_URL)),
        reply(7, "m7", OPUS, 1, skill_block("craft:plan")),
    ]
    segments = session_with(tmp_path, project, lines)

    assert [(s["step"], s["brief"]) for s in segments] == [
        ("brainstorm", BRIEF_URL),
        ("setup", DEV_URL),
        ("plan", None),
    ]
