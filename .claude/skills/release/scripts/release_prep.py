# Copyright (C) 2026 Theo van Oostrum
"""Do the fixed local steps of a craft release.

Usage: `python3 .claude/skills/release/scripts/release_prep.py <command>`, in a
checkout of the craft repo. It uses `git`, and `gh api` only to read the
`reviewer-cases` job. The other GitHub calls stay with the agent that runs the
release skill.

- `status`: the start checks, the last tag, the `dev` version, and the PRs.
- `bump <patch|minor|major|X.Y.Z> <branch>`: the bump commit, pushed.
- `wait-tag <version>`: wait until `origin` has the tag `v<version>`.
- `reviewer-cases <head sha> <out>`: wait for the job `reviewer-cases` of the
  `dev` to `main` PR, read its log, and write its gate line `run=false` as the
  release note line, or the `## Reviewer cases` section that `Score` printed.
  It exits 1 when the job failed before it printed the gate line or the
  section, or did not complete in time, with the run link. When no pull
  request run started in time, there is no run link: the message names the
  commit instead.

The last tag is the highest `vX.Y.Z` tag on `origin`.
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, NamedTuple, Self, override

# The metric report owns the git runner, and `reviewer_section.py` the format of
# the section that `reviewer-cases` prints.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "project-verify/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".github/scripts"))
from metric_report import git
from reviewer_section import CLEAN_COUNT, HEADING

PLUGIN_JSON = Path("plugins/craft/.claude-plugin/plugin.json")
TAG_REFS = "refs/tags/"
PR_SUFFIX = re.compile(r"^(?P<subject>.*) \(#(?P<number>\d+)\)$")
REPO = "vanoostrum/craft"
REVIEWER_JOB = "reviewer-cases"
# The wait of `reviewer-cases`, in seconds. The release skill states both.
REVIEWER_TIMEOUT = 2100
REVIEWER_INTERVAL = 30
# The gate line of the job (`docs/adr/0015`), and the time stamp of a log line.
GATE_LINE = re.compile(r"run=(true|false) — (.+)")
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT\S+Z ")


class Version(NamedTuple):
    """A release version `X.Y.Z`. Versions order as their numbers do."""

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> Self | None:
        """Return `text` as a version, or None when it is not `X.Y.Z`."""
        parts = text.split(".")
        if len(parts) != len(cls._fields) or not all(
            part.isascii() and part.isdigit() for part in parts
        ):
            return None
        return cls(*(int(part) for part in parts))

    @classmethod
    def from_tag(cls, text: str) -> Self | None:
        """Return the version of the tag `vX.Y.Z`, or None for any other text."""
        return cls.parse(text[1:]) if text.startswith("v") else None

    @override
    def __str__(self) -> str:
        """Return the version as `X.Y.Z`."""
        return f"{self.major}.{self.minor}.{self.patch}"

    @property
    def tag(self) -> str:
        """Return the release tag `vX.Y.Z`."""
        return f"v{self}"


class ReleaseStopError(Exception):
    """A check that stops the release, with the reason for the owner."""


def fetch() -> None:
    """Fetch `main`, `dev`, and the tags from `origin`."""
    git(
        "fetch",
        "-q",
        "--tags",
        "origin",
        "+refs/heads/main:refs/remotes/origin/main",
        "+refs/heads/dev:refs/remotes/origin/dev",
    )


def last_tag() -> Version:
    """Return the highest `vX.Y.Z` tag on `origin`."""
    refs = git("ls-remote", "--tags", "origin", f"{TAG_REFS}v*").splitlines()
    versions = [
        version
        for ref in refs
        if (version := Version.from_tag(ref.split()[-1].removeprefix(TAG_REFS)))
    ]
    if not versions:
        message = "origin has no vX.Y.Z tag."
        raise ReleaseStopError(message)
    return max(versions)


def dev_version() -> str:
    """Return `version` from `plugin.json` on `origin/dev`."""
    manifest = git("show", f"origin/dev:{PLUGIN_JSON.as_posix()}")
    return str(json.loads(manifest)["version"])


def pr_line(sha: str, subject: str) -> str:
    """Return the line of one commit in the PR list."""
    match = PR_SUFFIX.match(subject)
    if match:
        return f"- #{match['number']} {match['subject']}"
    return f"- {sha} {subject}"


def status() -> None:
    """Print the release state, or stop when there is no release to make."""
    fetch()
    hotfixes = git("log", "--no-merges", "--format=%h %s", "origin/dev..origin/main")
    if hotfixes:
        message = (
            "main has a hotfix that is not merged back into dev:\n"
            f"{hotfixes}\nMerge main into dev first."
        )
        raise ReleaseStopError(message)
    if not git("rev-list", "origin/main..origin/dev"):
        message = "Nothing to release: dev has no commit that main lacks."
        raise ReleaseStopError(message)
    tag = last_tag()
    version = dev_version()
    print(f"Last tag: {tag.tag}")  # noqa: T201 - the state is the output.
    print(f"Version on dev: {version}")  # noqa: T201 - the state is the output.
    if (Version.parse(version) or Version(0, 0, 0)) > tag:
        print(f"The bump is done: dev is at {version}, above {tag.tag}.")  # noqa: T201 - the state is the output.
    print("PRs since the last tag:")  # noqa: T201 - the state is the output.
    commits = git(
        "log",
        "--first-parent",
        "--reverse",
        "--format=%h%x00%s",
        f"{tag.tag}..origin/dev",
    )
    for line in commits.splitlines():
        sha, subject = line.split("\0", 1)
        print(pr_line(sha, subject))  # noqa: T201 - the state is the output.


def next_version(tag: Version, part: str) -> Version:
    """Return the version that `part` names, above `tag`."""
    major, minor, patch = tag
    if part == "major":
        return Version(major + 1, 0, 0)
    if part == "minor":
        return Version(major, minor + 1, 0)
    if part == "patch":
        return Version(major, minor, patch + 1)
    version = Version.parse(part)
    if version is None:
        message = f"{part!r} is not X.Y.Z, patch, minor, or major."
        raise ReleaseStopError(message)
    if version <= tag:
        message = f"{part} is not above the last tag {tag.tag}."
        raise ReleaseStopError(message)
    return version


def bump(part: str, branch: str) -> None:
    """Commit the new version on `branch` from `origin/dev`, and push it."""
    fetch()
    version = next_version(last_tag(), part)
    git("switch", "-q", "-C", branch, "origin/dev")
    text = PLUGIN_JSON.read_text(encoding="utf-8")
    new_text = re.sub(
        r'("version":\s*")[^"]*(")', rf"\g<1>{version}\g<2>", text, count=1
    )
    PLUGIN_JSON.write_text(new_text, encoding="utf-8")
    git("commit", "-q", "-m", f"Bump craft to {version}", "--", str(PLUGIN_JSON))
    git("push", "-q", "-u", "origin", branch)
    print(f"Pushed {branch} with version {version}.")  # noqa: T201 - the result is the output.


def semver(text: str) -> Version:
    """Return `text` as a version; a text that is not `X.Y.Z` stops the release."""
    version = Version.parse(text)
    if version is None:
        message = f"{text!r} is not X.Y.Z."
        raise ReleaseStopError(message)
    return version


def has_tag(version: Version) -> bool:
    """Return whether `origin` has the tag of `version`."""
    return bool(git("ls-remote", "--tags", "origin", f"{TAG_REFS}{version.tag}"))


def wait_tag(version: Version, timeout: float, interval: float) -> None:
    """Wait until `origin` has the tag of `version`."""
    deadline = time.monotonic() + timeout
    while True:
        if has_tag(version):
            print(f"origin has {version.tag}.")  # noqa: T201 - the result is the output.
            return
        if time.monotonic() >= deadline:
            message = f"origin has no {version.tag} after {timeout:g} seconds."
            raise ReleaseStopError(message)
        time.sleep(interval)


def gh_api(endpoint: str) -> str:
    """Return the output of `gh api <endpoint>`; a failed call stops the release."""
    result = subprocess.run(  # noqa: S603 - the endpoint is built from fixed parts.
        ["gh", "api", endpoint],  # noqa: S607 - gh from PATH, as in a shell.
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = f"gh api {endpoint} failed: {result.stderr.strip()}"
        raise ReleaseStopError(message)
    return result.stdout


def reviewer_check(sha: str) -> dict[str, Any] | None:
    """Return the newest check run `reviewer-cases` of `sha` that is not skipped.

    The push to `dev` runs CI on the same commit, and its `reviewer-cases` is
    skipped, so only the pull request's run counts.
    """
    runs = json.loads(gh_api(f"repos/{REPO}/commits/{sha}/check-runs?per_page=100"))
    own = [
        r
        for r in runs["check_runs"]
        if r["name"] == REVIEWER_JOB and r.get("conclusion") != "skipped"
    ]
    return max(own, key=lambda r: r["id"]) if own else None


def reviewer_result(log: str, link: str) -> str:
    """Return the note text from the job log: the not-run line or the section."""
    lines = [STAMP.sub("", line) for line in log.splitlines()]
    gate = next((m for line in lines if (m := GATE_LINE.fullmatch(line))), None)
    if gate is None:
        message = f"{REVIEWER_JOB} failed before it printed the gate line: {link}"
        raise ReleaseStopError(message)
    if gate[1] == "false":
        return f"Reviewer cases: not run — {gate[2]}\n"
    if HEADING not in lines:
        message = f"{REVIEWER_JOB} failed before it printed the section: {link}"
        raise ReleaseStopError(message)
    start = lines.index(HEADING)
    end = next(
        (i for i in range(start, len(lines)) if lines[i].startswith(f"{CLEAN_COUNT}:")),
        len(lines) - 1,
    )
    return "\n".join(lines[start : end + 1]) + "\n"


def timeout_message(check: dict[str, Any] | None, sha: str, timeout: float) -> str:
    """Return why the wait ended: the run link, or the commit without a run."""
    if check is None:
        return (
            f"{REVIEWER_JOB} did not start in {timeout:g} seconds: "
            f"no pull request run on {sha}."
        )
    return (
        f"{REVIEWER_JOB} did not complete in {timeout:g} seconds: {check['html_url']}"
    )


def wait_reviewer_cases(sha: str, out: Path, timeout: float, interval: float) -> None:
    """Wait for the job `reviewer-cases` of `sha`, then write its result to `out`."""
    deadline = time.monotonic() + timeout
    while (check := reviewer_check(sha)) is None or check["status"] != "completed":
        if time.monotonic() >= deadline:
            raise ReleaseStopError(timeout_message(check, sha, timeout))
        time.sleep(interval)
    log = gh_api(f"repos/{REPO}/actions/jobs/{check['id']}/logs")
    result = reviewer_result(log, check["html_url"])
    out.write_text(result, encoding="utf-8")
    print(result, end="")  # noqa: T201 - the result is the output.


def arguments() -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="check the start and list the PRs")
    bump_command = commands.add_parser("bump", help="push the bump commit")
    bump_command.add_argument("part", help="patch, minor, major, or X.Y.Z")
    bump_command.add_argument("branch", help="the branch to push")
    wait = commands.add_parser("wait-tag", help="wait for the release tag")
    wait.add_argument("version", help="the version, as X.Y.Z")
    wait.add_argument(
        "--timeout", type=float, default=300, help="limit (default: 300 seconds)"
    )
    wait.add_argument(
        "--interval", type=float, default=5, help="wait (default: 5 seconds)"
    )
    reviewer = commands.add_parser(
        "reviewer-cases", help="wait for the reviewer-cases job and read its result"
    )
    reviewer.add_argument("sha", help="the head commit of the dev to main PR")
    reviewer.add_argument("out", type=Path, help="the file for the result")
    reviewer.add_argument(
        "--timeout",
        type=float,
        default=REVIEWER_TIMEOUT,
        help=f"limit (default: {REVIEWER_TIMEOUT} seconds)",
    )
    reviewer.add_argument(
        "--interval",
        type=float,
        default=REVIEWER_INTERVAL,
        help=f"wait (default: {REVIEWER_INTERVAL} seconds)",
    )
    return parser.parse_args()


def main() -> int:
    """Run one command."""
    args = arguments()
    try:
        if args.command == "status":
            status()
        elif args.command == "bump":
            bump(args.part, args.branch)
        elif args.command == "reviewer-cases":
            wait_reviewer_cases(args.sha, args.out, args.timeout, args.interval)
        else:
            wait_tag(semver(args.version), args.timeout, args.interval)
    except ReleaseStopError as stop:
        print(stop, file=sys.stderr)  # noqa: T201 - the reason for the owner.
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
