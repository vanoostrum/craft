# Copyright (C) 2026 Theo van Oostrum
"""Measure the size of the craft repo at each release tag: the release metrics.

Usage: `python3 .claude/skills/release/scripts/release_metrics.py <command>`,
from the root of a checkout of the craft repo.

Each command first fetches the tags from `origin`.

- `measure <tag>`: print the release metrics of one tag `v<x>.<y>.<z>` as JSON.
- `publish`: write `metrics.json` to the transcript bucket for each release tag
  on `origin` that has none there yet, at
  `gs://<CRAFT_GCS_BUCKET>/vanoostrum/craft/releases/v<version>/metrics.json`.

Both take `--timeout <seconds>` (default: 300), the limit for the test count at
one tag. `publish` signs in as the transcript upload hook does: `CRAFT_GCS_KEY`
or the cloud proxy's token. Its last line is the result for the release reply.

The metrics come from the files that `git ls-files` lists in a detached
worktree of the tag. Each file counts in the first category that matches, in
the order of `CATEGORIES`. `lines` and `words` count as `wc -l` and `wc -w` do;
a file that is not UTF-8 text has 0 of both. `tests` is the count that
`uv run --frozen pytest --collect-only -q` reports at the tag, or null with a
reason in `tests_error`.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import release_prep
from release_prep import Version

# The upload hook owns the bucket sign-in, the re-process the release tags, and
# the metric report the worktree of a commit.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "plugins/craft/hooks"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "project-verify/scripts"))
import upload_transcripts as hook
from metric_report import env_without_coverage, git, worktree
from reprocess_transcripts import Release, releases

FORMAT = 1
DEFAULT_TIMEOUT = 300
PREFIX = f"{release_prep.REPO}/releases"
METRICS = "metrics.json"
NO_OBJECTS = "matched no objects"
LOCK_NAMES = {"uv.lock", "package-lock.json"}
CONFIG_SUFFIXES = {".json", ".yml", ".yaml", ".toml"}
SHELL_SHEBANG = re.compile(rb"^#!.*\b(ba)?sh\b")
TEST_COUNT = re.compile(r"(\d+) tests? collected")
TEST_COMMAND = ("uv", "run", "--frozen", "pytest", "--collect-only", "-q")
PREFIX_LINE = "Release metrics:"


class MetricsError(Exception):
    """A failure of the run, with the reason for the release reply."""


type Size = dict[str, int]


def plugin_part(path: Path, folder: str) -> str | None:
    """Return the part after `plugins/<plugin>/<folder>/` in `path`, if any."""
    parts = path.parts
    if len(parts) > 4 and parts[0] == "plugins" and parts[2] == folder:  # noqa: PLR2004 - plugins/<plugin>/<folder>/<part>/<file>.
        return parts[3]
    return None


def is_eval(path: Path) -> bool:
    """Return whether `path` is under the smoke suite or the reviewer set."""
    parts = path.parts
    return (
        len(parts) > 3  # noqa: PLR2004 - plugins/<plugin>/<folder>/<file>.
        and parts[0] == "plugins"
        and parts[2] in {"evals", "reviewer-evals"}
    )


def is_bash(path: Path, content: bytes) -> bool:
    """Return whether `path` is a shell script, by suffix or shebang."""
    return path.suffix == ".sh" or bool(SHELL_SHEBANG.match(content))


def category(path: Path, content: bytes) -> str:
    """Return the first category of `CATEGORIES` that `path` matches."""
    return next(name for name, matches in CATEGORIES if matches(path, content))


CATEGORIES: tuple[tuple[str, Callable[[Path, bytes], bool]], ...] = (
    ("lock", lambda p, _: p.name in LOCK_NAMES or p.suffix == ".lock"),
    ("python_tests", lambda p, _: p.suffix == ".py" and "tests" in p.parts),
    ("python", lambda p, _: p.suffix == ".py"),
    ("bash", is_bash),
    (
        "skill_text",
        lambda p, _: p.suffix == ".md" and plugin_part(p, "skills") is not None,
    ),
    ("evals", lambda p, _: is_eval(p)),
    ("docs", lambda p, _: p.suffix == ".md"),
    (
        "config",
        lambda p, _: p.suffix in CONFIG_SUFFIXES or p.name.startswith("."),
    ),
    ("other", lambda _p, _c: True),
)


def size(content: bytes) -> Size:
    """Return the size of one file, as `wc -l` and `wc -w` count it."""
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return {"files": 1, "lines": 0, "words": 0}
    return {"files": 1, "lines": text.count("\n"), "words": len(text.split())}


def add(total: Size, part: Size) -> None:
    """Add `part` to `total`."""
    for field, value in part.items():
        total[field] = total.get(field, 0) + value


def empty() -> Size:
    """Return the size of no files."""
    return {"files": 0, "lines": 0, "words": 0}


def read(tree: Path, name: str) -> bytes:
    """Return the bytes of a listed file; a link or a submodule has none."""
    path = tree / name
    if path.is_symlink() or not path.is_file():
        return b""
    return path.read_bytes()


@dataclass(frozen=True)
class TestCount:
    """The test count at a tag, or the reason why there is none."""

    tests: int | None
    error: str | None


def tag_env() -> dict[str, str]:
    """Return the environment for the tag's own tools.

    The tag's project has its own virtual environment, and its tests are no
    part of a coverage run that runs this script.
    """
    return {
        name: value
        for name, value in env_without_coverage().items()
        if name != "VIRTUAL_ENV"
    }


def count_tests(tree: Path, timeout: float) -> TestCount:
    """Return the number of tests that pytest collects in `tree`."""
    try:
        process = subprocess.Popen(  # noqa: S603 - a fixed command in the worktree.
            TEST_COMMAND,
            cwd=tree,
            env=tag_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
    except OSError as error:
        return TestCount(None, f"cannot run uv: {error}")
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return TestCount(None, f"pytest took longer than {timeout:g} seconds")
    last = last_line(output)[:200]
    if process.returncode != 0:
        return TestCount(
            None, f"pytest collection failed (exit {process.returncode}): {last}"
        )
    match = TEST_COUNT.search(output)
    if match is None:
        return TestCount(None, f"pytest printed no test count: {last}")
    return TestCount(int(match[1]), None)


def measure_tree(tree: Path) -> dict[str, object]:
    """Return the sizes per category, per skill, and in total of `tree`."""
    categories = {name: empty() for name, _ in CATEGORIES}
    skills: dict[str, Size] = {}
    for name in git("ls-files", "-z", cwd=tree).split("\0"):
        if not name:
            continue
        path = Path(name)
        content = read(tree, name)
        kind = category(path, content)
        add(categories[kind], size(content))
        skill = plugin_part(path, "skills")
        if kind == "skill_text" and skill is not None:
            add(skills.setdefault(skill, empty()), size(content))
    total = empty()
    for part in categories.values():
        add(total, part)
    return {
        "total": total,
        "categories": categories,
        "skills": dict(sorted(skills.items())),
    }


def find_release(tag: str) -> Release:
    """Return the release of `tag` among the local tags."""
    version = Version.from_tag(tag)
    if version is None:
        message = f"{tag} is not a release tag v<x>.<y>.<z>"
        raise MetricsError(message)
    found = [r for r in releases(str(Path.cwd())) if r.version == str(version)]
    if not found:
        message = f"no tag {tag} here"
        raise MetricsError(message)
    return found[0]


def measure(tag: str, timeout: float) -> dict[str, object]:
    """Return the release metrics of `tag`, from a worktree that it removes."""
    release = find_release(tag)
    commit = git("rev-parse", f"{tag}^{{commit}}")
    with worktree(Path.cwd(), commit) as tree:
        sizes = measure_tree(tree)
        count = count_tests(tree, timeout)
    return {
        "format": FORMAT,
        "version": release.version,
        "commit": commit,
        "released_at": release.time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        **sizes,
        "tests": count.tests,
        "tests_error": count.error,
    }


def stored_versions(gcloud: Callable[..., bytes], bucket: str) -> set[Version]:
    """Return the versions that have `metrics.json` in the bucket."""
    try:
        listing = gcloud("storage", "ls", f"gs://{bucket}/{PREFIX}/**")
    except subprocess.CalledProcessError as error:
        if NO_OBJECTS in last_line(error.stderr):
            return set()
        message = f"cannot list gs://{bucket}/{PREFIX}: {last_line(error.stderr)}"
        raise MetricsError(message) from error
    paths = [PurePosixPath(line.strip()) for line in listing.decode().splitlines()]
    return {
        version
        for path in paths
        if path.name == METRICS
        and path.parent.parent.name == "releases"
        and (version := Version.from_tag(path.parent.name))
    }


def last_line(output: str | bytes | None) -> str:
    """Return the last line of an error output, or a stand-in when it is empty."""
    if isinstance(output, bytes):
        output = output.decode(errors="replace")
    lines = (output or "").strip().splitlines()
    return lines[-1] if lines else "no message"


def failure(error: Exception) -> str:
    """Return the reason of an error for the failed line."""
    if isinstance(error, subprocess.CalledProcessError):
        command = " ".join(Path(str(part)).name for part in error.cmd[:2])
        return f"{command} failed: {last_line(error.stderr)}"
    return str(error)


def result_line(written: list[Version]) -> str:
    """Return the result line for the tags written, in version order."""
    if not written:
        return f"{PREFIX_LINE} nothing to write"
    first, last = written[0].tag, written[-1].tag
    if len(written) == 1:
        return f"{PREFIX_LINE} written for 1 tag ({first})"
    return f"{PREFIX_LINE} written for {len(written)} tags ({first}..{last})"


def publish_to(bucket: str, timeout: float) -> str:
    """Write the metrics of each tag that has none, and return the result line."""
    release_prep.fetch()
    # Version order, so that 2.9.2 comes before 2.11.0.
    known = sorted(
        {v for r in releases(str(Path.cwd())) if (v := Version.parse(r.version))}
    )
    written: list[Version] = []
    with tempfile.TemporaryDirectory(prefix="craft-release-metrics-") as tmp:
        work = Path(tmp)
        config, keep_token = hook.sign_in(work)

        def gcloud(*args: str) -> bytes:
            return hook.gcloud(config, *args, keep_token=keep_token)

        stored = stored_versions(gcloud, bucket)
        for version in (v for v in known if v not in stored):
            target = work / f"{version.tag}.json"
            data = measure(version.tag, timeout)
            target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            try:
                gcloud(
                    "storage",
                    "cp",
                    str(target),
                    f"gs://{bucket}/{PREFIX}/{version.tag}/{METRICS}",
                )
            except subprocess.CalledProcessError as error:
                message = f"cannot write {version.tag}: {last_line(error.stderr)}"
                raise MetricsError(message) from error
            written.append(version)
            print(f"Wrote {version.tag}.")  # noqa: T201 - progress of a long run.
    return result_line(written)


def publish(timeout: float) -> int:
    """Run `publish`, print its result line, and return the exit status."""
    bucket = hook.setting(hook.BUCKET_ENV)
    if not bucket:
        print(f"{PREFIX_LINE} not run — {hook.BUCKET_ENV} is not set")  # noqa: T201 - the result line is the output.
        return 0
    if not (hook.setting(hook.KEY_ENV) or hook.proxy_auth()):
        message = f"set {hook.KEY_ENV}, or run where the cloud proxy adds the token"
        print(f"{PREFIX_LINE} failed — {message}")  # noqa: T201 - the result line is the output.
        return 1
    try:
        line = publish_to(bucket, timeout)
    except (MetricsError, subprocess.CalledProcessError, OSError) as error:
        print(f"{PREFIX_LINE} failed — {failure(error)}")  # noqa: T201 - the result line is the output.
        return 1
    print(line)  # noqa: T201 - the result line is the output.
    return 0


def arguments() -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    measure_command = commands.add_parser("measure", help="print one tag's metrics")
    measure_command.add_argument("tag", help="the release tag, as v<x>.<y>.<z>")
    publish_command = commands.add_parser(
        "publish", help="write the metrics of each tag that has none"
    )
    for command in (measure_command, publish_command):
        command.add_argument(
            "--timeout",
            type=float,
            default=DEFAULT_TIMEOUT,
            help=f"limit for the test count (default: {DEFAULT_TIMEOUT} seconds)",
        )
    return parser.parse_args()


def main() -> int:
    """Run one command."""
    args = arguments()
    if args.command == "publish":
        return publish(args.timeout)
    try:
        release_prep.fetch()
        data = measure(args.tag, args.timeout)
    except (MetricsError, subprocess.CalledProcessError, OSError) as error:
        print(f"{PREFIX_LINE} failed — {failure(error)}")  # noqa: T201 - the result line is the output.
        return 1
    print(json.dumps(data, indent=2))  # noqa: T201 - the metrics are the output.
    return 0


if __name__ == "__main__":
    sys.exit(main())
