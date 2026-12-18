# Copyright (C) 2026 Theo van Oostrum
"""`craft uploads check`: each ticket run of a day uploaded its transcript.

A ticket run of a day is a ticket of the config's Linear team with a
`🤖 build:` comment created that day, in UTC. Its upload is a segment in a
`metadata.json` of the transcript bucket with step `build`, that ticket, and a
time span that touches the day. The day is `--day YYYY-MM-DD`, or yesterday.

It prints one line per ticket run without an upload, `<key> <title>`, and exits
1. With none missing, it prints one line with the number of ticket runs, and
exits 0. When it cannot read the bucket or Linear, it exits 1 with a line that
names the source and the reason, and lists no ticket.

It reads the bucket as the upload hook signs in: `CRAFT_GCS_BUCKET` names the
bucket, and `CRAFT_GCS_KEY` or the cloud proxy's token signs in.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))

import config
import upload_transcripts as hook
from command import CliError, out, read_pages, where
from reprocess_transcripts import METADATA, sessions
from transcript_segments import moment

BUILD_PREFIX = "🤖 build:"
BUILD_STEP = "build"
BUILD_RUNS = (
    "query BuildRuns($team: String!, $prefix: String!, $from: DateTimeOrDuration!, "
    "$to: DateTimeOrDuration!, $first: Int!, $after: String) "
    "{ issues(first: $first, after: $after, includeArchived: true, "
    "filter: { team: { key: { eq: $team } }, comments: { some: { "
    "body: { startsWith: $prefix }, createdAt: { gte: $from, lt: $to } } } }) "
    "{ nodes { identifier title } pageInfo { hasNextPage endCursor } } }"
)
RUNS_PAGE = 100
# Metadata files per `gcloud storage cat` call, to keep the command line short.
CAT_BATCH = 100

type Span = tuple[datetime, datetime]


def day_span(value: str | None) -> tuple[str, Span]:
    """Return the day as text and its span in UTC; yesterday without a value."""
    if value is None:
        day = (datetime.now(UTC) - timedelta(days=1)).date()
    else:
        try:
            day = date.fromisoformat(value)
        except ValueError as error:
            message = f"--day must be a date YYYY-MM-DD, not {value!r}"
            raise CliError(message) from error
    start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return day.isoformat(), (start, start + timedelta(days=1))


def ticket_runs(team: str, span: Span) -> list[dict[str, Any]]:
    """Return the key and title of each ticket with a build comment in the span."""
    variables = {
        "team": team,
        "prefix": BUILD_PREFIX,
        "from": span[0].isoformat().replace("+00:00", "Z"),
        "to": span[1].isoformat().replace("+00:00", "Z"),
    }
    return read_pages(BUILD_RUNS, variables, RUNS_PAGE, ("issues",))


def metadata_files(gcloud: Any, bucket: str) -> list[dict[str, Any]]:  # noqa: ANN401 - the gcloud runner.
    """Return every `metadata.json` of the bucket, read in batches."""
    listing = gcloud("storage", "ls", f"gs://{bucket}/**").decode()
    urls = [
        f"gs://{bucket}/{session}/{METADATA}"
        for session, names in sorted(sessions(listing).items())
        if METADATA in names
    ]
    found: list[dict[str, Any]] = []
    decoder = json.JSONDecoder()
    for start in range(0, len(urls), CAT_BATCH):
        text = gcloud("storage", "cat", *urls[start : start + CAT_BATCH]).decode()
        position = 0
        while position < len(text.rstrip()):
            data, end = decoder.raw_decode(text, position)
            if isinstance(data, dict):
                found.append(data)
            position = end
            while position < len(text) and text[position].isspace():
                position += 1
    return found


def build_span(segment: object) -> tuple[str, Span] | None:
    """Return the ticket and time span of a build segment, or None for another."""
    if not isinstance(segment, dict) or segment.get("step") != BUILD_STEP:
        return None
    started = moment(segment.get("started_at"))
    ended = moment(segment.get("ended_at")) or started
    if started is None or ended is None:
        return None
    return str(segment.get("ticket")), (started, ended)


def built(files: list[dict[str, Any]], span: Span) -> set[str]:
    """Return the tickets with a build segment whose time span touches the span."""
    tickets = set()
    for data in files:
        for segment in data.get("segments") or []:
            found = build_span(segment)
            if found is not None and found[1][0] < span[1] and found[1][1] >= span[0]:
                tickets.add(found[0])
    return tickets


def read_bucket(span: Span) -> set[str]:
    """Return the tickets with an uploaded build segment in the span."""
    bucket = hook.setting(hook.BUCKET_ENV)
    if not bucket:
        message = f"bucket: set {hook.BUCKET_ENV} to the transcript bucket"
        raise CliError(message)
    if not (hook.setting(hook.KEY_ENV) or hook.proxy_auth()):
        message = (
            f"bucket: set {hook.KEY_ENV}, or run where the cloud proxy adds the token"
        )
        raise CliError(message)
    with tempfile.TemporaryDirectory(prefix="craft-uploads-") as tmp:
        try:
            gcloud_config, keep_token = hook.sign_in(Path(tmp))

            def gcloud(*args: str) -> bytes:
                return hook.gcloud(gcloud_config, *args, keep_token=keep_token)

            files = metadata_files(gcloud, bucket)
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or b"").decode().strip()[-500:]
            message = f"bucket: cannot read gs://{bucket}: {detail}"
            raise CliError(message) from error
        except (OSError, ValueError) as error:
            message = f"bucket: cannot read gs://{bucket}: {error}"
            raise CliError(message) from error
    return built(files, span)


def cmd_uploads_check(args: argparse.Namespace) -> None:
    """Print each ticket run of the day without an upload, or the count."""
    team, _ = where(config.read())
    day, span = day_span(args.day)
    runs = ticket_runs(team, span)
    uploaded = read_bucket(span)
    missing = [run for run in runs if run["identifier"] not in uploaded]
    for run in missing:
        out(f"{run['identifier']} {run['title']}")
    if missing:
        count = f"{len(missing)} of {len(runs)} ticket runs on {day}"
        message = f"uploads: {count} have no upload"
        raise CliError(message)
    out(f"uploads: {len(runs)} ticket runs on {day}, all uploaded")
