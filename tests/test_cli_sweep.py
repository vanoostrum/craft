# Copyright (C) 2026 Theo van Oostrum
"""`craft sweep`: the merge approval in force, the marks, the skips, and the rest.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py` and the fake GitHub of `tests/github_fakes.py`. The logs
are documents of the fake Linear.
"""

import json
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any

import pytest

from tests.cli_fakes import FakeLinear
from tests.github_fakes import REPO, FakeGitHub
from tests.skill_text import CLI_PROJECT, NO_LEVELS, run_craft
from tests.skill_text import log_entry as entry

type Board = tuple[FakeLinear, str]
type GitHub = tuple[FakeGitHub, dict[str, str]]

OLD = "2026-12-01T00:00:00Z"
PROJECT_APPROVAL = entry(1, CLI_PROJECT, "merge approval", "m1", NO_LEVELS)
TICKET_APPROVAL = entry(2, "ABC-5", "merge approval", "m2", NO_LEVELS)
OVERTURNED = entry(3, CLI_PROJECT, "overturned", "#1: owner took it back")


def pull_url(number: int) -> str:
    """Return the URL of a PR of the fake repo."""
    return f"https://github.com/{REPO}/pull/{number}"


@dataclass
class Sweep:
    """A checkout with the fake Linear and the fake GitHub."""

    checkout: Path
    linear: FakeLinear
    url: str
    gh: FakeGitHub
    env: dict[str, str]

    def findings(self, *lines: str) -> None:
        """Add a Findings log of these entries, as Linear stores it."""
        content = FakeLinear.stored("\n".join(["# Findings log", "", *lines]))
        self.linear.add_document("Findings log", content, CLI_PROJECT, OLD)

    def decisions(self, *lines: str) -> None:
        """Add a Decision log of these entries."""
        self.linear.add_document("Decision log", "\n".join(lines), CLI_PROJECT, OLD)

    def log(self, title: str) -> str:
        """Return the content of the log with this title, or nothing."""
        held = [d for d in self.linear.documents if d["title"] == title]
        return str(held[0]["content"]) if held else ""

    def run(self) -> tuple[int, Any, str]:
        """Run `craft sweep`; return the code, the JSON or None, and stderr."""
        result = run_craft(self.url, "sweep", cwd=self.checkout, gh=self.env)
        data = json.loads(result.stdout) if result.returncode == 0 else None
        return result.returncode, data, result.stderr


@pytest.fixture
def sweep(craft_checkout: Path, board: Board, github: GitHub) -> Sweep:
    """Return the checkout and fakes, with fix tickets in each kind of state."""
    fake = board[0]
    for key, state in (
        ("ABC-20", "Done"),
        ("ABC-21", "Canceled"),
        ("ABC-22", "Building"),
        ("ABC-23", "Backlog"),
    ):
        fake.add_issue(key, f"Fix {key}", state=state, project=CLI_PROJECT)
    gh = github[0]
    gh.add_pull("abc-1/open", "s1")
    gh.add_pull("abc-2/closed", "s2", state="closed")
    gh.add_pull("abc-3/merged", "s3", state="closed", merge_sha="m3")
    return Sweep(craft_checkout, fake, board[1], gh, github[1])


def finding(n: int, source: str, fix: str | None = None, status: str = "open") -> str:
    """Return a Findings log entry, in the new form or, with no fix, the old one."""
    line = f"- #{n} · 2026-12-10 · {source} · {status} · lens · Dup in a place"
    return line if fix is None else f"{line} · fix {fix}"


@pytest.mark.parametrize(
    ("lines", "approved"),
    [
        ((), False),
        ((PROJECT_APPROVAL,), True),
        ((TICKET_APPROVAL,), False),
        ((PROJECT_APPROVAL, TICKET_APPROVAL, OVERTURNED), False),
    ],
    ids=["none", "project", "ticket only", "overturned"],
)
def test_merge_approval_is_the_project_s_entry_in_force(
    sweep: Sweep, lines: tuple[str, ...], *, approved: bool
) -> None:
    """Only a project merge approval that no later entry overturned counts."""
    if lines:
        sweep.decisions(*lines)
    code, data, stderr = sweep.run()
    assert code == 0, stderr
    assert data == {
        "merge_approval": approved,
        "marked": [],
        "weigh": [],
        "skipped": [],
    }


def mixed_run(sweep: Sweep) -> Any:  # noqa: ANN401 - the JSON of `craft sweep`.
    """Run `craft sweep` over entries of each fate, and return its JSON."""
    sweep.decisions(PROJECT_APPROVAL)
    sweep.findings(
        finding(1, "PR 3", "ABC-20"),
        finding(2, "PR 3", "ABC-21"),
        finding(3, "PR 3", "ABC-22"),
        finding(4, pull_url(1)),
        finding(5, pull_url(2), "none"),
        finding(6, pull_url(3)),
        finding(7, "Codebase review: 2026-12-08"),
        finding(8, "PR 3", "ABC-20", status="fixed"),
        finding(9, "PR 3", "ABC-23"),
    )
    code, data, stderr = sweep.run()
    assert code == 0, stderr
    return data


def test_each_entry_is_marked_skipped_or_returned(sweep: Sweep) -> None:
    """A known fate is marked, a waiting entry is skipped, the rest is weighed."""
    data = mixed_run(sweep)
    assert data["merge_approval"] is True
    marked = [(m["n"], m["status"]) for m in data["marked"]]
    assert marked == [(1, "fixed"), (2, "dropped"), (5, "dropped")]
    assert [s["n"] for s in data["skipped"]] == [3, 4, 9]
    reasons = [m["reason"] for m in data["marked"] + data["skipped"]]
    parts = [
        "fix ticket ABC-20 is Done",
        "fix ticket ABC-21 was canceled",
        f"source PR {pull_url(2)} closed without a merge",
        "fix ticket ABC-22 is in Building",
        f"source PR {pull_url(1)} is open",
        "fix ticket ABC-23 is in Backlog",
    ]
    assert reasons == parts
    assert [(e["n"], e["fix"]) for e in data["weigh"]] == [(6, None), (7, None)]


def test_the_marks_and_drops_are_logged(sweep: Sweep) -> None:
    """Each mark is in the Findings log, and each drop has one `agent` entry."""
    mixed_run(sweep)
    statuses = [(e["n"], e["status"]) for e in run_log(sweep, "finding")]
    assert statuses[:5] == [
        (1, "fixed"),
        (2, "dropped"),
        (3, "open"),
        (4, "open"),
        (5, "dropped"),
    ]
    drops = [e for e in run_log(sweep, "decision") if e["kind"] == "agent"]
    assert [(d["ticket"], d["confidence"], d["stakes"]) for d in drops] == [
        ("Findings log #2", "high", "low"),
        ("Findings log #5", "high", "low"),
    ]
    assert drops[0]["decision"].startswith("dropped: ")


def run_log(sweep: Sweep, name: str) -> list[dict[str, Any]]:
    """Return the entries of a log, read with `craft log read`."""
    result = run_craft(sweep.url, "log", "read", name, cwd=sweep.checkout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_a_second_run_marks_and_logs_nothing_again(sweep: Sweep) -> None:
    """A rerun finds the marked entries closed, and writes no log again."""
    sweep.findings(finding(1, "PR 3", "ABC-21"), finding(2, pull_url(2)))
    assert sweep.run()[0] == 0
    findings, decisions = sweep.log("Findings log"), sweep.log("Decision log")
    code, data, stderr = sweep.run()
    assert code == 0, stderr
    assert data == {"merge_approval": False, "marked": [], "weigh": [], "skipped": []}
    assert sweep.log("Findings log") == findings
    assert sweep.log("Decision log") == decisions


def test_a_source_url_stored_as_a_link_is_read(sweep: Sweep) -> None:
    """Linear links the source PR URL; the sweep still reads its repo and number."""
    sweep.findings(finding(1, pull_url(2)))
    assert f"[{pull_url(2)}](<{pull_url(2)}>)" in sweep.log("Findings log")
    code, data, stderr = sweep.run()
    assert code == 0, stderr
    assert [(m["n"], m["status"]) for m in data["marked"]] == [(1, "dropped")]


def test_a_linear_error_exits_1(sweep: Sweep) -> None:
    """An unknown fix key is Linear's error: exit 1 with the CLI line."""
    sweep.findings(finding(1, "PR 3", "ABC-99"))
    code, _, stderr = sweep.run()
    assert code == 1
    assert stderr.startswith("craft: Linear refused: ")


def test_a_github_error_exits_1(sweep: Sweep) -> None:
    """A GitHub error on a source PR exits 1 with the CLI line, and marks nothing."""
    sweep.findings(finding(1, pull_url(2)))
    sweep.gh.down = (HTTPStatus.BAD_GATEWAY, "Server Error")
    code, _, stderr = sweep.run()
    assert code == 1
    assert stderr == "craft: GitHub refused: Server Error\n"
    assert "· open ·" in sweep.log("Findings log")
