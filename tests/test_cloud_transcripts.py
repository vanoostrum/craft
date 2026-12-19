# Copyright (C) 2026 Theo van Oostrum
"""The upload hook in a cloud thread session, where Claude Code writes no transcript.

There the hook event's `transcript_path` is empty. The hook records the
session's prompts and Skill calls itself, and uploads that record as the
session's transcript.
"""

import contextlib
import gzip
import json
import os
import signal
import socket
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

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


def test_missing_transcript_is_named_in_the_log(tmp_path: Path, project: Path) -> None:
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
    """Claude Code runs the hook at the start, on each prompt, and after Skill calls."""
    hook = '"${CLAUDE_PLUGIN_ROOT}/hooks/upload_transcripts.py"'
    assert hook in " ".join(hook_commands("SessionStart"))
    assert hook in " ".join(hook_commands("PostToolUse", "Skill"))
    assert hook in " ".join(hook_commands("UserPromptSubmit"))


OTEL_MODEL = "claude-opus-5-5"


def free_port() -> int:
    """Return a local port that nothing listens on now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def api_request(session: str, **values: object) -> dict[str, object]:
    """Return an OTLP JSON log body with one Claude Code API request event."""
    attributes = [
        {"key": key, "value": {"stringValue": str(value)}}
        for key, value in {"session.id": session, **values}.items()
    ]
    record = {
        "timeUnixNano": str(time.time_ns()),
        "body": {"stringValue": "claude_code.api_request"},
        "attributes": attributes,
    }
    other = {"body": {"stringValue": "claude_code.user_prompt"}, "attributes": []}
    scope = {"scope": {"name": "com.anthropic.claude_code.events"}}
    return {"resourceLogs": [{"scopeLogs": [{**scope, "logRecords": [other, record]}]}]}


def post_logs(port: int, body: dict[str, object]) -> None:
    """Send an OTLP JSON logs body to the receiver, waiting until it listens."""
    deadline = time.monotonic() + 10
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/logs",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    while True:
        try:
            with urllib.request.urlopen(request, timeout=2):  # noqa: S310 - local.
                return
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


@pytest.fixture
def telemetry_env(tmp_path: Path) -> Iterator[tuple[dict[str, str], int]]:
    """Return a configured environment whose OTLP logs go to a local port.

    The receiver that the hook starts is stopped after the test.
    """
    port = free_port()
    env = {
        **configured_env(tmp_path),
        "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
        "OTEL_EXPORTER_OTLP_PROTOCOL": "http/json",
        "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT": f"http://127.0.0.1:{port}/v1/logs",
    }
    yield env, port
    pid_file = tmp_path / "tmp" / "craft-transcripts" / "usage-receiver.pid"
    if pid_file.exists():
        with contextlib.suppress(ProcessLookupError):
            os.kill(int(pid_file.read_text("utf-8")), signal.SIGTERM)


def test_api_request_events_add_tokens(
    tmp_path: Path, project: Path, telemetry_env: tuple[dict[str, str], int]
) -> None:
    """Each API request event of the session counts toward the running segment."""
    env, port = telemetry_env
    run_hook_call(HOOK, cloud_event("UserPromptSubmit", project, prompt="Go."), env)
    run_hook_call(HOOK, cloud_skill_call(project, "craft:build", BUILD_TICKET), env)
    usage = {"input_tokens": 120, "output_tokens": 7, "cache_read_tokens": 50}
    post_logs(port, api_request(SESSION, model=OTEL_MODEL, request_id="r1", **usage))
    post_logs(port, api_request("another-session", model=OTEL_MODEL, input_tokens=9))
    run_hook_call(HOOK, cloud_event("Stop", project), env)
    wait_for_log(tmp_path, lambda text: " uploaded " in text, "no upload")

    segment = metadata(tmp_path)["segments"][0]
    assert segment["model"] == OTEL_MODEL
    assert segment["tokens"] == {
        OTEL_MODEL: {
            "input_tokens": 120,
            "output_tokens": 7,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 50,
        }
    }


def test_no_receiver_for_a_remote_endpoint(
    project: Path, telemetry_env: tuple[dict[str, str], int]
) -> None:
    """An endpoint off this machine gets no receiver: the export goes there."""
    env, port = telemetry_env
    env["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"] = f"http://collector.example:{port}/v1/logs"
    run_hook_call(HOOK, cloud_event("UserPromptSubmit", project, prompt="Go."), env)
    time.sleep(1)

    with socket.socket() as probe:
        assert probe.connect_ex(("127.0.0.1", port)) != 0


def listens(port: int) -> bool:
    """Return whether something listens on a local port, waiting up to 5 seconds."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.1)
    return False


def test_session_start_starts_the_receiver(
    project: Path, telemetry_env: tuple[dict[str, str], int]
) -> None:
    """The receiver runs from the session's start, before its first API request."""
    env, port = telemetry_env
    run_hook_call(HOOK, cloud_event("SessionStart", project), env)

    assert listens(port)


def test_no_receiver_without_telemetry(
    project: Path, telemetry_env: tuple[dict[str, str], int]
) -> None:
    """Without `CLAUDE_CODE_ENABLE_TELEMETRY=1`, the hook starts no receiver."""
    env, port = telemetry_env
    del env["CLAUDE_CODE_ENABLE_TELEMETRY"]
    run_hook_call(HOOK, cloud_event("SessionStart", project), env)
    time.sleep(1)

    assert not listens(port)


def test_telemetry_without_a_visible_endpoint_uses_port_4318(
    project: Path, telemetry_env: tuple[dict[str, str], int]
) -> None:
    """A cloud session hides the OTEL variables from hooks: the default port serves."""
    env, _ = telemetry_env
    del env["OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"]
    del env["OTEL_EXPORTER_OTLP_PROTOCOL"]
    default_port = 4318
    if listens_now(default_port):
        pytest.skip("port 4318 is taken on this machine")
    run_hook_call(HOOK, cloud_event("SessionStart", project), env)

    assert listens(default_port)


def listens_now(port: int) -> bool:
    """Return whether something listens on a local port right now."""
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0
