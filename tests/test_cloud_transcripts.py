# Copyright (C) 2026 Theo van Oostrum
"""The upload hook in a cloud thread session, where Claude Code writes no transcript.

There the hook event's `transcript_path` is empty. The hook records the
session's prompts and Skill calls itself, and uploads that record as the
session's transcript.
"""

import gzip
import json
from pathlib import Path

from tests.transcripts import (
    HOOK,
    SESSION,
    cloud_event,
    cloud_skill_call,
    configured_env,
    hook_commands,
    metadata,
    run_hook_call,
    session_folder,
    upload_log,
    wait_for_log,
)

BUILD_TICKET = "LIBRAG-12"


def run_cloud_session(tmp_path: Path, events: list[dict[str, object]]) -> str:
    """Run the hook on each event in order; return the log after the last upload."""
    env = configured_env(tmp_path)
    for event in events:
        run_hook_call(HOOK, event, env)
    return wait_for_log(
        tmp_path,
        lambda text: " uploaded " in text or " skipped " in text,
        "the hook did not finish",
    )


def test_cloud_step_uploads_its_session(tmp_path: Path, project: Path) -> None:
    """A step in a cloud session uploads, with a segment that names step and ticket."""
    log = run_cloud_session(
        tmp_path,
        [
            cloud_event("UserPromptSubmit", project, prompt="Run craft:build."),
            cloud_skill_call(project, "craft:build", BUILD_TICKET),
            cloud_event("Stop", project),
        ],
    )

    assert f"uploaded {SESSION}" in log
    data = metadata(tmp_path)
    assert data["repo"] == "vanoostrum/librag"
    assert [(s["step"], s["ticket"]) for s in data["segments"]] == [
        ("build", BUILD_TICKET)
    ]


def test_cloud_segment_ends_at_the_last_event(tmp_path: Path, project: Path) -> None:
    """The segment runs from the Skill call to the last recorded event."""
    run_cloud_session(
        tmp_path,
        [
            cloud_skill_call(project, "craft:build", BUILD_TICKET),
            cloud_event("Stop", project),
        ],
    )

    segment = metadata(tmp_path)["segments"][0]
    assert segment["started_at"] is not None
    assert segment["ended_at"] is not None
    assert segment["ended_at"] >= segment["started_at"]


def test_cloud_upload_holds_the_recorded_lines(tmp_path: Path, project: Path) -> None:
    """The uploaded session transcript is the record of the prompts and Skill calls."""
    run_cloud_session(
        tmp_path,
        [
            cloud_event("UserPromptSubmit", project, prompt="Run craft:build."),
            cloud_skill_call(project, "craft:build", BUILD_TICKET),
            cloud_event("Stop", project),
        ],
    )

    main = gzip.decompress((session_folder(tmp_path) / "session.jsonl.gz").read_bytes())
    lines = [json.loads(line) for line in main.decode().splitlines()]
    assert [line["type"] for line in lines] == ["user", "assistant", "system"]


def test_subagent_skill_call_starts_no_segment(tmp_path: Path, project: Path) -> None:
    """A subagent's Skill call is not a step call of the main session."""
    log = run_cloud_session(
        tmp_path,
        [
            cloud_event("UserPromptSubmit", project, prompt="Review it."),
            cloud_skill_call(project, "craft:review", BUILD_TICKET, agent_id="a1"),
            cloud_event("Stop", project),
        ],
    )

    assert f"skipped {SESSION}: no craft step" in log


def test_missing_transcript_is_named_in_the_log(
    tmp_path: Path, project: Path
) -> None:
    """Without a transcript file or a record, the log names the missing transcript."""
    missing = tmp_path / "nowhere" / "session.jsonl"
    event = {**cloud_event("Stop", project), "transcript_path": str(missing)}
    log = run_cloud_session(tmp_path, [event])

    assert f"skipped {SESSION}: no transcript at {missing}" in log
    assert "no craft step" not in log


def test_records_nothing_without_a_bucket(tmp_path: Path, project: Path) -> None:
    """Without a bucket, the hook records no events, as it uploads nothing."""
    env = configured_env(tmp_path)
    del env["CRAFT_GCS_BUCKET"]
    run_hook_call(HOOK, cloud_skill_call(project, "craft:build", BUILD_TICKET), env)

    folder = tmp_path / "tmp" / "craft-transcripts"
    assert not folder.exists() or not list(folder.glob("*.jsonl"))
    assert upload_log(tmp_path) == ""


def test_plugin_records_skill_calls_and_prompts() -> None:
    """Claude Code runs the hook after each Skill call and on each prompt."""
    hook = '"${CLAUDE_PLUGIN_ROOT}/hooks/upload_transcripts.py"'
    assert hook in " ".join(hook_commands("PostToolUse", "Skill"))
    assert hook in " ".join(hook_commands("UserPromptSubmit"))
