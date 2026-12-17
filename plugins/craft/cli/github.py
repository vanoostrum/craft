# Copyright (C) 2026 Theo van Oostrum
"""The GitHub client of craft: `gh api` REST calls, the PR of a ticket, and its checks.

Each call runs `gh api -X <method> <endpoint>`, with a JSON body on stdin when
it has one. The session's GitHub connection signs it in. GraphQL and `gh pr`
are not used: the cloud sandbox blocks GraphQL.
"""

import base64
import json
import re
import subprocess
from datetime import datetime
from typing import Any
from urllib.parse import quote

PAGE_SIZE = 100
# `gh` adds these around GitHub's message.
GH_PREFIX = "gh: "
HTTP_SUFFIX = re.compile(r" \(HTTP \d+\)$")
# A review verdict line, as `plugins/craft/skills/audit/scripts/rounds.py`
# reads it. Change both together.
VERDICT = re.compile(
    r"^(PASS|FAIL) — (\d+) blocking, \d+ non-blocking(?: \(follow-up review\))?$"
)
# The authors whose verdict counts: anyone can comment on a public repo's PR.
REVIEWERS = ("OWNER", "MEMBER", "COLLABORATOR")
GREEN = ("success", "neutral", "skipped")

type Pull = dict[str, Any]


class GitHubError(Exception):
    """GitHub refused a call; the message is GitHub's."""


def api(method: str, endpoint: str, body: dict[str, Any] | None = None) -> Any:  # noqa: ANN401 - any JSON value.
    """Send one REST call through `gh api`, and return its JSON."""
    args = ["gh", "api", "-X", method, endpoint]
    if body is not None:
        args += ["--input", "-"]
    done = subprocess.run(  # noqa: S603 - gh with the CLI's own arguments.
        args,
        input=None if body is None else json.dumps(body),
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        lines = done.stderr.strip().splitlines() or [f"gh api {endpoint} failed"]
        raise GitHubError(HTTP_SUFFIX.sub("", lines[-1].removeprefix(GH_PREFIX)))
    return json.loads(done.stdout or "null")


def pages(endpoint: str, items: str | None = None) -> list[Any]:
    """Return every item of a list endpoint, read 100 at a time.

    `items` names the array of an endpoint that returns an object, such as
    `check_runs`.
    """
    joiner = "&" if "?" in endpoint else "?"
    held: list[Any] = []
    number = 1
    while True:
        data = api("GET", f"{endpoint}{joiner}per_page={PAGE_SIZE}&page={number}")
        page = data if items is None else data[items]
        held += page
        if len(page) < PAGE_SIZE:
            return held
        number += 1


def ticket_pulls(repo: str, base: str, key: str, state: str) -> list[Pull]:
    """Return the PRs of a state into the base whose branch is the ticket's."""
    prefix = f"{key.lower()}/"
    pulls = pages(f"repos/{repo}/pulls?state={state}&base={quote(base, safe='')}")
    return [p for p in pulls if p["head"]["ref"].startswith(prefix)]


def merged_commit(repo: str, base: str, key: str) -> str | None:
    """Return the merge commit URL of the ticket's newest merged PR, or None."""
    merged = [p for p in ticket_pulls(repo, base, key, "closed") if p["merged_at"]]
    if not merged:
        return None
    newest = max(merged, key=lambda p: p["merged_at"])
    return commit_url(repo, newest["merge_commit_sha"])


def commit_url(repo: str, sha: str) -> str:
    """Return the web URL of a commit."""
    return f"https://github.com/{repo}/commit/{sha}"


def file_at(repo: str, path: str, sha: str) -> str:
    """Return the text of a file at a commit."""
    data = api("GET", f"repos/{repo}/contents/{path}?ref={sha}")
    return base64.b64decode(data["content"]).decode("utf-8")


def unmet_checks(repo: str, sha: str, names: list[str]) -> str | None:
    """Return why the required check runs on a commit are not all green, or None."""
    runs = pages(f"repos/{repo}/commits/{sha}/check-runs", "check_runs")
    problems = []
    for name in names:
        held = [r for r in runs if r["name"] == name]
        if not held:
            problems.append(f"{name} has no run")
        problems += [
            f"{name} is {r['conclusion'] or r['status']}"
            for r in held
            if r["status"] != "completed" or r["conclusion"] not in GREEN
        ]
    return "; ".join(dict.fromkeys(problems)) or None


def verdict(body: str) -> str | None:
    """Return PASS or FAIL when a comment's last non-blank line is a verdict line."""
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    match = VERDICT.match(lines[-1]) if lines else None
    return str(match[1]) if match else None


def when(stamp: str) -> datetime:
    """Return a GitHub time as a datetime."""
    return datetime.fromisoformat(stamp)


def pushed(repo: str, branch: str, sha: str) -> datetime | None:
    """Return when the commit was pushed to the branch, from the first page only."""
    ref = quote(f"refs/heads/{branch}", safe="")
    records = api(
        "GET",
        f"repos/{repo}/activity?ref={ref}&activity_type=push&per_page={PAGE_SIZE}",
    )
    times = [when(r["timestamp"]) for r in records if r["after"] == sha]
    return max(times, default=None)


def unmet_review(repo: str, pull: Pull) -> str | None:
    """Return why the latest review verdict is not a PASS newer than the head."""
    comments = pages(f"repos/{repo}/issues/{pull['number']}/comments")
    verdicts = [
        c
        for c in comments
        if c["author_association"] in REVIEWERS and verdict(c["body"]) is not None
    ]
    if not verdicts:
        return "no verdict from an owner, member, or collaborator"
    latest = max(verdicts, key=lambda c: when(c["created_at"]))
    if verdict(latest["body"]) == "FAIL":
        return f"the latest verdict is FAIL ({latest['created_at']})"
    sha = pull["head"]["sha"]
    push = pushed(repo, pull["head"]["ref"], sha)
    if push is None:
        return f"no push record for the head {sha}"
    if when(latest["created_at"]) <= push:
        return f"the latest verdict ({latest['created_at']}) is older than the head"
    return None


def unmet_base(repo: str, base: str, sha: str) -> str | None:
    """Return why the base has moved past the head, or None."""
    data = api("GET", f"repos/{repo}/compare/{quote(base, safe='')}...{sha}")
    behind = int(data["behind_by"])
    return f"{base} has {behind} commit(s) that the head lacks" if behind else None


def squash(repo: str, pull: Pull, key: str) -> str:
    """Squash-merge the PR at its head, and return the merge commit URL."""
    data = api(
        "PUT",
        f"repos/{repo}/pulls/{pull['number']}/merge",
        {
            "merge_method": "squash",
            "sha": pull["head"]["sha"],
            "commit_title": f"{pull['title']} (#{pull['number']})",
            "commit_message": f"Craft-Issue: {key}",
        },
    )
    return commit_url(repo, data["sha"])
