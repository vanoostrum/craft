# Copyright (C) 2026 Theo van Oostrum
"""Catch Claude Code's OpenTelemetry API request events on this machine.

In a cloud thread session, Claude Code writes no transcript, so the upload hook
has no token counts. Claude Code's OpenTelemetry export has them: each
`claude_code.api_request` event names its model, its tokens, its time, and its
`session.id`, which is the hook event's `session_id`. With telemetry on, and
the logs endpoint on this machine, as `local_port` reads it, the upload hook
calls `start` on each event, from `SessionStart` on. `start` runs this module
as a receiver on that port, once per machine, before the first API request.

The receiver turns each API request event into a reply line in the transcript
format, with the message id `request_id`, and adds it to
`<folder>/<session>.usage.jsonl`. It answers every POST with 200, and ignores
the other events. It writes its process id to `<folder>/usage-receiver.pid`,
and exits cleanly on SIGTERM.

    python3 usage_receiver.py <port> <folder>
"""

import json
import os
import re
import signal
import socket
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, override
from urllib.parse import urlsplit

TELEMETRY_ENV = "CLAUDE_CODE_ENABLE_TELEMETRY"
ENDPOINT_ENV = "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"
DEFAULT_PORT = 4318
PROTOCOL_ENV = "OTEL_EXPORTER_OTLP_PROTOCOL"
JSON_PROTOCOL = "http/json"
LOCAL_HOSTS = ("127.0.0.1", "localhost")
LOGS_PATH = "/v1/logs"
API_REQUEST = "claude_code.api_request"
VALUE_KINDS = ("stringValue", "intValue", "doubleValue", "boolValue")
# The `api_request` attributes, by the usage field of a transcript reply.
USAGE_ATTRIBUTES = {
    "input_tokens": "input_tokens",
    "output_tokens": "output_tokens",
    "cache_creation_input_tokens": "cache_creation_tokens",
    "cache_read_input_tokens": "cache_read_tokens",
}
PID_FILE = "usage-receiver.pid"
USAGE_SUFFIX = "usage.jsonl"

type Record = dict[str, Any]


def safe_name(session: str) -> str:
    """Return a session id as a file name."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", session)


def transcript_time(moment: datetime) -> str:
    """Return a UTC time as Claude Code writes it in a transcript, to the ms."""
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def attribute_values(attributes: object) -> dict[str, object]:
    """Return OTLP JSON attributes as a dict of their plain values."""
    values: dict[str, object] = {}
    for attribute in attributes if isinstance(attributes, list) else []:
        held = attribute.get("value") if isinstance(attribute, dict) else None
        if not isinstance(held, dict):
            continue
        kinds = [kind for kind in VALUE_KINDS if kind in held]
        if kinds:
            values[str(attribute.get("key"))] = held[kinds[0]]
    return values


def whole(value: object) -> int:
    """Return a token count from an attribute value, or 0."""
    try:
        return int(float(str(value)))
    except ValueError:
        return 0


def request_time(values: dict[str, object], record: Record) -> str:
    """Return the time of an API request event, as a transcript writes it."""
    try:
        moment = datetime.fromisoformat(str(values.get("event.timestamp")))
    except ValueError:
        moment = datetime.fromtimestamp(whole(record.get("timeUnixNano")) / 1e9, UTC)
    return transcript_time(moment.astimezone(UTC))


def api_requests(body: object) -> Iterator[Record]:
    """Yield the API request log records of an OTLP JSON logs body."""
    resources = body.get("resourceLogs") if isinstance(body, dict) else None
    for resource in resources if isinstance(resources, list) else []:
        for scope in resource.get("scopeLogs") or []:
            for record in scope.get("logRecords") or []:
                if (record.get("body") or {}).get("stringValue") == API_REQUEST:
                    yield record


def usage_line(record: Record) -> tuple[str, Record]:
    """Return the session of an API request record, and its reply line."""
    values = attribute_values(record.get("attributes"))
    usage = {name: whole(values.get(key)) for name, key in USAGE_ATTRIBUTES.items()}
    message = {
        "id": values.get("request_id"),
        "model": values.get("model"),
        "usage": usage,
    }
    line = {
        "type": "assistant",
        "timestamp": request_time(values, record),
        "message": message,
    }
    return str(values.get("session.id") or "unknown-session"), line


def handler(folder: Path) -> type[BaseHTTPRequestHandler]:
    """Return the request handler that keeps the usage lines in `folder`."""

    class UsageHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                records = list(api_requests(json.loads(body)))
            except ValueError:
                records = []
            for session, line in map(usage_line, records):
                path = folder / f"{safe_name(session)}.{USAGE_SUFFIX}"
                with path.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(line) + "\n")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"{}")

        @override
        def log_message(self, format: str, *args: object) -> None:
            """Log nothing: the receiver runs in the background."""

    return UsageHandler


def local_port() -> int | None:
    """Return the port of the local OTLP JSON logs endpoint, or None for none.

    A cloud session shows the hooks `CLAUDE_CODE_ENABLE_TELEMETRY`, but not the
    `OTEL_*` variables. So with telemetry on and no endpoint in sight, the port
    is the default, 4318. A visible endpoint or protocol must fit the receiver.
    """
    if os.environ.get(TELEMETRY_ENV) != "1":
        return None
    if os.environ.get(PROTOCOL_ENV, JSON_PROTOCOL) != JSON_PROTOCOL:
        return None
    endpoint = os.environ.get(ENDPOINT_ENV, "")
    if not endpoint:
        return DEFAULT_PORT
    parts = urlsplit(endpoint)
    if parts.scheme != "http" or parts.hostname not in LOCAL_HOSTS:
        return None
    if parts.path != LOGS_PATH or parts.port is None:
        return None
    return parts.port


def start(folder: Path) -> None:
    """Start the receiver on the local endpoint's port, unless one runs there."""
    port = local_port()
    if port is None:
        return
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            return
    subprocess.Popen(  # noqa: S603 - starts this module as the receiver.
        [sys.executable, __file__, str(port), str(folder)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def stop(_signal: int, _frame: object) -> None:
    """Exit cleanly, so that exit handlers run."""
    sys.exit(0)


def serve(port: int, folder: Path) -> None:
    """Run the receiver; return at once when the port is taken."""
    try:
        server = HTTPServer(("127.0.0.1", port), handler(folder))
    except OSError:
        return
    signal.signal(signal.SIGTERM, stop)
    (folder / PID_FILE).write_text(str(os.getpid()), "utf-8")
    server.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]), Path(sys.argv[2]))
