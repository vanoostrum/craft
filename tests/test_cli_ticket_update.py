# Copyright (C) 2026 Theo van Oostrum
"""`craft ticket update`: a ticket's text rewritten in place, checked before any write.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py`.
"""

from pathlib import Path

import pytest

from tests.cli_fakes import (
    CLI_PROJECT,
    COMMENT_PAGE,
    CRAFT_2_TICKET,
    LOST_REPLY,
    TICKET_BODY,
    FakeLinear,
    run_craft,
)

type Board = tuple[FakeLinear, str]

KEY = "ABC-7"
URL_LINE = f"{KEY} https://linear.example/issue/{KEY}\n"
SAVED = "🤖 plan: old description"


def ticket(
    fake: FakeLinear,
    description: str = CRAFT_2_TICKET,
    *,
    state: str = "Backlog",
    project: str = CLI_PROJECT,
) -> None:
    """Add ABC-7 with this description, state, and Linear project."""
    fake.add_issue(
        KEY, "Show the version", state=state, project=project, description=description
    )


def update(
    craft_checkout: Path, url: str, body: str = TICKET_BODY, key: str = KEY, *args: str
) -> tuple[int, str, str]:
    """Run `craft ticket update` with the body on stdin; return code and output."""
    command = ("ticket", "update", key, "--body-file", "-", *args)
    result = run_craft(url, *command, cwd=craft_checkout, input=body)
    return result.returncode, result.stdout, result.stderr


def bodies(fake: FakeLinear) -> list[str]:
    """Return the bodies of the comments on ABC-7, oldest first."""
    issue_id = fake.issues[KEY]["id"]
    return [c["body"] for c in fake.comments if c["issue"] == issue_id]


def test_update_saves_a_craft_2_description_then_sets_the_new_one(
    craft_checkout: Path, board: Board
) -> None:
    """The old text goes into a comment first; then the ticket gets the body."""
    fake, url = board
    ticket(fake)
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert bodies(fake) == [f"{SAVED}\n\n{CRAFT_2_TICKET}"]
    assert fake.mutations == ["CreateComment", "UpdateIssue"]
    assert fake.issues[KEY]["description"] == TICKET_BODY.rstrip("\n")
    assert fake.issue_state(KEY) == "Backlog"


@pytest.mark.parametrize(
    "old",
    ["", TICKET_BODY.replace("version", "release")],
    ids=["empty", "ticket format"],
)
def test_update_saves_no_description_that_needs_no_restore(
    craft_checkout: Path, board: Board, old: str
) -> None:
    """An empty description, or one in the ticket format, gets no comment."""
    fake, url = board
    ticket(fake, old)
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert bodies(fake) == []
    assert fake.issues[KEY]["description"] == TICKET_BODY.rstrip("\n")


def test_update_to_the_same_body_writes_nothing(
    craft_checkout: Path, board: Board
) -> None:
    """A description equal to the body is left as it is, and the key is printed."""
    fake, url = board
    ticket(fake, TICKET_BODY.rstrip("\n"))
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert fake.mutations == []


def test_update_twice_writes_nothing_the_second_time(
    craft_checkout: Path, board: Board
) -> None:
    """A rerun with the same body posts no comment and sets nothing."""
    fake, url = board
    ticket(fake)
    assert update(craft_checkout, url)[0] == 0
    writes = len(fake.mutations)
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert len(fake.mutations) == writes
    assert bodies(fake) == [f"{SAVED}\n\n{CRAFT_2_TICKET}"]


WAITING = ("ABC-8", "ABC-9")
GROUP_ARGS = ("--milestone", "App: Search", "--blocks", "ABC-8", "--blocks", "ABC-9")


def test_update_adds_a_ticket_to_a_group_that_waits(
    craft_checkout: Path, board: Board
) -> None:
    """The ticket gets the milestone and blocks each ticket; a rerun writes nothing."""
    fake, url = board
    ticket(fake)
    for key in WAITING:
        fake.add_issue(key, "Waits", state="Backlog", project=CLI_PROJECT)
    fake.milestones[CLI_PROJECT] = ["App: Search"]
    code, stdout, stderr = update(craft_checkout, url, TICKET_BODY, KEY, *GROUP_ARGS)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert fake.issues[KEY]["milestone"] == "App: Search"
    assert fake.milestones == {CLI_PROJECT: ["App: Search"]}
    assert [fake.issues[key]["blocked_by"] for key in WAITING] == [[KEY], [KEY]]
    assert fake.issues[KEY]["description"] == TICKET_BODY.rstrip("\n")
    writes = list(fake.mutations)
    assert update(craft_checkout, url, TICKET_BODY, KEY, *GROUP_ARGS)[0] == 0
    assert fake.mutations == writes


@pytest.mark.parametrize(
    "args",
    [("--blocks", "ABC-99"), ("--blocks", KEY.lower()), ("--milestone", " ")],
    ids=["unknown key", "itself", "empty milestone"],
)
def test_update_refuses_a_bad_group_option_and_writes_nothing(
    craft_checkout: Path, board: Board, args: tuple[str, ...]
) -> None:
    """An unknown key, the ticket itself, or an empty milestone exits 1 unwritten."""
    fake, url = board
    ticket(fake)
    code, stdout, stderr = update(craft_checkout, url, TICKET_BODY, KEY, *args)
    assert (code, stdout) == (1, "")
    assert stderr.startswith("craft: ")
    assert fake.mutations == []


def test_a_rerun_after_a_failed_write_posts_no_second_comment(
    craft_checkout: Path, board: Board
) -> None:
    """The comment is posted, the description write fails; the rerun only writes."""
    fake, url = board
    ticket(fake)
    fake.fail("UpdateIssue", LOST_REPLY)
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (1, "")
    assert stderr == f"craft: Linear refused: {LOST_REPLY}\n"
    assert fake.issues[KEY]["description"] == CRAFT_2_TICKET
    fake.failing.clear()
    code, stdout, stderr = update(craft_checkout, url)
    assert (code, stdout) == (0, URL_LINE), stderr
    assert bodies(fake) == [f"{SAVED}\n\n{CRAFT_2_TICKET}"]
    assert fake.issues[KEY]["description"] == TICKET_BODY.rstrip("\n")


def test_a_saved_description_on_a_later_page_counts(
    craft_checkout: Path, board: Board
) -> None:
    """The saved comment after a full page of other comments is found."""
    fake, url = board
    ticket(fake)
    for second in range(COMMENT_PAGE):
        fake.add_comment(KEY, "🤖 build: success", f"2026-12-30T00:00:{second:02d}Z")
    fake.add_comment(KEY, f"{SAVED}\n\n{CRAFT_2_TICKET}", "2026-12-30T01:00:00Z")
    code, _, stderr = update(craft_checkout, url)
    assert code == 0, stderr
    assert fake.mutations == ["UpdateIssue"]


@pytest.mark.parametrize(
    "case",
    [
        ("Todo", CLI_PROJECT, KEY, TICKET_BODY),
        ("Building", CLI_PROJECT, KEY, TICKET_BODY),
        ("Backlog", "Other app", KEY, TICKET_BODY),
        ("Backlog", CLI_PROJECT, "ABC-99", TICKET_BODY),
        ("Backlog", CLI_PROJECT, KEY, CRAFT_2_TICKET),
        ("Backlog", CLI_PROJECT, KEY, " \n"),
    ],
    ids=["todo", "building", "other project", "unknown key", "bad body", "empty"],
)
def test_update_refuses_and_writes_nothing(
    craft_checkout: Path, board: Board, case: tuple[str, str, str, str]
) -> None:
    """A bad body, an unknown key, or a ticket a run may hold exits 1 unwritten."""
    fake, url = board
    state, project, key, body = case
    ticket(fake, state=state, project=project)
    code, stdout, stderr = update(craft_checkout, url, body, key)
    assert (code, stdout) == (1, "")
    assert stderr.startswith("craft: ")
    assert stderr.count("\n") == 1
    assert fake.mutations == []
    assert fake.issues[KEY]["description"] == CRAFT_2_TICKET


def test_update_refuses_an_unreadable_body_file(
    craft_checkout: Path, board: Board
) -> None:
    """A body file that does not exist exits 1, and nothing is written."""
    fake, url = board
    ticket(fake)
    missing = str(craft_checkout.parent / "missing.md")
    result = run_craft(
        url, "ticket", "update", KEY, "--body-file", missing, cwd=craft_checkout
    )
    assert result.returncode == 1
    assert result.stderr.startswith("craft: ")
    assert fake.mutations == []
