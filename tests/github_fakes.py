# Copyright (C) 2026 Theo van Oostrum
"""The fake GitHub and its server, for the `craft` CLI tests.

The fake GitHub keeps PRs, check runs, comments, activity records, compares, and
workflow runs in memory. Its `gh` shim is a script on `PATH` that sends each
`gh api` call to the fake GitHub's server. Its `github` fixture returns the fake and
the environment that points `gh` at it.
"""

import base64
import os
import re
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from tests.cli_fakes import Json, Quiet, serve

REPO = "owner/abc"
# The `gh` shim: `gh api [-X <method>] <endpoint> [--input -]`, sent to the fake.
# It fails as real `gh` does: `gh: <message> (HTTP <code>)` on stderr, exit 1.
SHIM = """\
import json, os, sys, urllib.error, urllib.request
args = sys.argv[1:]
assert args[0] == "api", args
method, rest = "GET", args[1:]
if rest[0] == "-X":
    method, rest = rest[1], rest[2:]
endpoint = rest[0]
body = sys.stdin.buffer.read() if rest[1:] == ["--input", "-"] else None
url = os.environ["FAKE_GH_URL"] + "/" + endpoint
request = urllib.request.Request(url, body, method=method)
try:
    with urllib.request.urlopen(request) as response:
        sys.stdout.write(response.read().decode())
except urllib.error.HTTPError as error:
    message = json.load(error)["message"]
    sys.stderr.write(f"gh: {message} (HTTP {error.code})\\n")
    sys.exit(1)
"""
PAGE = 30
# The commit at the tip of the base branch.
BASE_TIP = "base999"
# The query of a list of workflow runs, with the field that each part filters.
RUN_FILTERS = {"branch": "head_branch", "event": "event"}

type Answer = tuple[int, object]
type Query = dict[str, str]
type Route = Callable[[re.Match[str], Query, Any], Answer]


@dataclass
class Call:
    """One `gh api` call that the fake received."""

    method: str
    endpoint: str
    body: Any


@dataclass
class FakeGitHub:
    """GitHub's data for one repo, read and changed by REST calls."""

    pulls: list[Json] = field(default_factory=list)
    # Check runs, comments, and activity records, by head sha, PR number, and branch.
    check_runs: dict[str, list[Json]] = field(default_factory=dict)
    comments: dict[int, list[Json]] = field(default_factory=dict)
    pushes: dict[str, list[Json]] = field(default_factory=dict)
    # The commits that the base has and each head lacks, by head sha.
    behind: dict[str, int] = field(default_factory=dict)
    # The files that a compare lists, by the sha on its right side: a PR head for the
    # PR's files, and `BASE_TIP` for the files that the base changed.
    changed: dict[str, list[Json]] = field(default_factory=dict)
    # The workflow runs, newest first, and the jobs of each run, by run id.
    runs: list[Json] = field(default_factory=list)
    jobs: dict[int, list[Json]] = field(default_factory=dict)
    # The text of a file at a commit, by path and sha.
    files: dict[tuple[str, str], str] = field(default_factory=dict)
    calls: list[Call] = field(default_factory=list)
    # The status and message of a refused merge, when it is set.
    merge_refusal: tuple[int, str] | None = None
    # The status and message of every call, when GitHub is down.
    down: tuple[int, str] | None = None
    # The status and message of a refused list of workflow runs, when it is set.
    runs_refusal: tuple[int, str] | None = None

    def add_pull(  # noqa: PLR0913 - one argument per field a test sets.
        self,
        branch: str,
        sha: str,
        *,
        title: str = "[ABC-7] Add the version endpoint",
        base: str = "dev",
        state: str = "open",
        merge_sha: str | None = None,
    ) -> Json:
        """Add a PR from `branch` at `sha`; a merged one has `merge_sha`."""
        number = len(self.pulls) + 1
        pull = {
            "number": number,
            "title": title,
            "body": "",
            "state": state,
            "html_url": f"https://github.com/{REPO}/pull/{number}",
            "head": {"ref": branch, "sha": sha},
            "base": {"ref": base},
            "merged_at": "2026-12-16T10:00:00Z" if merge_sha is not None else None,
            "merge_commit_sha": merge_sha,
        }
        self.pulls.append(pull)
        return pull

    def writes(self) -> list[Call]:
        """Return the calls that change something: every call but a GET."""
        return [c for c in self.calls if c.method != "GET"]

    def handle(self, method: str, target: str, body: object) -> Answer:
        """Answer one call by its method and endpoint."""
        self.calls.append(Call(method, unquote(target).lstrip("/"), body))
        if self.down is not None:
            status, message = self.down
            return status, {"message": message}
        url = urlsplit(target)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        path = unquote(url.path).strip("/")
        for verb, pattern, route in self.routes():
            match = re.fullmatch(pattern, path)
            if verb == method and match:
                return route(match, query, body)
        return HTTPStatus.NOT_FOUND, {"message": "Not Found"}

    def routes(self) -> list[tuple[str, str, Route]]:
        """Return each endpoint that the fake answers, with its handler."""
        repo = re.escape(REPO)
        return [
            ("GET", f"repos/{repo}/pulls", self.list_pulls),
            ("POST", f"repos/{repo}/pulls", self.create_pull),
            ("GET", f"repos/{repo}/pulls/(\\d+)", self.get_pull),
            ("PATCH", f"repos/{repo}/pulls/(\\d+)", self.update_pull),
            ("PUT", f"repos/{repo}/pulls/(\\d+)/merge", self.merge),
            ("GET", f"repos/{repo}/commits/(\\w+)/check-runs", self.list_runs),
            ("GET", f"repos/{repo}/issues/(\\d+)/comments", self.list_comments),
            ("GET", f"repos/{repo}/activity", self.activity),
            ("GET", f"repos/{repo}/compare/(.+)\\.\\.\\.(\\w+)", self.compare),
            ("GET", f"repos/{repo}/contents/(.+)", self.contents),
            ("GET", f"repos/{repo}/actions/runs", self.list_workflow_runs),
            ("GET", f"repos/{repo}/actions/runs/(\\d+)/jobs", self.list_jobs),
        ]

    @staticmethod
    def page(items: list[Json], query: Query) -> list[Json]:
        """Return the page of `items` that `per_page` and `page` ask for."""
        size, number = int(query.get("per_page", PAGE)), int(query.get("page", 1))
        return items[(number - 1) * size : number * size]

    def list_pulls(self, _: re.Match[str], query: Query, __: object) -> Answer:
        """List the PRs of a state into a base; `closed` holds the merged ones."""
        held = [
            p
            for p in self.pulls
            if p["state"] == query.get("state", "open")
            and p["base"]["ref"] == query.get("base", p["base"]["ref"])
        ]
        return HTTPStatus.OK, self.page(held, query)

    def create_pull(self, _: re.Match[str], __: Query, body: Json) -> Answer:
        """Open a PR; it gets the next number and a head sha of `new`."""
        pull = self.add_pull(
            body["head"], "new", title=body["title"], base=body["base"]
        )
        pull["body"] = body["body"]
        return HTTPStatus.CREATED, pull

    def get_pull(self, match: re.Match[str], _: Query, __: object) -> Answer:
        """Return one PR by its number."""
        number = int(match[1])
        if not 0 < number <= len(self.pulls):
            return HTTPStatus.NOT_FOUND, {"message": "Not Found"}
        return HTTPStatus.OK, self.pulls[number - 1]

    def update_pull(self, match: re.Match[str], _: Query, body: Json) -> Answer:
        """Change a PR's title and body."""
        pull = self.pulls[int(match[1]) - 1]
        pull.update(body)
        return HTTPStatus.OK, pull

    def merge(self, match: re.Match[str], _: Query, body: Json) -> Answer:
        """Squash-merge a PR, or refuse with `merge_refusal`."""
        if self.merge_refusal is not None:
            status, message = self.merge_refusal
            return status, {"message": message}
        pull = self.pulls[int(match[1]) - 1]
        if body["sha"] != pull["head"]["sha"]:
            return HTTPStatus.CONFLICT, {"message": "Head branch was modified"}
        pull.update(state="closed", merged_at="2026-12-17T10:00:00Z")
        pull["merge_commit_sha"] = "squash1"
        return HTTPStatus.OK, {"sha": "squash1", "merged": True}

    def list_runs(self, match: re.Match[str], query: Query, _: object) -> Answer:
        """List the check runs of a commit, in an object, as GitHub does."""
        runs = self.page(self.check_runs.get(match[1], []), query)
        return HTTPStatus.OK, {"total_count": len(runs), "check_runs": runs}

    def list_comments(self, match: re.Match[str], query: Query, _: object) -> Answer:
        """List the issue comments of a PR, oldest first."""
        return HTTPStatus.OK, self.page(self.comments.get(int(match[1]), []), query)

    def activity(self, _: re.Match[str], query: Query, __: object) -> Answer:
        """List the activity records of a branch, newest first, of one type if asked."""
        branch = query["ref"].removeprefix("refs/heads/")
        kind = query.get("activity_type")
        records = self.pushes.get(branch, [])
        held = sorted(
            (r for r in records if kind in (None, r["activity_type"])),
            key=lambda r: r["timestamp"],
            reverse=True,
        )
        return HTTPStatus.OK, self.page(held, query)

    def compare(self, match: re.Match[str], _: Query, __: object) -> Answer:
        """Compare the left side with the right one: a branch, or a sha."""
        return HTTPStatus.OK, {
            "behind_by": self.behind.get(match[2], 0),
            "base_commit": {"sha": BASE_TIP},
            "files": self.changed.get(match[2], []),
        }

    def list_workflow_runs(self, _: re.Match[str], query: Query, __: object) -> Answer:
        """List the workflow runs of an event on a branch, or refuse."""
        if self.runs_refusal is not None:
            status, message = self.runs_refusal
            return status, {"message": message}
        held = [
            r
            for r in self.runs
            if all(r[k] == query.get(q, r[k]) for q, k in RUN_FILTERS.items())
        ]
        return HTTPStatus.OK, {"workflow_runs": self.page(held, query)}

    def list_jobs(self, match: re.Match[str], query: Query, _: object) -> Answer:
        """List the jobs of a workflow run."""
        return HTTPStatus.OK, {"jobs": self.page(self.jobs[int(match[1])], query)}

    def contents(self, match: re.Match[str], query: Query, _: object) -> Answer:
        """Return a file at a commit, in base64, as GitHub does."""
        text = self.files.get((match[1], query.get("ref", "")))
        if text is None:
            return HTTPStatus.NOT_FOUND, {"message": "Not Found"}
        encoded = base64.b64encode(text.encode()).decode()
        return HTTPStatus.OK, {"content": encoded, "encoding": "base64"}


@pytest.fixture
def github(tmp_path: Path) -> Iterator[tuple[FakeGitHub, dict[str, str]]]:
    """Serve a fake GitHub, and return it with the environment of its `gh` shim."""
    fake = FakeGitHub()

    class Handler(Quiet):
        def answer(self) -> None:
            status, data = fake.handle(self.command, self.path, self.json_body())
            self.reply(status, data)

        do_GET = do_POST = do_PATCH = do_PUT = answer  # noqa: N815 - http.server names.

    folder = tmp_path / "gh-shim"
    folder.mkdir()
    shim = folder / "gh"
    shim.write_text(f"#!{sys.executable}\n{SHIM}", encoding="utf-8")
    shim.chmod(0o755)
    with serve(Handler) as url:
        path = f"{folder}{os.pathsep}{os.environ['PATH']}"
        yield fake, {"PATH": path, "FAKE_GH_URL": url}
