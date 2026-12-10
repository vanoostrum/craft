# Copyright (C) 2026 Theo van Oostrum
"""`release_metrics.py` measures the craft repo at each release tag.

Each test runs the script as the release skill does, in a clone of a temporary
bare repo that stands in for GitHub. The bare repo holds the release tags; the
clone has none of them, as in a fresh cloud checkout. A fake `gcloud` on `PATH`
stands in for the transcript bucket, which is a local folder.
"""

import json
import shutil
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from tests.skill_text import (
    PYPROJECT,
    commit_all,
    commit_files,
    git,
    origin_clone,
    write_file,
)
from tests.transcripts import fake_env

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".claude" / "skills" / "release" / "scripts" / "release_metrics.py"
BUCKET = "factory-logs"
PREFIX = Path("vanoostrum") / "craft" / "releases"
CATEGORIES = (
    "lock",
    "python_tests",
    "python",
    "bash",
    "skill_text",
    "evals",
    "docs",
    "config",
    "other",
)
# Two lines and three words, as `wc -l` and `wc -w` count them.
TEXT = "one two\nthree\n"
TEXT_SIZE = {"files": 1, "lines": 2, "words": 3}
NOT_UTF8 = b"\x89PNG\r\n\x1a\n\xff\xfe\x00 binary"
# One file for each category, in the order of the spec's **Decisions**.
ONE_OF_EACH = {
    "uv.lock": TEXT,
    "tests/test_tool.py": TEXT,
    "tool.py": TEXT,
    "scripts/shot": "#!/usr/bin/env bash\necho shot\n",
    "plugins/craft/skills/spec/SKILL.md": TEXT,
    "plugins/craft/evals/case.md": TEXT,
    "README.md": TEXT,
    ".gitignore": TEXT,
}
FAILED = "Release metrics: failed — "


type Files = Mapping[str, str | bytes]


def release(repo: Path, files: Files, tag: str) -> str:
    """Commit `files` on `main`, tag the commit, push it, and return its SHA.

    The tag is on `origin` only, as after the `release` workflow tags `main`.
    """
    for path, content in files.items():
        if isinstance(content, bytes):
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_bytes(content)
        else:
            write_file(repo, path, content)
    sha = commit_all(repo, f"Release {tag}")
    git(repo, "tag", tag)
    git(repo, "push", "-q", "origin", "main", "dev", tag)
    git(repo, "tag", "-d", tag)
    return sha


def craft_repo(tmp_path: Path, tags: Mapping[str, Files]) -> Path:
    """Return a clone of an `origin` with `main`, `dev`, and a release per tag."""
    _, repo = origin_clone(tmp_path, "main")
    commit_all(repo, "Start")
    git(repo, "branch", "dev")
    for tag, files in tags.items():
        release(repo, files, tag)
    return repo


def run(
    repo: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the script in `repo`, as the release skill does."""
    return subprocess.run(  # noqa: S603 - runs the script under test.
        [sys.executable, str(SCRIPT), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=600,
    )


def measured(repo: Path, tag: str, *args: str) -> dict[str, Any]:
    """Run `measure <tag>` and return the JSON it prints."""
    result = run(repo, "measure", tag, *args)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def last_line(result: subprocess.CompletedProcess[str]) -> str:
    """Return the last line that the script printed."""
    return result.stdout.strip().splitlines()[-1]


def worktrees(repo: Path) -> int:
    """Return the number of worktrees of `repo`, the checkout itself included."""
    return git(repo, "worktree", "list", "--porcelain").count("worktree ")


def stored(tmp_path: Path, tag: str) -> Path:
    """Return the path of a tag's `metrics.json` in the fake bucket."""
    return tmp_path / "gcs" / BUCKET / PREFIX / tag / "metrics.json"


def bucket_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    """Return an environment with the bucket and the proxy's token."""
    return fake_env(tmp_path, CRAFT_GCS_BUCKET=BUCKET, **extra)


# Criteria 1, 2, and 10: measure counts the files at the tag.


def test_measure_prints_the_format_at_the_tag(tmp_path: Path) -> None:
    """The JSON has format 1, the version, the commit, and the Release time."""
    repo = craft_repo(tmp_path, {"v2.11.0": {"README.md": TEXT}})
    sha = git(repo, "rev-parse", "HEAD")
    seconds = int(git(repo, "log", "-1", "--format=%ct", sha))
    released_at = datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = measured(repo, "v2.11.0")

    assert data["format"] == 1
    assert data["version"] == "2.11.0"
    assert data["commit"] == sha
    assert data["released_at"] == released_at
    assert set(data) == {
        "format",
        "version",
        "commit",
        "released_at",
        "total",
        "categories",
        "skills",
        "tests",
        "tests_error",
    }


def test_measure_reads_the_tag_not_the_working_tree(tmp_path: Path) -> None:
    """Files changed or added after the tag do not count."""
    repo = craft_repo(tmp_path, {"v2.11.0": {"README.md": TEXT}})
    (repo / "README.md").write_text("many more words in this file now\n", "utf-8")
    commit_files(repo, {"guide.md": TEXT}, "After the release")
    (repo / "untracked.md").write_text(TEXT, "utf-8")
    data = measured(repo, "v2.11.0")

    assert data["total"] == TEXT_SIZE
    assert data["categories"]["docs"] == TEXT_SIZE


def test_each_file_counts_in_one_category(tmp_path: Path) -> None:
    """One file of each kind gives each category 1 file, and the sums add up."""
    repo = craft_repo(tmp_path, {"v2.12.0": {**ONE_OF_EACH, "logo.png": NOT_UTF8}})
    data = measured(repo, "v2.12.0")

    categories = data["categories"]
    assert list(categories) == list(CATEGORIES)
    assert {name: size["files"] for name, size in categories.items()} == dict.fromkeys(
        CATEGORIES, 1
    )
    assert categories["bash"] == {"files": 1, "lines": 2, "words": 4}
    assert categories["skill_text"] == TEXT_SIZE
    assert data["skills"] == {"spec": TEXT_SIZE}
    for field in ("files", "lines", "words"):
        assert data["total"][field] == sum(size[field] for size in categories.values())


def test_a_binary_file_counts_with_no_lines_and_no_words(tmp_path: Path) -> None:
    """A file that is not UTF-8 text is a file of 0 lines and 0 words."""
    repo = craft_repo(tmp_path, {"v1.0.0": {"logo.png": NOT_UTF8}})
    data = measured(repo, "v1.0.0")

    assert data["categories"]["other"] == {"files": 1, "lines": 0, "words": 0}


def test_a_link_counts_with_no_lines_and_no_words(tmp_path: Path) -> None:
    """A symbolic link counts as a file, and its target counts only once."""
    _, repo = origin_clone(tmp_path, "main")
    write_file(repo, "README.md", TEXT)
    (repo / "guide.md").symlink_to("README.md")
    commit_all(repo, "Start")
    git(repo, "branch", "dev")
    release(repo, {}, "v1.0.0")
    data = measured(repo, "v1.0.0")

    assert data["categories"]["docs"] == {"files": 2, "lines": 2, "words": 3}


def test_skills_sum_to_the_skill_text(tmp_path: Path) -> None:
    """Each skill of each plugin, also the old `plugins/sous/`, is one entry."""
    files = {
        "plugins/craft/skills/spec/SKILL.md": TEXT,
        "plugins/craft/skills/spec/notes.md": TEXT,
        "plugins/sous/skills/build/SKILL.md": TEXT,
        "plugins/craft/skills/README.md": TEXT,
    }
    repo = craft_repo(tmp_path, {"v0.1.0": files})
    data = measured(repo, "v0.1.0")

    assert data["skills"] == {
        "build": TEXT_SIZE,
        "spec": {"files": 2, "lines": 4, "words": 6},
    }
    assert data["categories"]["skill_text"] == {"files": 3, "lines": 6, "words": 9}
    assert data["categories"]["docs"] == TEXT_SIZE


# Criterion 3: the test count.

PYTHON_PROJECT = {
    "pyproject.toml": PYPROJECT.read_text("utf-8"),
    "uv.lock": (ROOT / "uv.lock").read_text("utf-8"),
}
TWO_TESTS = "def test_one() -> None:\n    pass\n\n\ndef test_two() -> None:\n    pass\n"


def test_measure_counts_the_tests_that_pytest_collects(tmp_path: Path) -> None:
    """`tests` is the number that pytest collects at the tag."""
    files = {**PYTHON_PROJECT, "tests/test_two.py": TWO_TESTS}
    repo = craft_repo(tmp_path, {"v2.11.0": files})
    data = measured(repo, "v2.11.0")

    assert data["tests_error"] is None
    assert data["tests"] == TWO_TESTS.count("def test_")


@pytest.mark.parametrize(
    ("extra", "args", "reason"),
    [
        ({"tests/test_bad.py": "def test_bad(:\n"}, (), "pytest collection failed"),
        (
            {"tests/conftest.py": "import time\n\ntime.sleep(60)\n"},
            ("--timeout", "3"),
            "took longer than 3 seconds",
        ),
    ],
    ids=["broken test file", "too slow"],
)
def test_a_failed_collection_gives_no_test_count(
    tmp_path: Path, extra: dict[str, str], args: tuple[str, ...], reason: str
) -> None:
    """A failed or slow collection gives `tests` null and a one-line reason."""
    files = {**PYTHON_PROJECT, "tests/test_two.py": TWO_TESTS, **extra}
    repo = craft_repo(tmp_path, {"v2.11.0": files})
    data = measured(repo, "v2.11.0", *args)

    assert data["tests"] is None
    assert reason in data["tests_error"]
    assert "\n" not in data["tests_error"]
    assert worktrees(repo) == 1


def test_measure_of_an_unknown_tag_fails_and_leaves_no_worktree(
    tmp_path: Path,
) -> None:
    """A tag that is not there is an error, with no traceback."""
    repo = craft_repo(tmp_path, {"v2.11.0": {"README.md": TEXT}})
    result = run(repo, "measure", "v9.9.9")

    assert result.returncode == 1
    assert last_line(result).startswith(FAILED)
    assert "Traceback" not in result.stdout + result.stderr
    assert worktrees(repo) == 1


def test_measure_of_a_tag_that_is_no_release_fails(tmp_path: Path) -> None:
    """Only a tag v<x>.<y>.<z> has release metrics."""
    repo = craft_repo(tmp_path, {"v2.11.0": {"README.md": TEXT}})
    result = run(repo, "measure", "main")

    assert result.returncode == 1
    assert last_line(result) == f"{FAILED}main is not a release tag v<x>.<y>.<z>"


# Criteria 4 and 5: publish writes each tag that has no metrics.

TWO_RELEASES = {
    "v2.10.0": {"README.md": TEXT},
    "v2.9.0": {"guide.md": TEXT},
}


def test_publish_writes_every_tag_into_an_empty_bucket(tmp_path: Path) -> None:
    """No object under the prefix yet: every tag gets its metrics, in version order."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    result = run(repo, "publish", env=bucket_env(tmp_path))

    assert result.returncode == 0, result.stdout + result.stderr
    assert last_line(result) == "Release metrics: written for 2 tags (v2.9.0..v2.10.0)"
    for tag in TWO_RELEASES:
        data = json.loads(stored(tmp_path, tag).read_text("utf-8"))
        assert data["version"] == tag.removeprefix("v")
    assert worktrees(repo) == 1


def test_publish_leaves_existing_metrics_alone(tmp_path: Path) -> None:
    """A tag that has `metrics.json` is not measured or rewritten."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    kept = stored(tmp_path, "v2.9.0")
    kept.parent.mkdir(parents=True)
    kept.write_text('{"kept": true}\n', "utf-8")
    env = bucket_env(tmp_path)
    result = run(repo, "publish", env=env)

    assert result.returncode == 0, result.stdout + result.stderr
    assert last_line(result) == "Release metrics: written for 1 tag (v2.10.0)"
    assert kept.read_text("utf-8") == '{"kept": true}\n'

    again = run(repo, "publish", env=env)
    assert again.returncode == 0, again.stdout + again.stderr
    assert last_line(again) == "Release metrics: nothing to write"


def test_publish_fetches_a_tag_that_reached_origin_later(tmp_path: Path) -> None:
    """A hotfix tag that no release thread saw is written at the next run."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    env = bucket_env(tmp_path)
    run(repo, "publish", env=env)
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(tmp_path / "repo.git"), str(other))
    commit_files(other, {"fix.md": TEXT}, "Hotfix")
    git(other, "tag", "v2.10.1")
    git(other, "push", "-q", "origin", "main", "v2.10.1")
    result = run(repo, "publish", env=env)

    assert result.returncode == 0, result.stdout + result.stderr
    assert last_line(result) == "Release metrics: written for 1 tag (v2.10.1)"
    assert stored(tmp_path, "v2.10.1").exists()


# Criterion 6: no bucket, no run.


def test_publish_does_nothing_without_a_bucket(tmp_path: Path) -> None:
    """Without `CRAFT_GCS_BUCKET`, publish writes nothing and exits 0."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    result = run(repo, "publish", env=fake_env(tmp_path))

    assert result.returncode == 0
    assert last_line(result) == (
        "Release metrics: not run — CRAFT_GCS_BUCKET is not set"
    )
    assert not (tmp_path / "gcloud.log").exists()


# Criterion 7: every error ends in the failed line.


def test_publish_fails_without_a_key_or_the_proxy_token(tmp_path: Path) -> None:
    """A bucket with no way to sign in writes nothing and exits 1."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    env = bucket_env(tmp_path)
    env.pop("CLOUDSDK_AUTH_ACCESS_TOKEN")
    result = run(repo, "publish", env=env)

    assert result.returncode == 1
    assert last_line(result) == (
        f"{FAILED}set CRAFT_GCS_KEY, or run where the cloud proxy adds the token"
    )
    assert not (tmp_path / "gcloud.log").exists()


def test_a_bucket_error_keeps_the_tags_written_before_it(tmp_path: Path) -> None:
    """A failed write stops the run; the tags written before it stay."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    env = bucket_env(tmp_path, FAKE_GCLOUD_FAIL="v2.10.0/metrics.json")
    result = run(repo, "publish", env=env)

    assert result.returncode == 1
    assert last_line(result).startswith(f"{FAILED}cannot write v2.10.0: ")
    assert "fake failure" in last_line(result)
    assert "Traceback" not in result.stdout + result.stderr
    assert stored(tmp_path, "v2.9.0").exists()
    assert not stored(tmp_path, "v2.10.0").exists()
    assert worktrees(repo) == 1


def test_a_failed_listing_writes_nothing(tmp_path: Path) -> None:
    """A listing error other than "matched no objects" is a failure."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    env = bucket_env(tmp_path, FAKE_GCLOUD_FAIL="storage ls")
    result = run(repo, "publish", env=env)

    assert result.returncode == 1
    assert last_line(result).startswith(f"{FAILED}cannot list gs://{BUCKET}/")
    assert not (tmp_path / "gcs").exists()


def test_a_git_error_fails_the_run(tmp_path: Path) -> None:
    """When `origin` cannot be fetched, publish exits 1 with the reason."""
    repo = craft_repo(tmp_path, TWO_RELEASES)
    shutil.rmtree(tmp_path / "repo.git")
    result = run(repo, "publish", env=bucket_env(tmp_path))

    assert result.returncode == 1
    assert last_line(result).startswith(f"{FAILED}git fetch failed: ")
    assert "Traceback" not in result.stdout + result.stderr
    assert not (tmp_path / "gcs").exists()
