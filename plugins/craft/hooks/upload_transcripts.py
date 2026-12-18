# Copyright (C) 2026 Theo van Oostrum
"""Stop, SubagentStop, and SessionEnd hook: copy transcripts to Google Cloud Storage.

The transcripts are for evaluating and improving the craft steps, so the hook
uploads only a session that runs a step: a call of a step skill, as `STEPS`
in `transcript_lines.py` lists them, as a Skill call or as a slash command
that the owner types. Such a session uploads in full, from its first
line. Other craft skills, such as `craft:rules`, are no step.

`CRAFT_GCS_BUCKET` names the bucket. The hook signs in to Google Cloud in one
of two ways, and does nothing when neither is there:

- In a cloud session, a "GCP access token" network secret for
  `storage.googleapis.com` lets the proxy add the access token. The sandbox
  marks this with `CLOUDSDK_AUTH_ACCESS_TOKEN=proxy-injected`. The key never
  enters the container.
- Elsewhere, `CRAFT_GCS_KEY` holds a service account key, as JSON or base64
  JSON.

The hook returns at once and uploads in a background process, so a turn does
not wait for Google Cloud. Each upload writes the whole session to the same
folder, so the bucket always holds the latest state:

    gs://<bucket>/<owner>/<repo>/sessions/<session id>/
        session.jsonl.gz
        subagents/<agent>.jsonl.gz
        metadata.json

`<owner>/<repo>` is the last two path segments of the `origin` remote URL of
the session's repo: the first working directory in the transcript that is
inside a git repo with such a remote. It comes from the transcript, not from
the hook's own directory, so every upload of a session goes to one folder. A
session without such a repo goes to `no-repo/`. `metadata.json` has the same
value in `repo`, and the branch of that repo in `branch`.

`metadata.json` splits the session into segments, as `transcript_segments.py`
describes. Each segment also has:

- `craft_version`: the `version` in the `.claude-plugin/plugin.json` of the
  plugin that holds this hook, at the first upload that saw the segment. The
  hook stores it per session in its temp folder, keyed by the segment's step
  and start, so a release during a session does not change earlier segments.
  It is null while the version is not known; only a known version is stored.

- A Stop upload is skipped when the last upload of the session is less than
  `CRAFT_GCS_STOP_INTERVAL` seconds old (default 300). SubagentStop and
  SessionEnd always upload.
- One upload per session runs at a time. The next one waits for it.
- The gzip files have a fixed timestamp, so an unchanged file has the same
  bytes, and `gcloud storage rsync` skips it.

Secret environment values are replaced before upload. The background process
logs each upload, or its error, to `craft-transcripts/upload.log` in the
temp folder.

The service account needs only the Storage Object User role on the bucket.

In a cloud thread session, Claude Code runs the model outside the container and
writes no transcript file: the event's `transcript_path` is empty. There the
hook keeps its own record of the session's main thread, in the transcript
format, as `<session>.jsonl` in its temp folder:

- `UserPromptSubmit`: a `user` line with the prompt, so typed step commands
  and waiting time count.
- `PostToolUse` of a `Skill` call: an `assistant` line with the call, so the
  call starts its segment. A subagent's call, an event with `agent_id`, is
  left out, as it is in a main transcript.
- `Stop` and `SessionEnd`: a `system` line, so the last segment ends there.
  It starts no record: a record starts with a prompt or a Skill call.

Each line has the time and the event's `cwd`. The upload uses the record as the
session transcript when the event's transcript is not a file. When neither is
there, the log says `skipped <id>: no transcript at <path>`.

The record has no replies. Claude Code's OpenTelemetry export brings them back:
when `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` is an `http://` URL on `127.0.0.1` or
`localhost` with the path `/v1/logs`, and its protocol is `http/json`, the
hook starts a receiver on that port, once per container. The receiver turns
each `claude_code.api_request` event into a reply line, with its model, its
tokens, and its time, in `<session>.usage.jsonl` in the temp folder, keyed by
the event's `session.id`. The upload adds these lines to the record, so the
segments get their tokens and model. A subagent's requests count toward the
segment that runs at their time, because the event does not name the
subagent.

The re-process command, `reprocess_transcripts.py` next to this hook, rebuilds
`metadata.json` of stored sessions with the same segment code
(`craft_segments` and `metadata_json` in `transcript_segments.py`), for
sessions that an older hook uploaded.
"""

import base64
import binascii
import contextlib
import fcntl
import gzip
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, override
from urllib.parse import urlsplit

from transcript_lines import entries
from transcript_segments import Segment, craft_segments, metadata_json

BUCKET_ENV = "CRAFT_GCS_BUCKET"
KEY_ENV = "CRAFT_GCS_KEY"
TOKEN_ENV = "CLOUDSDK_AUTH_ACCESS_TOKEN"  # noqa: S105 - a variable name.
PROXY_TOKEN = "proxy-injected"  # noqa: S105 - a marker, not a secret.
INTERVAL_ENV = "CRAFT_GCS_STOP_INTERVAL"
DEFAULT_STOP_INTERVAL = 300.0
UPLOAD_FLAG = "--upload"
RECEIVE_FLAG = "--receive"
ENDPOINT_ENV = "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"
LOCAL_HOSTS = ("127.0.0.1", "localhost")
LOGS_PATH = "/v1/logs"
API_REQUEST = "claude_code.api_request"
# The `api_request` attributes, by the usage field of a transcript reply.
USAGE_ATTRIBUTES = {
    "input_tokens": "input_tokens",
    "output_tokens": "output_tokens",
    "cache_creation_input_tokens": "cache_creation_tokens",
    "cache_read_input_tokens": "cache_read_tokens",
}
PLUGIN_JSON = Path(__file__).resolve().parents[1] / ".claude-plugin" / "plugin.json"
NO_REPO = "no-repo"
SCP_URL = re.compile(r"^[^/:]+:")
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.IGNORECASE)
MIN_SECRET_LENGTH = 8
# The events that start an upload; the other events only add to the record.
UPLOAD_EVENTS = ("Stop", "SubagentStop", "SessionEnd")
# The events whose record line ends the last segment.
RECORD_END_EVENTS = ("Stop", "SessionEnd")


def state_dir() -> Path:
    """Return the folder for the log, the locks, and the last upload times."""
    folder = Path(tempfile.gettempdir()) / "craft-transcripts"
    folder.mkdir(exist_ok=True)
    return folder


def setting(name: str) -> str:
    """Return a `CRAFT_GCS_*` variable, or "" when it is not set."""
    return os.environ.get(name, "")


def git(cwd: str, *args: str) -> str:
    """Return the output of a git command, or "" when it fails."""
    result = subprocess.run(  # noqa: S603 - runs git with fixed commands.
        ["git", "-C", cwd, *args],  # noqa: S607 - git is on PATH in every session.
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def owner_repo(url: str) -> str | None:
    """Return `<owner>/<repo>` from the last two path segments of a remote URL.

    The host, a port, and user info are not part of the path, so a token in the
    URL never becomes the folder. Works for URLs with a scheme, such as HTTPS
    and proxy URLs with more segments in front, for the SSH form
    `git@host:owner/repo.git`, and for local paths. Returns None when the path
    has fewer than two segments.
    """
    url = url.strip()
    if "://" in url:
        path = urlsplit(url).path
    elif SCP_URL.match(url):
        path = url.split(":", 1)[1]
    else:
        path = url
    parts = [part for part in path.split("/") if part]
    if len(parts) < 2:  # noqa: PLR2004 - an owner and a repo.
        return None
    return f"{parts[-2]}/{parts[-1].removesuffix('.git')}"


@dataclass
class Repo:
    """The repo a session works in: its `<owner>/<repo>` and its checkout."""

    name: str
    toplevel: str | None


def session_repo(path: Path) -> Repo:
    """Return the first repo with an `origin` remote in the transcript's cwds."""
    seen: set[str] = set()
    for entry in entries(path):
        cwd = entry.get("cwd")
        if not isinstance(cwd, str) or cwd in seen:
            continue
        seen.add(cwd)
        toplevel = git(cwd, "rev-parse", "--show-toplevel")
        name = owner_repo(git(cwd, "remote", "get-url", "origin")) if toplevel else None
        if name is not None:
            return Repo(name, toplevel)
    return Repo(NO_REPO, None)


def secrets() -> dict[str, str]:
    """Return the environment values that look like secrets, by name."""
    return {
        name: value
        for name, value in os.environ.items()
        if SECRET_NAME.search(name)
        and len(value) >= MIN_SECRET_LENGTH
        and value != PROXY_TOKEN
    }


def redact(text: str, values: dict[str, str]) -> str:
    """Replace each secret value in `text` with its variable name."""
    for name, value in sorted(values.items(), key=lambda item: -len(item[1])):
        text = text.replace(value, f"[redacted:{name}]")
    return text


def key_json(raw: str) -> str:
    """Return the service account key as JSON, decoding base64 if needed."""
    if raw.lstrip().startswith("{"):
        return raw
    try:
        return base64.b64decode(raw, validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return raw


def transcripts(transcript: Path) -> dict[str, Path]:
    """Return the session transcript and its subagent transcripts, by upload name."""
    found = {"session.jsonl": transcript} if transcript.is_file() else {}
    folder = transcript.with_suffix("")
    if folder.is_dir():
        for pattern in ("*.jsonl", "*.meta.json"):
            for path in sorted(folder.rglob(pattern)):
                found[str(path.relative_to(folder))] = path
    return found


def plugin_version() -> str | None:
    """Return the `version` in the plugin's `plugin.json`, or None if unknown."""
    try:
        manifest = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = manifest.get("version") if isinstance(manifest, dict) else None
    return version if isinstance(version, str) else None


def add_versions(segments: list[Segment], session: str) -> None:
    """Give each segment the craft version of the first upload that saw it.

    The versions are stored per session, keyed by each segment's step and start,
    so a release during a session does not change earlier segments. Only a
    known version is stored, so a segment uploaded with an unknown version gets
    the version of a later upload.
    """
    store = session_file(session, "versions")
    try:
        stored = json.loads(store.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    current = plugin_version()
    for segment in segments:
        key = json.dumps([segment.step, segment.started_at])
        known = stored.get(key)
        segment.craft_version = known if isinstance(known, str) else current
        if segment.craft_version is not None:
            stored[key] = segment.craft_version
    store.write_text(json.dumps(stored), encoding="utf-8")


class NoTranscriptError(Exception):
    """The session has no transcript file and no record; the message is its path."""


class NoStepError(Exception):
    """The session ran no craft step."""


def transcript_time(moment: datetime) -> str:
    """Return a UTC time as Claude Code writes it in a transcript, to the ms."""
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def recorded_line(event: dict[str, Any]) -> dict[str, Any] | None:
    """Return the record line of a cloud session's event, or None for no line."""
    name = event.get("hook_event_name")
    line: dict[str, Any] = {
        "timestamp": transcript_time(datetime.now(UTC)),
        "cwd": event.get("cwd"),
    }
    if event.get("agent_id"):
        return None
    if name == "UserPromptSubmit":
        return {**line, "type": "user", "message": {"content": event.get("prompt")}}
    if name == "PostToolUse" and event.get("tool_name") == "Skill":
        call = {
            "type": "tool_use",
            "id": event.get("tool_use_id"),
            "name": "Skill",
            "input": event.get("tool_input") or {},
        }
        return {**line, "type": "assistant", "message": {"content": [call]}}
    if name in RECORD_END_EVENTS:
        return {**line, "type": "system", "subtype": str(name)}
    return None


def record(event: dict[str, Any]) -> None:
    """Add the event to the session's record, when the session has no transcript."""
    if Path(event.get("transcript_path") or "").is_file():
        return
    line = recorded_line(event)
    if line is None:
        return
    path = session_file(str(event.get("session_id") or "unknown-session"), "jsonl")
    if line["type"] == "system" and not path.is_file():
        return
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(line) + "\n")


def attribute_values(attributes: object) -> dict[str, object]:
    """Return OTLP JSON attributes as a dict of their plain values."""
    values: dict[str, object] = {}
    for attribute in attributes if isinstance(attributes, list) else []:
        if not isinstance(attribute, dict) or not isinstance(
            attribute.get("value"), dict
        ):
            continue
        held = attribute["value"]
        for kind in ("stringValue", "intValue", "doubleValue", "boolValue"):
            if kind in held:
                values[str(attribute.get("key"))] = held[kind]
    return values


def whole(value: object) -> int:
    """Return a token count from an attribute value, or 0."""
    try:
        return int(float(str(value)))
    except ValueError:
        return 0


def request_time(values: dict[str, object], record: dict[str, Any]) -> str:
    """Return the time of an API request event, as a transcript writes it."""
    try:
        moment = datetime.fromisoformat(str(values.get("event.timestamp")))
    except ValueError:
        nanos = whole(record.get("timeUnixNano"))
        moment = datetime.fromtimestamp(nanos / 1e9, UTC)
    return transcript_time(moment.astimezone(UTC))


def usage_lines(body: object) -> list[tuple[str, dict[str, Any]]]:
    """Return the session and reply line of each API request event in an OTLP body."""
    found = []
    resources = body.get("resourceLogs") if isinstance(body, dict) else None
    for resource in resources if isinstance(resources, list) else []:
        for scope in resource.get("scopeLogs") or []:
            for record in scope.get("logRecords") or []:
                if (record.get("body") or {}).get("stringValue") != API_REQUEST:
                    continue
                values = attribute_values(record.get("attributes"))
                usage = {
                    name: whole(values.get(attribute))
                    for name, attribute in USAGE_ATTRIBUTES.items()
                }
                message = {
                    "id": values.get("request_id") or f"otel-{len(found)}",
                    "model": values.get("model"),
                    "usage": usage,
                }
                line = {
                    "type": "assistant",
                    "timestamp": request_time(values, record),
                    "message": message,
                }
                found.append((str(values.get("session.id") or "unknown-session"), line))
    return found


class UsageHandler(BaseHTTPRequestHandler):
    """Take OTLP JSON logs, and keep the API request events per session."""

    def do_POST(self) -> None:
        """Store the API request events of the body, and answer 200."""
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            lines = usage_lines(json.loads(body))
        except ValueError:
            lines = []
        for session, line in lines:
            with session_file(session, "usage.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    @override
    def log_message(self, format: str, *args: object) -> None:
        """Log nothing: the receiver runs in the background."""


def local_port() -> int | None:
    """Return the port of a local OTLP JSON logs endpoint, or None for another."""
    if os.environ.get("OTEL_EXPORTER_OTLP_PROTOCOL") != "http/json":
        return None
    parts = urlsplit(os.environ.get(ENDPOINT_ENV, ""))
    if parts.scheme != "http" or parts.hostname not in LOCAL_HOSTS:
        return None
    if parts.path != LOGS_PATH or parts.port is None:
        return None
    return parts.port


def start_receiver() -> None:
    """Start the usage receiver on the local endpoint's port, unless it runs."""
    port = local_port()
    if port is None:
        return
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            return
    subprocess.Popen(  # noqa: S603 - starts this hook again as the receiver.
        [sys.executable, __file__, RECEIVE_FLAG, str(port)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def receive(port: int) -> None:
    """Run the usage receiver; a second one exits when the port is taken."""
    try:
        server = HTTPServer(("127.0.0.1", port), UsageHandler)
    except OSError:
        return
    (state_dir() / "usage-receiver.pid").write_text(str(os.getpid()), "utf-8")
    server.serve_forever()


def with_usage(record_path: Path, session: str, work: Path) -> Path:
    """Return the record with the session's received replies added, in `work`."""
    usage = session_file(session, "usage.jsonl")
    if not usage.is_file():
        return record_path
    joined = work / "session.jsonl"
    joined.write_text(
        record_path.read_text(encoding="utf-8") + usage.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return joined


def session_transcript(event: dict[str, Any]) -> Path:
    """Return the event's transcript file, else the session's record.

    Raise `NoTranscriptError` with the event's path when neither is a file.
    """
    given = event.get("transcript_path") or ""
    if Path(given).is_file():
        return Path(given)
    recorded = session_file(str(event.get("session_id") or "unknown-session"), "jsonl")
    if recorded.is_file():
        return recorded
    raise NoTranscriptError(given or "(none)")


def stage(event: dict[str, Any], out: Path) -> str:
    """Write the gzipped transcripts and metadata to `out`. Return the prefix.

    Raise `NoTranscriptError` or `NoStepError`, and write nothing, when the
    session has no transcript or ran no craft step.
    """
    session = event.get("session_id") or "unknown-session"
    transcript = session_transcript(event)
    if transcript == session_file(str(session), "jsonl"):
        transcript = with_usage(transcript, str(session), out.parent)
    repo = session_repo(transcript)
    branch = (
        "" if repo.toplevel is None else git(repo.toplevel, "branch", "--show-current")
    )
    segments = craft_segments(transcript, branch)
    if segments is None:
        raise NoStepError
    add_versions(segments, str(session))
    values = secrets()
    for name, path in transcripts(transcript).items():
        target = out / f"{name}.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8", errors="replace")
        target.write_bytes(gzip.compress(redact(text, values).encode(), mtime=0))
    (out / "metadata.json").write_text(
        metadata_json(
            repo=repo.name,
            branch=branch,
            session=session,
            segments=segments,
            event=event.get("hook_event_name"),
            uploaded_at=datetime.now(UTC).isoformat(),
        )
    )
    return f"{repo.name}/sessions/{session}"


def proxy_auth() -> bool:
    """Return whether the cloud sandbox's proxy adds the Google access token."""
    return os.environ.get(TOKEN_ENV, "") == PROXY_TOKEN


def gcloud(config: Path, *args: str, keep_token: bool) -> bytes:
    """Run gcloud with its own config folder, and return its output.

    The own config folder keeps the user's login as it is.

    With a service account key, the sandbox's `CLOUDSDK_AUTH_ACCESS_TOKEN` is
    dropped, because it would override the key.
    """
    env = {
        name: value
        for name, value in os.environ.items()
        if keep_token or name != TOKEN_ENV
    }
    env["CLOUDSDK_CONFIG"] = str(config)
    return subprocess.run(  # noqa: S603 - runs gcloud with fixed commands.
        ["gcloud", *args, "--quiet"],  # noqa: S607 - gcloud is found on PATH.
        env=env,
        check=True,
        capture_output=True,
    ).stdout


def sign_in(work: Path) -> tuple[Path, bool]:
    """Sign gcloud in with the service account key, if there is one.

    Return gcloud's config folder in `work`, and whether gcloud keeps the
    proxy's access token: only without a key.
    """
    config = work / "gcloud"
    raw_key = setting(KEY_ENV)
    if raw_key:
        key = work / "key.json"
        key.write_text(key_json(raw_key), encoding="utf-8")
        key.chmod(0o600)
        gcloud(
            config,
            "auth",
            "activate-service-account",
            f"--key-file={key}",
            keep_token=False,
        )
    return config, not raw_key


def upload(event: dict[str, Any]) -> None:
    """Stage the session and copy it to the bucket."""
    bucket = setting(BUCKET_ENV)
    with tempfile.TemporaryDirectory(prefix="craft-transcripts-") as tmp:
        work = Path(tmp)
        out = work / "out"
        out.mkdir()
        prefix = stage(event, out)
        config, keep_token = sign_in(work)
        gcloud(
            config,
            "storage",
            "rsync",
            str(out),
            f"gs://{bucket}/{prefix}",
            "--recursive",
            keep_token=keep_token,
        )


def log(message: str) -> None:
    """Append a line to the upload log."""
    with (
        contextlib.suppress(OSError),
        (state_dir() / "upload.log").open("a", encoding="utf-8") as file,
    ):
        file.write(f"{datetime.now(UTC).isoformat()} {message}\n")


def session_file(session: str, suffix: str) -> Path:
    """Return a state file of one session."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session)
    return state_dir() / f"{safe}.{suffix}"


def recently_uploaded(session: str) -> bool:
    """Return whether the session's last upload is newer than the Stop interval."""
    try:
        interval = float(setting(INTERVAL_ENV) or DEFAULT_STOP_INTERVAL)
        last = float(session_file(session, "last").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return time.time() - last < interval


def upload_locked(event: dict[str, Any]) -> None:
    """Upload under the session's lock, and log the result."""
    session = str(event.get("session_id") or "unknown-session")
    with session_file(session, "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            upload(event)
        except NoTranscriptError as error:
            log(f"skipped {session}: no transcript at {error}")
            return
        except NoStepError:
            log(f"skipped {session}: no craft step")
            return
        except (OSError, subprocess.CalledProcessError) as error:
            detail = getattr(error, "stderr", b"") or b""
            log(f"failed {session}: {error} {detail.decode()[-500:]}")
            return
        session_file(session, "last").write_text(str(time.time()), encoding="utf-8")
        log(f"uploaded {session} ({event.get('hook_event_name')})")


def main() -> None:
    """Start a background upload, or run it when called with the upload flag."""
    if not setting(BUCKET_ENV):
        return
    if not (setting(KEY_ENV) or proxy_auth()):
        return
    if sys.argv[1:2] == [RECEIVE_FLAG]:
        receive(int(sys.argv[2]))
        return
    if sys.argv[1:2] == [UPLOAD_FLAG]:
        upload_locked(json.loads(sys.argv[2]))
        return
    event = json.load(sys.stdin)
    record(event)
    start_receiver()
    if event.get("hook_event_name") not in UPLOAD_EVENTS:
        return
    session = str(event.get("session_id") or "unknown-session")
    if event.get("hook_event_name") == "Stop" and recently_uploaded(session):
        return
    subprocess.Popen(  # noqa: S603 - starts this hook again in the background.
        [sys.executable, __file__, UPLOAD_FLAG, json.dumps(event)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


if __name__ == "__main__":
    main()
