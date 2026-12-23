# Copyright (C) 2026 Theo van Oostrum
"""`craft label`: one label added to a ticket in any state, and nothing removed.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py`.
"""

from pathlib import Path

import pytest

from tests.cli_fakes import (
    CLI_PARTS,
    CLI_PROJECT,
    CLI_TEAM,
    FakeLinear,
    run_craft,
    write_parts,
)

type Board = tuple[FakeLinear, str]

KEY = "ABC-7"
NAME = "hard-gate"
DONE_LINE = f"{KEY}: {NAME}\n"


def ticket(
    fake: FakeLinear,
    *,
    state: str = "Building",
    project: str = CLI_PROJECT,
    labels: tuple[str, ...] = (),
) -> None:
    """Add ABC-7 in this state and Linear project, with these labels."""
    fake.add_issue(
        KEY, "Deploy to production", state=state, project=project, labels=labels
    )


def label(
    craft_checkout: Path, url: str, key: str = KEY, name: str = NAME
) -> tuple[int, str, str]:
    """Run `craft label <key> <name>`; return code and output."""
    result = run_craft(url, "label", key, name, cwd=craft_checkout)
    return result.returncode, result.stdout, result.stderr


@pytest.mark.parametrize("state", ["Backlog", "Building", "Needs human", "Done"])
def test_label_adds_the_label_and_creates_the_team_label(
    craft_checkout: Path, board: Board, state: str
) -> None:
    """A team with no such label gets it, and the ticket holds it, in any state."""
    fake, url = board
    ticket(fake, state=state, labels=("ui",))
    code, stdout, stderr = label(craft_checkout, url)
    assert (code, stdout) == (0, DONE_LINE), stderr
    assert fake.team(CLI_TEAM)["labels"] == [NAME]
    assert fake.issues[KEY]["labels"] == ["ui", NAME]
    assert fake.issue_state(KEY) == state
    assert fake.mutations == ["CreateLabel", "UpdateIssue"]


def test_label_twice_writes_nothing_the_second_time(
    craft_checkout: Path, board: Board
) -> None:
    """A run again finds the label on the ticket: the same line, and no write."""
    fake, url = board
    ticket(fake)
    first = label(craft_checkout, url)
    writes = list(fake.mutations)
    again = label(craft_checkout, url)
    assert first[:2] == again[:2] == (0, DONE_LINE)
    assert fake.mutations == writes
    assert fake.team(CLI_TEAM)["labels"] == [NAME]
    assert fake.issues[KEY]["labels"] == [NAME]


def test_a_held_label_in_another_case_gets_no_write(
    craft_checkout: Path, board: Board
) -> None:
    """A ticket that holds `Hard-gate` already has `hard-gate`."""
    fake, url = board
    ticket(fake, labels=("Hard-gate",))
    code, stdout, stderr = label(craft_checkout, url)
    assert (code, stdout) == (0, DONE_LINE), stderr
    assert fake.mutations == []
    assert fake.issues[KEY]["labels"] == ["Hard-gate"]


@pytest.mark.parametrize("held", ["hard-gate", "Hard-gate"])
def test_label_uses_the_team_label_of_any_case(
    craft_checkout: Path, board: Board, held: str
) -> None:
    """The team's label is added to the ticket, and no second one is created."""
    fake, url = board
    fake.team(CLI_TEAM)["labels"].append(held)
    ticket(fake)
    code, stdout, stderr = label(craft_checkout, url)
    assert (code, stdout) == (0, DONE_LINE), stderr
    assert fake.team(CLI_TEAM)["labels"] == [held]
    assert fake.issues[KEY]["labels"] == [held]
    assert fake.mutations == ["UpdateIssue"]


@pytest.mark.parametrize(
    ("key", "name", "project"),
    [
        ("ABC-99", NAME, CLI_PROJECT),
        (KEY, NAME, "Other app"),
        (KEY, " ", CLI_PROJECT),
        (KEY, "hard\ngate", CLI_PROJECT),
    ],
    ids=["unknown key", "other Linear project", "empty name", "two lines"],
)
def test_label_refuses_and_writes_nothing(
    craft_checkout: Path, board: Board, key: str, name: str, project: str
) -> None:
    """A bad key, Linear project, or name exits 1 with one line, before any write."""
    fake, url = board
    ticket(fake, project=project)
    code, stdout, stderr = label(craft_checkout, url, key, name)
    assert (code, stdout) == (1, "")
    [line] = stderr.splitlines()
    assert line.startswith("craft: ")
    assert fake.mutations == []
    assert fake.issues[KEY]["labels"] == []


@pytest.mark.parametrize("held", ["ui", "part:web", "Part:web"])
def test_label_adds_a_part_that_the_config_holds(
    craft_checkout: Path, board: Board, held: str
) -> None:
    """A ticket gets its one part, and the same part again gets no write."""
    fake, url = board
    write_parts(craft_checkout, CLI_PARTS)
    ticket(fake, labels=(held,))
    code, stdout, stderr = label(craft_checkout, url, name="part:web")
    assert (code, stdout) == (0, f"{KEY}: part:web\n"), stderr
    labels = fake.issues[KEY]["labels"]
    assert labels == (["ui", "part:web"] if held == "ui" else [held])


@pytest.mark.parametrize(
    ("parts", "name"),
    [
        (CLI_PARTS, "part:android"),
        (CLI_PARTS, "part:"),
        (CLI_PARTS, "Part:ios"),
        ("none", "part:ios"),
    ],
    ids=["unknown part", "no name", "other case", "no parts"],
)
def test_label_refuses_an_unknown_part_and_writes_nothing(
    craft_checkout: Path, board: Board, parts: str, name: str
) -> None:
    """A part that `Parts` does not hold exits 1, and the line names the label."""
    fake, url = board
    write_parts(craft_checkout, parts)
    ticket(fake, labels=("ui",))
    code, stdout, stderr = label(craft_checkout, url, name=name)
    assert (code, stdout) == (1, "")
    assert f"`Parts` has no {name}" in stderr
    assert fake.mutations == []
    assert fake.issues[KEY]["labels"] == ["ui"]


@pytest.mark.parametrize("held", ["part:web", "Part:web"])
def test_label_refuses_a_second_part_and_writes_nothing(
    craft_checkout: Path, board: Board, held: str
) -> None:
    """A ticket with a part gets no other one, and the line names the held one."""
    fake, url = board
    write_parts(craft_checkout, CLI_PARTS)
    ticket(fake, labels=(held,))
    code, stdout, stderr = label(craft_checkout, url, name="part:ios")
    assert (code, stdout) == (1, "")
    assert held in stderr
    assert fake.mutations == []
    assert fake.issues[KEY]["labels"] == [held]
