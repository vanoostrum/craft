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
from pathlib import Path

import release_prep

# The upload hook owns the bucket sign-in, and the re-process the release tags.
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "plugins/craft/hooks"))
import upload_transcripts as hook
from reprocess_transcripts import RELEASE_TAG, Release, releases

FORMAT = 1
DEFAULT_TIMEOUT = 300
PREFIX = f"{release_prep.REPO}/releases"
METRICS = "metrics.json"
STORED = re.compile(rf"/releases/v(\d+\.\d+\.\d+)/{re.escape(METRICS)}$")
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


def count_tests(tree: Path, timeout: float) -> TestCount:
    """Return the number of tests that pytest collects in `tree`."""
    try:
        process = subprocess.Popen(  # noqa: S603 - a fixed command in the worktree.
            TEST_COMMAND,
            cwd=tree,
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
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    last = lines[-1][:200] if lines else "no output"
    if process.returncode != 0:
        return TestCount(
            None, f"pytest collection failed (exit {process.returncode}): {last}"
        )
    match = TEST_COUNT.search(output)
    if match is None:
        return TestCount(None, f"pytest printed no test count: {last}")
    return TestCount(int(match[1]), None)


def git(*args: str) -> str:
    """Run git like `release_prep.git`, with its error as a `MetricsError`."""
    try:
        return release_prep.git(*args)
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or "").strip().splitlines()
        reason = detail[-1] if detail else f"exit {error.returncode}"
        message = f"git {args[0]} failed: {reason}"
        raise MetricsError(message) from error


def measure_tree(tree: Path) -> dict[str, object]:
    """Return the sizes per category, per skill, and in total of `tree`."""
    categories = {name: empty() for name, _ in CATEGORIES}
    skills: dict[str, Size] = {}
    for name in git("-C", str(tree), "ls-files", "-z").split("\0"):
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
    match = RELEASE_TAG.match(tag)
    if match is None:
        message = f"{tag} is not a release tag v<x>.<y>.<z>"
        raise MetricsError(message)
    found = [r for r in releases(str(Path.cwd())) if r.version == match[1]]
    if not found:
        message = f"no tag {tag} here"
        raise MetricsError(message)
    return found[0]


def measure(tag: str, timeout: float) -> dict[str, object]:
    """Return the release metrics of `tag`, from a worktree that it removes."""
    release = find_release(tag)
    commit = git("rev-parse", f"{tag}^{{commit}}")
    with tempfile.TemporaryDirectory(prefix="craft-release-metrics-") as tmp:
        tree = Path(tmp) / "tree"
        git("worktree", "add", "-q", "--detach", str(tree), commit)
        try:
            sizes = measure_tree(tree)
            count = count_tests(tree, timeout)
        finally:
            git("worktree", "remove", "--force", str(tree))
    return {
        "format": FORMAT,
        "version": release.version,
        "commit": commit,
        "released_at": release.time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        **sizes,
        "tests": count.tests,
        "tests_error": count.error,
    }


def version_key(version: str) -> tuple[int, ...]:
    """Return `version` as numbers, so that 2.9.2 sorts before 2.11.0."""
    return tuple(int(part) for part in version.split("."))


def stored_versions(gcloud: Callable[..., bytes], bucket: str) -> set[str]:
    """Return the versions that have `metrics.json` in the bucket."""
    try:
        listing = gcloud("storage", "ls", f"gs://{bucket}/{PREFIX}/**")
    except subprocess.CalledProcessError as error:
        stderr = (error.stderr or b"").decode(errors="replace")
        if NO_OBJECTS in stderr:
            return set()
        message = f"cannot list gs://{bucket}/{PREFIX}: {last_line(stderr)}"
        raise MetricsError(message) from error
    return {
        match[1]
        for line in listing.decode().splitlines()
        if (match := STORED.search(line.strip()))
    }


def last_line(text: str) -> str:
    """Return the last line of an error output, or a stand-in when it is empty."""
    lines = text.strip().splitlines()
    return lines[-1] if lines else "no message"


def result_line(written: list[str]) -> str:
    """Return the result line for the tags written, in version order."""
    if not written:
        return f"{PREFIX_LINE} nothing to write"
    if len(written) == 1:
        return f"{PREFIX_LINE} written for 1 tag (v{written[0]})"
    return (
        f"{PREFIX_LINE} written for {len(written)} tags (v{written[0]}..v{written[-1]})"
    )


def fetch() -> None:
    """Fetch the tags from `origin`, which a release thread has not seen yet."""
    try:
        release_prep.fetch()
    except subprocess.CalledProcessError as error:
        message = f"git fetch failed: {last_line(error.stderr or '')}"
        raise MetricsError(message) from error


def publish_to(bucket: str, timeout: float) -> str:
    """Write the metrics of each tag that has none, and return the result line."""
    fetch()
    known = sorted({r.version for r in releases(str(Path.cwd()))}, key=version_key)
    written: list[str] = []
    with tempfile.TemporaryDirectory(prefix="craft-release-metrics-") as tmp:
        work = Path(tmp)
        try:
            config, keep_token = hook.sign_in(work)
        except subprocess.CalledProcessError as error:
            stderr = (error.stderr or b"").decode(errors="replace")
            message = f"cannot sign in: {last_line(stderr)}"
            raise MetricsError(message) from error

        def gcloud(*args: str) -> bytes:
            return hook.gcloud(config, *args, keep_token=keep_token)

        stored = stored_versions(gcloud, bucket)
        for version in (v for v in known if v not in stored):
            target = work / f"v{version}.json"
            data = measure(f"v{version}", timeout)
            target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            try:
                gcloud(
                    "storage",
                    "cp",
                    str(target),
                    f"gs://{bucket}/{PREFIX}/v{version}/{METRICS}",
                )
            except subprocess.CalledProcessError as error:
                stderr = (error.stderr or b"").decode(errors="replace")
                message = f"cannot write v{version}: {last_line(stderr)}"
                raise MetricsError(message) from error
            written.append(version)
            print(f"Wrote v{version}.")  # noqa: T201 - progress of a long run.
    return result_line(written)


def publish(timeout: float) -> int:
    """Run `publish`, print its result line, and return the exit status."""
    bucket = hook.setting(hook.BUCKET_ENV)
    if not bucket:
        print(f"{PREFIX_LINE} not run — {hook.BUCKET_ENV} is not set")  # noqa: T201
        return 0
    if not (hook.setting(hook.KEY_ENV) or hook.proxy_auth()):
        message = f"set {hook.KEY_ENV}, or run where the cloud proxy adds the token"
        print(f"{PREFIX_LINE} failed — {message}")  # noqa: T201
        return 1
    try:
        line = publish_to(bucket, timeout)
    except (MetricsError, OSError) as error:
        print(f"{PREFIX_LINE} failed — {error}")  # noqa: T201
        return 1
    print(line)  # noqa: T201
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
        fetch()
        data = measure(args.tag, args.timeout)
    except (MetricsError, OSError) as error:
        print(f"{PREFIX_LINE} failed — {error}")  # noqa: T201
        return 1
    print(json.dumps(data, indent=2))  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
