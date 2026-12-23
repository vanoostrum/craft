# Copyright (C) 2026 Theo van Oostrum
"""`craft oks` and `craft unwait`: the tickets that wait for the owner's OK.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py`.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.cli_fakes import CLI_PROJECT, LOST_REPLY, FakeLinear, run_craft
from tests.helpers import COMPLEXITY_LIMIT

type Board = tuple[FakeLinear, str]

LABEL = "waits-for-ok"
MILESTONE = "App: Search"
FIRST_DONE = "2026-12-20T10:00:00.000Z"
LAST_DONE = "2026-12-21T10:00:00.000Z"
AFTER = "2026-12-21T10:05:00.000Z"
ASKED = "🤖 ok: asked"
KEY = "ABC-7"


def add(fake: FakeLinear, key: str, state: str = "Backlog", **fields: Any) -> None:  # noqa: ANN401 - the fields of `add_issue`.
    """Add a ticket of the project in the milestone, unless `fields` says otherwise."""
    given: dict[str, Any] = {"project": CLI_PROJECT, "milestone": MILESTONE, **fields}
    fake.add_issue(key, f"Title {key}", state=state, **given)


def waiting(fake: FakeLinear, key: str, *blocked_by: str, **fields: Any) -> None:  # noqa: ANN401 - the fields of `add_issue`.
    """Add a ticket with the label, blocked by these tickets."""
    given: dict[str, Any] = {"labels": (LABEL,), "blocked_by": blocked_by, **fields}
    add(fake, key, **given)


def summary(key: str) -> dict[str, str]:
    """Return a ticket as `craft oks` prints it."""
    url = f"https://linear.example/issue/{key}"
    return {"key": key, "title": f"Title {key}", "url": url}


def oks(craft_checkout: Path, url: str) -> list[dict[str, Any]]:
    """Run `craft oks`, and return its JSON."""
    result = run_craft(url, "oks", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def unwait(craft_checkout: Path, url: str, key: str = KEY) -> tuple[int, str, str]:
    """Run `craft unwait <key>`; return code and output."""
    result = run_craft(url, "unwait", key, cwd=craft_checkout)
    return result.returncode, result.stdout, result.stderr


def test_oks_prints_a_group_that_still_waits_for_a_ticket(
    craft_checkout: Path, board: Board
) -> None:
    """An open ticket to try keeps the group from pending; each list has its tickets."""
    fake, url = board
    add(fake, "ABC-1", "Done", completed=FIRST_DONE)
    add(fake, "ABC-2", "In Review")
    waiting(fake, "ABC-10", "ABC-1")
    waiting(fake, "ABC-9", "ABC-1", "ABC-2")
    assert oks(craft_checkout, url) == [
        {
            "milestone": MILESTONE,
            "waiting": [summary("ABC-9"), summary("ABC-10")],
            "waits_for": [summary("ABC-2")],
            "tried": [summary("ABC-1")],
            "pending": False,
            "since": FIRST_DONE,
            "asked": False,
        }
    ]


def test_oks_is_pending_since_the_last_ticket_to_try_was_done(
    craft_checkout: Path, board: Board
) -> None:
    """With every ticket to try Done or dropped, `since` is the last Done time."""
    fake, url = board
    add(fake, "ABC-1", "Done", completed=LAST_DONE)
    add(fake, "ABC-2", "Done", completed=FIRST_DONE)
    add(fake, "ABC-3", "Canceled")
    add(fake, "ABC-4", "Duplicate")
    waiting(fake, KEY, "ABC-1", "ABC-2", "ABC-3", "ABC-4")
    [group] = oks(craft_checkout, url)
    assert group["waits_for"] == []
    assert group["tried"] == [summary("ABC-1"), summary("ABC-2")]
    assert (group["pending"], group["since"]) == (True, LAST_DONE)


@pytest.mark.parametrize("blockers", [(), ("ABC-3",)], ids=["none", "canceled"])
def test_oks_is_not_pending_with_nothing_to_try(
    craft_checkout: Path, board: Board, blockers: tuple[str, ...]
) -> None:
    """A group whose tickets to try are all gone is printed, and never pending."""
    fake, url = board
    add(fake, "ABC-3", "Canceled")
    waiting(fake, KEY, *blockers)
    [group] = oks(craft_checkout, url)
    assert (group["waits_for"], group["tried"]) == ([], [])
    assert (group["pending"], group["since"], group["asked"]) == (False, None, False)


def test_a_blocker_that_is_no_ticket_to_try_does_not_count(
    craft_checkout: Path, board: Board
) -> None:
    """A blocker of another milestone, or one that waits itself, is left out."""
    fake, url = board
    add(fake, "ABC-1", "Done", completed=FIRST_DONE)
    add(fake, "ABC-2", "Building", milestone="App: Other")
    waiting(fake, "ABC-6", "ABC-1")
    waiting(fake, KEY, "ABC-1", "ABC-2", "ABC-6")
    [group] = oks(craft_checkout, url)
    assert group["waits_for"] == []
    assert group["tried"] == [summary("ABC-1")]
    assert group["pending"] is True


@pytest.mark.parametrize(
    ("comment", "asked"),
    [
        (("ABC-8", ASKED, AFTER), True),
        ((KEY, ASKED, FIRST_DONE), False),
        ((KEY, "🤖 plan: success", AFTER), False),
        (("ABC-1", ASKED, AFTER), False),
    ],
    ids=["asked", "asked before", "other comment", "other ticket"],
)
def test_asked_needs_a_comment_newer_than_since(
    craft_checkout: Path, board: Board, comment: tuple[str, str, str], *, asked: bool
) -> None:
    """Only `🤖 ok: asked` on a waiting ticket, after the last Done, counts."""
    fake, url = board
    add(fake, "ABC-1", "Done", completed=LAST_DONE)
    waiting(fake, KEY, "ABC-1")
    waiting(fake, "ABC-8", "ABC-1")
    fake.add_comment(*comment)
    [group] = oks(craft_checkout, url)
    assert group["asked"] is asked


def test_oks_prints_one_group_per_milestone_and_one_without(
    craft_checkout: Path, board: Board
) -> None:
    """Closed tickets, other projects, and tickets without the label make no group."""
    fake, url = board
    waiting(fake, "ABC-3", milestone=None, labels=("ui", "Waits-for-OK"))
    waiting(fake, "ABC-4", state="Todo")
    waiting(fake, "ABC-5", milestone="App: Other")
    waiting(fake, "ABC-6", milestone=None)
    for n, state in enumerate(("Done", "Canceled", "Duplicate"), start=11):
        waiting(fake, f"ABC-{n}", state=state, milestone=state)
    waiting(fake, "ABC-14", project="Other app", milestone="Elsewhere")
    add(fake, "ABC-15", milestone="No label")
    held = [
        (g["milestone"], [t["key"] for t in g["waiting"]])
        for g in oks(craft_checkout, url)
    ]
    assert held == [
        (None, ["ABC-3", "ABC-6"]),
        (MILESTONE, ["ABC-4"]),
        ("App: Other", ["ABC-5"]),
    ]


def test_oks_reads_every_page_within_linear_s_limit(
    craft_checkout: Path, board: Board
) -> None:
    """More waiting tickets than a page holds are all in the group."""
    fake, url = board
    count = 60
    for n in range(1, count + 1):
        waiting(fake, f"ABC-{n}")
    [group] = oks(craft_checkout, url)
    assert len(group["waiting"]) == count
    assert max(fake.complexities) <= COMPLEXITY_LIMIT


def test_oks_prints_an_empty_list_when_nothing_waits(
    craft_checkout: Path, board: Board
) -> None:
    """With no ticket that has the label, `craft oks` prints `[]`."""
    _, url = board
    assert oks(craft_checkout, url) == []


def test_unwait_moves_the_ticket_to_todo_without_the_label(
    craft_checkout: Path, board: Board
) -> None:
    """The label and the state change in one call, and the other label stays."""
    fake, url = board
    add(fake, "ABC-1", "Done", completed=FIRST_DONE)
    waiting(fake, KEY, "ABC-1", labels=("ui", "Waits-for-OK"))
    code, stdout, stderr = unwait(craft_checkout, url)
    assert (code, stdout) == (0, f"{KEY}: Todo\n"), stderr
    assert fake.issues[KEY]["labels"] == ["ui"]
    assert fake.issue_state(KEY) == "Todo"
    assert fake.issues[KEY]["blocked_by"] == ["ABC-1"]
    assert fake.mutations == ["UpdateIssue"]


def test_unwait_removes_only_the_dropped_blockers_of_the_milestone(
    craft_checkout: Path, board: Board
) -> None:
    """The line names each blocker that is left and not Done, with its state."""
    fake, url = board
    add(fake, "ABC-1", "Canceled")
    add(fake, "ABC-2", "Duplicate")
    add(fake, "ABC-3", "Canceled", milestone="App: Other")
    add(fake, "ABC-4", "Building")
    waiting(fake, KEY, "ABC-1", "ABC-2", "ABC-3", "ABC-4")
    code, stdout, stderr = unwait(craft_checkout, url)
    line = f"{KEY}: Todo, blocked by ABC-3 (Canceled), ABC-4 (Building)\n"
    assert (code, stdout) == (0, line), stderr
    assert fake.issues[KEY]["blocked_by"] == ["ABC-3", "ABC-4"]
    assert fake.mutations == ["DeleteRelation", "DeleteRelation", "UpdateIssue"]


def test_a_rerun_of_unwait_finishes_the_rest(
    craft_checkout: Path, board: Board
) -> None:
    """The last write fails: label and state stay together, and a rerun ends it."""
    fake, url = board
    add(fake, "ABC-1", "Canceled")
    waiting(fake, KEY, "ABC-1")
    fake.fail("UpdateIssue", LOST_REPLY)
    code, _, stderr = unwait(craft_checkout, url)
    assert (code, stderr) == (1, f"craft: Linear refused: {LOST_REPLY}\n")
    assert fake.issues[KEY]["labels"] == [LABEL]
    assert fake.issue_state(KEY) == "Backlog"
    fake.failing.clear()
    assert unwait(craft_checkout, url)[:2] == (0, f"{KEY}: Todo\n")
    assert fake.mutations == ["DeleteRelation", "UpdateIssue", "UpdateIssue"]


def test_unwait_writes_nothing_on_a_ticket_without_the_label(
    craft_checkout: Path, board: Board
) -> None:
    """The line gives the state that the ticket has, with its open blockers."""
    fake, url = board
    add(fake, "ABC-1", "Canceled")
    add(fake, KEY, "Building", blocked_by=("ABC-1",))
    code, stdout, stderr = unwait(craft_checkout, url)
    line = f"{KEY}: Building, blocked by ABC-1 (Canceled)\n"
    assert (code, stdout) == (0, line), stderr
    assert fake.mutations == []


@pytest.mark.parametrize(
    ("key", "state", "project"),
    [
        ("ABC-99", "Backlog", CLI_PROJECT),
        (KEY, "Backlog", "Other app"),
        (KEY, "Building", CLI_PROJECT),
        (KEY, "Done", CLI_PROJECT),
    ],
    ids=["unknown key", "other project", "held by a run", "done"],
)
def test_unwait_refuses_and_writes_nothing(
    craft_checkout: Path, board: Board, key: str, state: str, project: str
) -> None:
    """A ticket that cannot go to Todo exits 1 with one line, before any write."""
    fake, url = board
    waiting(fake, KEY, state=state, project=project)
    code, stdout, stderr = unwait(craft_checkout, url, key)
    assert (code, stdout) == (1, "")
    assert stderr.startswith("craft: ")
    assert stderr.count("\n") == 1
    assert fake.mutations == []
