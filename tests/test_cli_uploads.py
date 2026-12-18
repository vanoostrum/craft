# Copyright (C) 2026 Theo van Oostrum
"""`craft uploads check`: each ticket run of a day has an uploaded build segment.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py` and the fake `gcloud` of `tests/transcripts.py`, whose
bucket is a local folder.
"""

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from tests.cli_fakes import CRAFT_CLI, FakeLinear, linear_env
from tests.helpers import run_python
from tests.transcripts import BUCKET, bucket, fake_env, write_metadata

type Board = tuple[FakeLinear, str]

DAY = "2026-12-17"
IN_DAY = "2026-12-17T10:00:00Z"
DAY_BEFORE = "2026-12-16T23:00:00Z"
DAY_AFTER = "2026-12-18T00:00:00Z"
RUN = "ABC-1"
OTHER_RUN = "ABC-2"
BUILD_COMMENT = "🤖 build: success — PR https://github.com/o/r/pull/1"


def segment(step: str, ticket: str, start: str, end: str) -> dict[str, Any]:
    """Return a segment of `metadata.json` with the fields the check reads."""
    return {"step": step, "ticket": ticket, "started_at": start, "ended_at": end}


def upload(tmp_path: Path, session: str, *segments: dict[str, Any]) -> None:
    """Put a session with these segments in the fake bucket."""
    folder = bucket(tmp_path) / "o" / "r" / "sessions" / session
    folder.mkdir(parents=True)
    write_metadata(folder, {"repo": "o/r", "segments": list(segments)})


def ticket_run(fake: FakeLinear, key: str, created: str = IN_DAY) -> None:
    """Add a ticket with a build comment at `created`."""
    fake.add_issue(key, f"Title of {key}")
    fake.add_comment(key, BUILD_COMMENT, created)


def check(
    tmp_path: Path, url: str, checkout: Path, *args: str, **env: str
) -> subprocess.CompletedProcess[str]:
    """Run `craft uploads check` with the fake Linear and the fake bucket."""
    environment = {
        **fake_env(tmp_path, CRAFT_GCS_BUCKET=BUCKET),
        **{k: v for k, v in linear_env(url).items() if k.startswith("LINEAR_")},
        **env,
    }
    return run_python(
        CRAFT_CLI, "uploads", "check", *args, cwd=checkout, env=environment
    )


def test_lists_a_ticket_run_without_an_upload(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """A ticket with a build comment that day and no build segment is missing."""
    fake, url = board
    ticket_run(fake, RUN)
    ticket_run(fake, OTHER_RUN)
    upload(tmp_path, "s1", segment("build", OTHER_RUN, IN_DAY, IN_DAY))

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 1
    assert result.stdout.splitlines() == [f"{RUN} Title of {RUN}"]


def test_all_uploaded_says_how_many_runs_it_checked(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """With every ticket run uploaded, it prints the count and exits 0."""
    fake, url = board
    ticket_run(fake, RUN)
    ticket_run(fake, OTHER_RUN)
    upload(
        tmp_path,
        "s1",
        segment("build", RUN, DAY_BEFORE, IN_DAY),
        segment("build", OTHER_RUN, IN_DAY, DAY_AFTER),
    )

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"uploads: 2 ticket runs on {DAY}, all uploaded"
    ]


def test_another_step_or_day_does_not_count(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """A review segment, or a build segment of another day, is no upload of the run."""
    fake, url = board
    ticket_run(fake, RUN)
    upload(tmp_path, "s1", segment("review", RUN, IN_DAY, IN_DAY))
    upload(tmp_path, "s2", segment("build", RUN, DAY_BEFORE, DAY_BEFORE))

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 1
    assert result.stdout.splitlines() == [f"{RUN} Title of {RUN}"]


def test_only_build_comments_of_the_day_count(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """A build comment of another day, or another comment that day, is no run."""
    fake, url = board
    ticket_run(fake, RUN, created=DAY_AFTER)
    fake.add_issue(OTHER_RUN, "Other")
    fake.add_comment(OTHER_RUN, "🤖 merge: success — done", IN_DAY)
    upload(tmp_path, "s1", segment("plan", "ABC-9", IN_DAY, IN_DAY))

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"uploads: 0 ticket runs on {DAY}, all uploaded"
    ]


def test_day_defaults_to_yesterday_in_utc(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """Without `--day`, it checks yesterday, in UTC."""
    _, url = board
    yesterday = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
    upload(tmp_path, "s1", segment("plan", "ABC-9", IN_DAY, IN_DAY))

    result = check(tmp_path, url, craft_checkout)

    assert result.returncode == 0, result.stderr
    assert f"on {yesterday}," in result.stdout


def test_unreadable_bucket_fails_without_a_list(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """A bucket that cannot be read fails with the reason, and lists no ticket."""
    fake, url = board
    ticket_run(fake, RUN)
    upload(tmp_path, "s1", segment("build", RUN, IN_DAY, IN_DAY))

    result = check(
        tmp_path, url, craft_checkout, "--day", DAY, FAKE_GCLOUD_FAIL="storage"
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith(f"craft: bucket: cannot read gs://{BUCKET}")
    assert "fake failure" in result.stderr


def test_missing_bucket_setting_fails(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """Without `CRAFT_GCS_BUCKET`, it fails and names the setting."""
    _, url = board

    result = check(tmp_path, url, craft_checkout, "--day", DAY, CRAFT_GCS_BUCKET="")

    assert result.returncode == 1
    assert result.stdout == ""
    assert "craft: bucket: set CRAFT_GCS_BUCKET" in result.stderr


def test_unreadable_linear_fails_without_a_list(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """A Linear error fails with the reason, and lists no ticket."""
    fake, url = board
    ticket_run(fake, RUN)
    fake.fail("BuildRuns", "Rate limit exceeded")

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "craft: Linear refused: Rate limit exceeded\n"


def test_bad_day_is_refused(tmp_path: Path, board: Board, craft_checkout: Path) -> None:
    """A day that is not YYYY-MM-DD is refused."""
    _, url = board

    result = check(tmp_path, url, craft_checkout, "--day", "17-12-2026")

    assert result.returncode == 1
    assert "--day must be a date YYYY-MM-DD" in result.stderr


def test_team_comes_from_the_config(
    tmp_path: Path, board: Board, craft_checkout: Path
) -> None:
    """The check reads the ticket runs of the config's Linear team only."""
    fake, url = board
    fake.add_team("XYZ", [("Todo", "unstarted")])
    ticket_run(fake, "XYZ-1")
    upload(tmp_path, "s1", segment("plan", "ABC-9", IN_DAY, IN_DAY))

    result = check(tmp_path, url, craft_checkout, "--day", DAY)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"uploads: 0 ticket runs on {DAY}, all uploaded"
    ]
