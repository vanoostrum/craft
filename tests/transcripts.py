# Copyright (C) 2026 Theo van Oostrum
"""Transcript builders and hook helpers for the tests of craft's hooks.

The tests of the upload hook, the re-process, release metrics, and the Skill
hooks build their transcripts and run their hooks with these helpers. A fake
`gcloud` on `PATH` stands in for Google Cloud. Its bucket is a local folder, so
the tests can read what would land in the bucket.
"""

import json
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from tests.helpers import ROOT, git, run_python

HOOKS = ROOT / "plugins" / "craft" / "hooks"
HOOKS_JSON = HOOKS / "hooks.json"
HOOK = HOOKS / "upload_transcripts.py"
BSTACK_HOOK = HOOKS / "require_bstack.py"
SESSION = "0b1c2d3e-session"
SECRET = "sk-test-0123456789abcdef"  # noqa: S105 - a fake secret to redact.
KEY = {"type": "service_account", "client_email": "factory@example.iam"}
BUCKET = "factory-logs"
OPUS = "claude-opus"
SONNET = "claude-sonnet"

FAKE_GCLOUD = r"""#!/bin/sh
echo "$* token=${CLOUDSDK_AUTH_ACCESS_TOKEN:-none}" >> "$FAKE_GCLOUD_LOG"
# A call whose arguments hold `$FAKE_GCLOUD_FAIL` fails, as a bucket error does.
if [ -n "$FAKE_GCLOUD_FAIL" ]; then
  case "$*" in *"$FAKE_GCLOUD_FAIL"*)
    echo "ERROR: (gcloud) fake failure" >&2; exit 1 ;;
  esac
fi
# The bucket answers only on the host where the cloud proxy adds its token.
case "$1 $CLOUDSDK_API_ENDPOINT_OVERRIDES_STORAGE" in
"storage https://www.googleapis.com/"*) ;;
storage*) echo "ERROR: (gcloud) 401: wrong bucket host" >&2; exit 1 ;;
esac
root="$FAKE_BUCKET_ROOT"
case "$1 $2" in
"storage rsync")
  case "$3" in
  gs://*) mkdir -p "$4" && cp -R "$root/${3#gs://}"/. "$4"/ ;;
  *) dest="$root/${4#gs://}" && mkdir -p "$dest" && cp -R "$3"/. "$dest"/ ;;
  esac ;;
"storage ls")
  # Only the form `gs://<bucket>/**`: every object of the bucket.
  folder="$root/${3#gs://}" && folder="${folder%/\*\*}"
  [ -d "$folder" ] || { echo "ERROR: $3 matched no objects" >&2; exit 1; }
  find "$folder" -type f | sort | sed "s|^$root/|gs://|" ;;
"storage cat")
  shift 2
  for url in "$@"; do
    case "$url" in gs://*) cat "$root/${url#gs://}" || exit 1 ;; esac
  done ;;
"storage cp")
  dest="$root/${4#gs://}" && mkdir -p "$(dirname "$dest")" && cp "$3" "$dest" ;;
esac
"""


BASE = datetime(2026, 11, 2, 10, tzinfo=UTC)
SECOND = 1 / 60  # One second, in the minutes that the builders take.


def stamp(minute: float) -> str:
    """Return a transcript timestamp `minute` minutes after 10:00, to the ms."""
    moment = BASE + timedelta(milliseconds=round(minute * 60000))
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def reply(
    minute: float, message_id: str, model: str, tokens: int, *content: dict[str, Any]
) -> dict[str, Any]:
    """Return an assistant line with its token usage."""
    usage = {
        "input_tokens": tokens,
        "output_tokens": 1,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }
    return {
        "type": "assistant",
        "timestamp": stamp(minute),
        "message": {
            "id": message_id,
            "model": model,
            "usage": usage,
            "content": list(content),
        },
    }


def skill_block(name: str, args: str = "") -> dict[str, Any]:
    """Return a Skill tool call block."""
    return {
        "type": "tool_use",
        "id": f"call-{name}",
        "name": "Skill",
        "input": {"skill": name, "args": args},
    }


def skill_call(name: str) -> dict[str, Any]:
    """Return a transcript entry in which the assistant calls the Skill tool."""
    return {"type": "assistant", "message": {"content": [skill_block(name)]}}


def slash_command(name: str, minute: float = 0, args: str = "") -> dict[str, Any]:
    """Return the user line that Claude Code writes for a typed slash command."""
    text = (
        f"<command-message>{name}</command-message>\n"
        f"<command-name>/{name}</command-name>\n"
        f"<command-args>{args}</command-args>"
    )
    return {"type": "user", "timestamp": stamp(minute), "message": {"content": text}}


def write_jsonl(path: Path, lines: list[dict[str, Any]]) -> None:
    """Write transcript lines to a file."""
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), "utf-8")


def git_repo(path: Path, branch: str, origin: str | None) -> Path:
    """Create a git checkout at `path` on `branch`, with an `origin` remote."""
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", branch)
    if origin is not None:
        git(path, "remote", "add", "origin", origin)
    return path


def in_dir(cwd: Path, line: dict[str, Any]) -> dict[str, Any]:
    """Return a transcript line with the working directory Claude Code records."""
    return {**line, "cwd": str(cwd)}


def fake_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    """Return an environment whose `gcloud` is the fake one."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    gcloud = bin_dir / "gcloud"
    gcloud.write_text(FAKE_GCLOUD, encoding="utf-8")
    gcloud.chmod(0o755)
    temp = tmp_path / "tmp"
    temp.mkdir(exist_ok=True)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("CRAFT_GCS_", "SOUS_GCS_"))
    }
    env.update(
        PATH=f"{bin_dir}{os.pathsep}{env['PATH']}",
        TMPDIR=str(temp),
        FAKE_GCLOUD_LOG=str(gcloud_log(tmp_path)),
        FAKE_BUCKET_ROOT=str(bucket(tmp_path).parent),
        OPENAI_API_KEY=SECRET,
        CLOUDSDK_AUTH_ACCESS_TOKEN="proxy-injected",  # noqa: S106 - as in the sandbox.
        **extra,
    )
    return env


def configured_env(tmp_path: Path, key: str = json.dumps(KEY)) -> dict[str, str]:
    """Return an environment with a bucket and a service account key."""
    return fake_env(tmp_path, CRAFT_GCS_BUCKET=BUCKET, CRAFT_GCS_KEY=key)


def versioned_env(tmp_path: Path) -> dict[str, str]:
    """Return a configured environment where every Stop uploads."""
    return {**configured_env(tmp_path), "CRAFT_GCS_STOP_INTERVAL": "0"}


def run_hook_call(
    hook: Path, call: dict[str, Any], env: dict[str, str] | None = None
) -> str:
    """Run `hook` as Claude Code does, with `call` on stdin; return its output.

    A hook that fails raises, so a crash never reads as an empty "allowed" output.
    """
    result = run_python(hook, input=json.dumps(call), env=env, check=True, timeout=10)
    return result.stdout


def run_hook(
    env: dict[str, str],
    transcript: Path,
    cwd: Path,
    event: str = "Stop",
    hook: Path = HOOK,
) -> None:
    """Run the upload hook, or another session hook, on a transcript."""
    payload = {
        "session_id": SESSION,
        "transcript_path": str(transcript),
        "cwd": str(cwd),
        "hook_event_name": event,
    }
    run_hook_call(hook, payload, env)


def run_skill_hook(
    hook: Path, tmp_path: Path, skill_name: str, entries: list[dict[str, Any]]
) -> str:
    """Run a Skill hook on a call of `skill_name` after `entries`; return output."""
    transcript = tmp_path / "session.jsonl"
    write_jsonl(transcript, entries)
    call = {"tool_input": {"skill": skill_name}, "transcript_path": str(transcript)}
    return run_hook_call(hook, call)


def hook_commands(event: str, matcher: str | None = None) -> list[str]:
    """Return the commands that `hooks.json` runs on `event`, in order.

    With `matcher`, only the commands of the groups with that matcher.
    """
    groups = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"][event]
    return [
        hook["command"]
        for group in groups
        if matcher is None or group.get("matcher") == matcher
        for hook in group["hooks"]
    ]


def upload_log(tmp_path: Path) -> str:
    """Return the text of the upload hook's log, or "" before its first entry."""
    log = tmp_path / "tmp" / "craft-transcripts" / "upload.log"
    return log.read_text("utf-8") if log.exists() else ""


def wait_for_log(tmp_path: Path, done: Callable[[str], bool], message: str) -> str:
    """Wait until `done` holds for the upload log, and return the log.

    Fail with `message` when the log shows a failed upload, or after 20 seconds.
    """
    deadline = time.monotonic() + 20
    while True:
        text = upload_log(tmp_path)
        if done(text):
            return text
        if " failed " in text or time.monotonic() > deadline:
            pytest.fail(f"{message}: {text!r}")
        time.sleep(0.1)


def upload_session(  # noqa: PLR0913 - a hook run and its options.
    tmp_path: Path,
    transcript: Path,
    cwd: Path,
    *,
    env: dict[str, str] | None = None,
    event: str = "Stop",
    hook: Path = HOOK,
) -> None:
    """Run the upload hook on a transcript, and wait for the upload it starts.

    `env` defaults to `configured_env`. The wait ends when the log holds one more
    upload than before the run, so a second upload waits for its own upload.
    """
    before = upload_log(tmp_path).count(" uploaded ")
    if env is None:
        env = configured_env(tmp_path)
    run_hook(env, transcript, cwd, event, hook)
    wait_for_log(
        tmp_path,
        lambda text: text.count(" uploaded ") > before,
        "the upload did not finish",
    )


def gcloud_log(tmp_path: Path) -> Path:
    """Return the path of the log that the fake `gcloud` writes."""
    return tmp_path / "gcloud.log"


def gcloud_calls(tmp_path: Path) -> list[str]:
    """Return the fake `gcloud` calls so far, one line each, or [] for none."""
    log = gcloud_log(tmp_path)
    return log.read_text("utf-8").splitlines() if log.exists() else []


def bucket(tmp_path: Path) -> Path:
    """Return the local folder of the fake bucket."""
    return tmp_path / "gcs" / BUCKET


def read_metadata(folder: Path) -> dict[str, Any]:
    """Return the `metadata.json` of a session folder in the fake bucket."""
    return json.loads((folder / "metadata.json").read_text("utf-8"))


def write_metadata(folder: Path, data: dict[str, Any]) -> None:
    """Write the `metadata.json` of a session folder in the fake bucket."""
    (folder / "metadata.json").write_text(json.dumps(data), "utf-8")


def session_folder(tmp_path: Path, repo: str = "vanoostrum/librag") -> Path:
    """Return the session's folder in the fake bucket."""
    return bucket(tmp_path) / repo / "sessions" / SESSION


def metadata(tmp_path: Path, repo: str = "vanoostrum/librag") -> dict[str, Any]:
    """Return the uploaded metadata of the session."""
    return read_metadata(session_folder(tmp_path, repo))


def tokens(model: str, input_tokens: int, replies: int) -> dict[str, dict[str, int]]:
    """Return the expected token totals of one model."""
    return {
        model: {
            "input_tokens": input_tokens,
            "output_tokens": replies,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
        }
    }


PLAN = "CRAFT-40"
A = "CRAFT-41"
B = "CRAFT-42"
SAVE_ISSUE = "mcp__Linear__save_issue"


def tool_call(
    minute: float, call_id: str, name: str, tool_input: dict[str, Any]
) -> dict[str, Any]:
    """Return an assistant line that calls a tool, such as a Linear tool."""
    block = {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}
    return reply(minute, f"r-{call_id}", OPUS, 1, block)


def call_result(
    minute: float, call_id: str, result: dict[str, Any] | str, *, error: bool = False
) -> dict[str, Any]:
    """Return the user line with a tool's result, as a text block of JSON."""
    text = result if isinstance(result, str) else json.dumps(result)
    block: dict[str, Any] = {
        "type": "tool_result",
        "tool_use_id": call_id,
        "content": [{"type": "text", "text": text}],
    }
    if error:
        block["is_error"] = True
    return {"type": "user", "timestamp": stamp(minute), "message": {"content": [block]}}


def move(  # noqa: PLR0913 - a move and its result, with their options.
    minute: float,
    ticket: str,
    state: str,
    *,
    result_id: str | None = None,
    error: bool = False,
    name: str = SAVE_ISSUE,
) -> list[dict[str, Any]]:
    """Return a Linear call that moves a ticket, and its result a minute later."""
    call_id = f"move-{minute}"
    result = {"id": result_id or ticket, "status": state}
    return [
        tool_call(minute, call_id, name, {"id": ticket, "state": state}),
        call_result(minute + 1, call_id, result, error=error),
    ]


def prompt(minute: float, text: str = "Go on.") -> dict[str, Any]:
    """Return a prompt that the owner, or `craft:next`, types, or a wake."""
    return {"type": "user", "timestamp": stamp(minute), "message": {"content": text}}


def uploaded_segments(
    tmp_path: Path, session: Path, project: Path
) -> list[dict[str, Any]]:
    """Run the hook on a session, and return the uploaded segments."""
    upload_session(tmp_path, session, project)
    return metadata(tmp_path)["segments"]


def session_with(
    tmp_path: Path, project: Path, lines: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Write `lines` as a session in the project, and return its uploaded segments."""
    session = tmp_path / "session.jsonl"
    write_jsonl(session, [in_dir(project, lines[0]), *lines[1:]])
    return uploaded_segments(tmp_path, session, project)


SCOUT_CALL = {
    "type": "tool_use",
    "id": "call-scout",
    "name": "Agent",
    "input": {"description": "spec scout"},
}

# The segments of `one_shot_spec_lines`: each ticket's span between its moves,
# and the work in between, which goes to the plan.
ONE_SHOT_SEGMENTS = [
    ("spec", PLAN),
    ("spec", A),
    ("spec", PLAN),
    ("next", PLAN),
    ("spec", B),
]


def one_shot_spec_lines(*, scout: bool = False) -> list[dict[str, Any]]:
    """Return a one-shot spec session of PLAN: A from 10:02 to 10:07, B from 10:10.

    With `scout`, A's span holds a spec scout `Agent` call and its result, which
    link the subagent `s1`.
    """
    scout_lines = [
        reply(4, "m4", OPUS, 30, SCOUT_CALL),
        {
            "type": "user",
            "timestamp": stamp(6),
            "toolUseResult": {"agentId": "s1"},
            "message": {
                "content": [{"type": "tool_result", "tool_use_id": "call-scout"}]
            },
        },
    ]
    return [
        prompt(0, f"Run craft:spec on the one-shot plan {PLAN}."),
        reply(1, "m1", OPUS, 1, skill_block("craft:spec")),
        *move(2, A, "Specifying"),
        *(scout_lines if scout else []),
        *move(7, A, "Ready to build"),
        reply(9, "m9", OPUS, 5, skill_block("craft:next")),
        *move(10, B, "Specifying"),
        reply(12, "m12", OPUS, 7, {"type": "text", "text": "Grill B."}),
    ]


def cloud_event(event: str, cwd: Path, **fields: object) -> dict[str, Any]:
    """Return a hook event of a cloud thread session, which has no transcript file."""
    return {
        "session_id": SESSION,
        "transcript_path": "",
        "cwd": str(cwd),
        "hook_event_name": event,
        **fields,
    }


def cloud_skill_call(
    cwd: Path, skill: str, args: str = "", **fields: object
) -> dict[str, Any]:
    """Return the PostToolUse event of a Skill call in a cloud thread session."""
    return cloud_event(
        "PostToolUse",
        cwd,
        tool_name="Skill",
        tool_use_id=f"call-{skill}",
        tool_input={"skill": skill, "args": args},
        tool_response={"success": True},
        **fields,
    )
