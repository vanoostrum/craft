# Copyright (C) 2026 Theo van Oostrum
"""`release_prep.py` does the fixed local steps of a release.

Each test runs the script as the release skill does, in a clone of a temporary
bare repo that stands in for GitHub. The bare repo holds the release tags; the
clone has none of them, as in a fresh cloud checkout.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.skill_text import PLUGIN_JSON, git, origin_clone
from tests.skill_text import RELEASE_PREP as SCRIPT

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
}


def write_version(repo: Path, version: str) -> None:
    """Write `plugin.json` at `version`, in the layout of the real file."""
    path = repo / PLUGIN_JSON
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"name": "craft", "version": version, "license": "UNLICENSED"}
    path.write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")


def commit(repo: Path, subject: str, version: str | None = None) -> str:
    """Commit a change with `subject`, and return its short SHA."""
    if version is not None:
        write_version(repo, version)
    else:
        notes = repo / "notes.txt"
        notes.write_text(notes.read_text("utf-8") + subject + "\n", "utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", subject)
    return git(repo, "rev-parse", "--short", "HEAD")


def released(tmp_path: Path) -> tuple[Path, Path]:
    """Return an `origin` just after release 2.8.2, and a clone on `dev`.

    `main` is `dev` plus the release merge commit, tagged `v2.8.2` on
    `origin` only. `dev` holds the bump to 2.8.2.
    """
    origin, repo = origin_clone(tmp_path, "main")
    (repo / "notes.txt").write_text("", "utf-8")
    commit(repo, "Start", version="2.8.1")
    git(repo, "tag", "v2.8.1")
    git(repo, "checkout", "-q", "-b", "dev")
    commit(repo, "Bump craft to 2.8.2 (#35)", version="2.8.2")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "dev", "-m", "Release craft 2.8.2 (#36)")
    git(repo, "tag", "v2.8.2")
    git(repo, "push", "-q", "origin", "main", "dev", "v2.8.1", "v2.8.2")
    git(repo, "tag", "-d", "v2.8.1", "v2.8.2")
    git(repo, "checkout", "-q", "dev")
    return origin, repo


def on_dev(repo: Path, subject: str, version: str | None = None) -> str:
    """Commit `subject` on `dev`, push it, and return its short SHA."""
    git(repo, "checkout", "-q", "dev")
    sha = commit(repo, subject, version)
    git(repo, "push", "-q", "origin", "dev")
    return sha


def run_prep(
    repo: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the script in `repo`, as the release skill does."""
    return subprocess.run(  # noqa: S603 - runs the script under test.
        [sys.executable, str(SCRIPT), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, **IDENTITY, **(env or {})},
    )


def output(result: subprocess.CompletedProcess[str]) -> str:
    """Return what the script printed, on both streams."""
    return result.stdout + result.stderr


def test_status_stops_on_a_hotfix_that_dev_lacks(tmp_path: Path) -> None:
    """A non-merge commit on `main` that `dev` lacks stops the release."""
    _, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    git(repo, "checkout", "-q", "main")
    commit(repo, "Fix a typo on main")
    git(repo, "push", "-q", "origin", "main")
    result = run_prep(repo, "status")
    assert result.returncode != 0
    assert "hotfix" in output(result)
    assert "Fix a typo on main" in output(result)


def test_status_goes_on_past_release_merge_commits(tmp_path: Path) -> None:
    """The release merge commits on `main` are not hotfixes."""
    _, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    result = run_prep(repo, "status")
    assert result.returncode == 0, output(result)
    assert "hotfix" not in output(result)


def test_status_has_nothing_to_release_after_a_release(tmp_path: Path) -> None:
    """`main` is `dev` plus the release merge commit: nothing to release."""
    _, repo = released(tmp_path)
    result = run_prep(repo, "status")
    assert result.returncode != 0
    assert "nothing to release" in output(result).lower()


def test_status_has_nothing_to_release_when_dev_is_main(tmp_path: Path) -> None:
    """`dev` at the same commit as `main`: nothing to release."""
    _, repo = released(tmp_path)
    git(repo, "push", "-q", "-f", "origin", "origin/main:refs/heads/dev")
    result = run_prep(repo, "status")
    assert result.returncode != 0
    assert "nothing to release" in output(result).lower()


def test_status_lists_the_prs_since_the_last_tag(tmp_path: Path) -> None:
    """One line per commit on `dev` since the tag, oldest first."""
    _, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    sha = on_dev(repo, "Fix the grader")
    on_dev(repo, "Bump craft to 2.9.0 (#42)", version="2.9.0")
    result = run_prep(repo, "status")
    assert result.returncode == 0, output(result)
    lines = [line for line in result.stdout.splitlines() if line.startswith("- ")]
    assert lines == [
        "- #40 Add a step",
        f"- {sha} Fix the grader",
        "- #42 Bump craft to 2.9.0",
    ]
    assert "v2.8.2" in result.stdout
    assert "2.9.0" in result.stdout


def test_status_says_the_bump_is_done(tmp_path: Path) -> None:
    """A `dev` version above the last tag means the bump is done."""
    _, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    assert "bump is done" not in run_prep(repo, "status").stdout
    on_dev(repo, "Bump craft to 2.9.0 (#41)", version="2.9.0")
    result = run_prep(repo, "status")
    assert result.returncode == 0, output(result)
    assert "bump is done" in result.stdout


@pytest.mark.parametrize(
    ("part", "version"),
    [("patch", "2.8.3"), ("minor", "2.9.0"), ("major", "3.0.0"), ("2.10.0", "2.10.0")],
)
def test_bump_pushes_a_branch_that_changes_only_the_version(
    tmp_path: Path, part: str, version: str
) -> None:
    """`bump` commits the new version on the named branch and pushes it."""
    origin, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    result = run_prep(repo, "bump", part, "release-bump")
    assert result.returncode == 0, output(result)
    branch = "refs/heads/release-bump"
    assert git(origin, "log", "-1", "--format=%s", branch) == f"Bump craft to {version}"
    assert git(origin, "rev-parse", f"{branch}~1") == git(origin, "rev-parse", "dev")
    changed = git(origin, "diff", "--name-only", "dev", branch)
    assert changed == PLUGIN_JSON.as_posix()
    manifest = json.loads(git(origin, "show", f"{branch}:{PLUGIN_JSON.as_posix()}"))
    assert manifest == {"name": "craft", "version": version, "license": "UNLICENSED"}


@pytest.mark.parametrize("part", ["2.8.2", "2.8.1", "2.9", "banana"])
def test_bump_refuses_a_version_not_above_the_last_tag(
    tmp_path: Path, part: str
) -> None:
    """A version at or below the last tag, or not `X.Y.Z`, makes no branch."""
    origin, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    result = run_prep(repo, "bump", part, "release-bump")
    assert result.returncode != 0
    assert part in output(result)
    assert not git(origin, "branch", "--list", "release-bump")


def test_bump_starts_from_the_highest_tag_on_origin(tmp_path: Path) -> None:
    """The last tag is the highest `vX.Y.Z` on `origin`, not the newest."""
    origin, repo = released(tmp_path)
    on_dev(repo, "Add a step (#40)")
    git(origin, "tag", "v2.10.0", "main")
    git(origin, "tag", "v2.9.0", "main")
    result = run_prep(repo, "bump", "patch", "release-bump")
    assert result.returncode == 0, output(result)
    subject = git(origin, "log", "-1", "--format=%s", "release-bump")
    assert subject == "Bump craft to 2.10.1"


def test_wait_tag_ends_when_the_tag_is_on_origin(tmp_path: Path) -> None:
    """The tag already exists: `wait-tag` exits zero at once."""
    _, repo = released(tmp_path)
    result = run_prep(repo, "wait-tag", "2.8.2")
    assert result.returncode == 0, output(result)
    assert "v2.8.2" in result.stdout


def test_wait_tag_gives_up_at_its_limit(tmp_path: Path) -> None:
    """No tag: `wait-tag` exits non-zero when the limit is reached."""
    _, repo = released(tmp_path)
    start = time.monotonic()
    result = run_prep(repo, "wait-tag", "2.9.0", "--timeout", "1", "--interval", "0.2")
    assert result.returncode != 0
    assert time.monotonic() - start < 5  # noqa: PLR2004 - "within a few seconds".
    assert "v2.9.0" in output(result)


def test_wait_tag_stops_on_a_version_that_is_not_semver(tmp_path: Path) -> None:
    """`wait-tag 2.7` stops at once with a message, and no traceback."""
    _, repo = released(tmp_path)
    result = run_prep(repo, "wait-tag", "2.7", "--timeout", "1", "--interval", "0.2")
    assert result.returncode == 1
    assert "'2.7' is not X.Y.Z." in output(result)
    assert "Traceback" not in output(result)


def test_wait_tag_help_names_the_defaults(tmp_path: Path) -> None:
    """A check every 5 seconds, for up to 300 seconds."""
    result = run_prep(tmp_path, "wait-tag", "--help")
    assert result.returncode == 0, output(result)
    options = {
        line.split()[0]: line
        for line in result.stdout.splitlines()
        if line.strip().startswith("--")
    }
    assert "300 seconds" in options["--timeout"]
    assert "5 seconds" in options["--interval"]


# CRAFT-126 review 1 finding 1: `reviewer-cases` waits for the job and reads its log.

HEAD = "abc123"
JOB_ID = 77
RUN_URL = "https://github.com/vanoostrum/craft/actions/runs/1/job/77"
# A fake `gh`: `gh api <endpoint>` prints the file for that endpoint, from the
# folder in `$FAKE_GH`. It counts the check-run reads in `polls`.
FAKE_GH = """\
#!/usr/bin/env python3
import os, sys
from pathlib import Path
folder = Path(os.environ["FAKE_GH"])
endpoint = sys.argv[2]
if (folder / "error.txt").exists():
    sys.stderr.write((folder / "error.txt").read_text())
    sys.exit(1)
with (folder / "calls.txt").open("a") as calls:
    calls.write(endpoint + "\\n")
if endpoint.endswith("/logs"):
    name = "logs.txt"
else:
    polls = folder / "polls"
    polls.write_text(str(int(polls.read_text() or 0) + 1) if polls.exists() else "1")
    name = "check-runs.json"
sys.stdout.write((folder / name).read_text())
"""
SECTION = (
    "## Reviewer cases\n\n- escape-one: caught\n\n"
    "Escape cases caught: 1 of 1\nClean cases passed: 0 of 0\n"
)


def fake_github(tmp_path: Path, status: str | None, log: str = "") -> dict[str, str]:
    """Set up a fake `gh` whose check run `reviewer-cases` has `status`.

    The commit also has the skipped `reviewer-cases` run of the push to `dev`.
    With no status, the head commit has no pull request run yet.
    """
    folder = tmp_path / "gh"
    (folder / "bin").mkdir(parents=True)
    gh = folder / "bin" / "gh"
    gh.write_text(FAKE_GH, encoding="utf-8")
    gh.chmod(0o755)
    runs = [
        {"name": "checks", "status": "completed", "id": 1, "html_url": "x"},
        {
            "name": "reviewer-cases",
            "status": "completed",
            "conclusion": "skipped",
            "id": 2,
            "html_url": "push run",
        },
    ]
    if status is not None:
        runs.append(
            {
                "name": "reviewer-cases",
                "status": status,
                "id": JOB_ID,
                "html_url": RUN_URL,
            }
        )
    (folder / "check-runs.json").write_text(json.dumps({"check_runs": runs}))
    stamped = "".join(
        f"2026-12-07T02:22:54.4273336Z {line}\n" for line in log.splitlines()
    )
    (folder / "logs.txt").write_text(stamped, encoding="utf-8")
    return {"FAKE_GH": str(folder), "PATH": f"{folder / 'bin'}:{os.environ['PATH']}"}


def reviewer_cases(
    tmp_path: Path, env: dict[str, str], *options: str
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run `reviewer-cases`, and return the process and the file it wrote."""
    out = tmp_path / "current.md"
    result = run_prep(tmp_path, "reviewer-cases", HEAD, str(out), *options, env=env)
    return result, out.read_text(encoding="utf-8") if out.exists() else ""


def test_reviewer_cases_writes_the_not_run_line(tmp_path: Path) -> None:
    """A gate line `run=false` gives the release note line, and exit 0."""
    log = (
        "Run python3 .github/scripts/reviewer_cases.py gate\n"
        "run=false — the reviewer set has no cases\n"
    )
    result, written = reviewer_cases(tmp_path, fake_github(tmp_path, "completed", log))
    assert result.returncode == 0, output(result)
    line = "Reviewer cases: not run — the reviewer set has no cases\n"
    assert written == line
    assert line in result.stdout


def test_reviewer_cases_reads_the_pull_request_run_not_the_skipped_push_run(
    tmp_path: Path,
) -> None:
    """The push to `dev` leaves a skipped `reviewer-cases` run on the same commit."""
    env = fake_github(
        tmp_path, "completed", "run=false — the PR changes no case folder\n"
    )
    result, written = reviewer_cases(tmp_path, env)
    assert result.returncode == 0, output(result)
    assert written == "Reviewer cases: not run — the PR changes no case folder\n"
    calls = (Path(env["FAKE_GH"]) / "calls.txt").read_text().splitlines()
    assert f"repos/vanoostrum/craft/actions/jobs/{JOB_ID}/logs" in calls
    assert "repos/vanoostrum/craft/actions/jobs/2/logs" not in calls


def test_reviewer_cases_writes_the_section_without_time_stamps(tmp_path: Path) -> None:
    """A scored run gives the `## Reviewer cases` section, as `Score` printed it."""
    log = (
        "run=true — a watched path changed since v2.10.0\nother output\n"
        f"{SECTION}cost: 0.4 USD\n"
    )
    result, written = reviewer_cases(tmp_path, fake_github(tmp_path, "completed", log))
    assert result.returncode == 0, output(result)
    assert written == SECTION


@pytest.mark.parametrize(
    ("log", "missing"),
    [
        ("Install Claude Code\nError: boom\n", "the gate line"),
        ("run=true — the PR changes the cases a\nKilled\n", "the section"),
    ],
)
def test_reviewer_cases_stops_when_the_job_failed_before_it_scored(
    tmp_path: Path, log: str, missing: str
) -> None:
    """No gate line, or a due run without the section: exit 1, with the run link."""
    result, written = reviewer_cases(tmp_path, fake_github(tmp_path, "completed", log))
    assert result.returncode == 1
    assert f"reviewer-cases failed before it printed {missing}" in output(result)
    assert RUN_URL in output(result)
    assert written == ""


@pytest.mark.parametrize(
    ("status", "message"),
    [
        ("in_progress", f"reviewer-cases did not complete in 1 seconds: {RUN_URL}"),
        (
            None,
            (
                "reviewer-cases did not start in 1 seconds: "
                f"no pull request run on {HEAD}."
            ),
        ),
    ],
)
def test_reviewer_cases_gives_up_at_its_limit(
    tmp_path: Path, status: str | None, message: str
) -> None:
    """A job that runs on, or never starts, stops the release at the limit.

    A job that started gives its run link; one that never started has none.
    """
    env = fake_github(tmp_path, status)
    start = time.monotonic()
    result, _ = reviewer_cases(tmp_path, env, "--timeout", "1", "--interval", "0.2")
    assert result.returncode == 1
    assert time.monotonic() - start < 5  # noqa: PLR2004 - "within a few seconds".
    assert message in output(result)
    polls = int((Path(env["FAKE_GH"]) / "polls").read_text())
    assert polls > 1


def test_reviewer_cases_stops_when_gh_api_fails(tmp_path: Path) -> None:
    """A failed `gh api` call, such as an unknown commit, stops with its error."""
    env = fake_github(tmp_path, None)
    (Path(env["FAKE_GH"]) / "error.txt").write_text("No commit found for SHA\n")
    result, _ = reviewer_cases(tmp_path, env, "--timeout", "1", "--interval", "0.2")
    assert result.returncode == 1
    assert "check-runs?per_page=100 failed: No commit found for SHA" in output(result)
    assert "Traceback" not in output(result)


def test_reviewer_cases_help_names_the_defaults(tmp_path: Path) -> None:
    """A check every 30 seconds, for up to 35 minutes."""
    result = run_prep(tmp_path, "reviewer-cases", "--help")
    assert result.returncode == 0, output(result)
    assert "2100 seconds" in result.stdout
    assert "30 seconds" in result.stdout
