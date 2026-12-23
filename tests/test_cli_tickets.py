# Copyright (C) 2026 Theo van Oostrum
"""`craft next`, `craft start`, `craft state`, and `craft comment` on tickets.

The CLI runs as a subprocess in a real git checkout with a local bare `origin`,
against the fake Linear of `tests/cli_fakes.py`.
"""

import json
import re
from http import HTTPStatus
from pathlib import Path

import pytest

from tests.cli_fakes import CLI_BASE, CLI_PROJECT, CRAFT_2_TICKET, FakeLinear, run_craft
from tests.helpers import git

type Board = tuple[FakeLinear, str]

LONG_TITLE = "Fix: `craft next` — sort (again)! " * 3
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_LENGTH = 50


def head(repo: Path) -> tuple[str, str]:
    """Return the checked-out branch and commit."""
    return git(repo, "branch", "--show-current"), git(repo, "rev-parse", "HEAD")


def push_from_clone(repo: Path, branch: str, file: str) -> str:
    """Commit a file on `branch` in a second clone, push it, and return its sha."""
    origin = git(repo, "remote", "get-url", "origin")
    other = repo.parent / f"other-{file}"
    git(repo.parent, "clone", "-q", "-b", CLI_BASE, origin, str(other))
    if branch != CLI_BASE:
        git(other, "checkout", "-q", "-b", branch)
    (other / file).write_text(file, encoding="utf-8")
    git(other, "add", file)
    git(other, "commit", "-q", "-m", file)
    git(other, "push", "-q", "origin", branch)
    return git(other, "rev-parse", "HEAD")


CRITERIA = "## Intent\n\nWhy.\n\n## Acceptance criteria\n\n1. It works."


def ready_board(fake: FakeLinear) -> None:
    """Add tickets in every case that `craft next` sorts out."""
    fake.add_issue("ABC-1", "Done blocker", state="Done", project=CLI_PROJECT)
    fake.add_issue("ABC-2", "Open blocker", state="Building", project=CLI_PROJECT)
    fake.add_issue("ABC-3", "Canceled blocker", state="Canceled", project=CLI_PROJECT)
    fake.add_issue("ABC-4", "No priority", project=CLI_PROJECT)
    fake.add_issue("ABC-5", "Low", project=CLI_PROJECT, priority=4)
    fake.add_issue("ABC-6", "Urgent", project=CLI_PROJECT, priority=1)
    fake.add_issue(
        "ABC-7",
        "High",
        project=CLI_PROJECT,
        priority=2,
        blocked_by=("ABC-1",),
        description=CRITERIA,
    )
    fake.add_issue("ABC-8", "High too", project=CLI_PROJECT, priority=2)
    fake.add_issue("ABC-9", "Blocked", project=CLI_PROJECT, blocked_by=("ABC-2",))
    fake.add_issue("ABC-10", "Blocked too", project=CLI_PROJECT, blocked_by=("ABC-3",))
    fake.add_issue("ABC-11", "Other project", project="Other app")
    fake.add_issue("ABC-12", "Backlog", state="Backlog", project=CLI_PROJECT)


def test_next_prints_ready_tickets_by_priority(
    craft_checkout: Path, board: Board
) -> None:
    """Todo tickets of the project with every blocker Done, Urgent first, none last."""
    fake, url = board
    ready_board(fake)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    tickets = json.loads(result.stdout)
    assert [t["key"] for t in tickets] == ["ABC-6", "ABC-7", "ABC-8", "ABC-5", "ABC-4"]
    assert tickets[1] == {
        "key": "ABC-7",
        "title": "High",
        "priority": "High",
        "url": "https://linear.example/issue/ABC-7",
        "criteria": True,
    }
    assert tickets[-1]["priority"] == "No priority"


def test_next_reads_every_page_of_todo_tickets(
    craft_checkout: Path, board: Board
) -> None:
    """51 Todo tickets fill two pages of 50; a blocked one in the first page drops out.

    The last Todo ticket is Urgent and alone in the second page, so it comes first.
    """
    fake, url = board
    fake.add_issue("ABC-1", "Open blocker", state="Building", project=CLI_PROJECT)
    blocked, last = 2, 52
    for n in range(blocked, last):
        blockers = ("ABC-1",) if n == blocked else ()
        fake.add_issue(
            f"ABC-{n}", f"Todo {n}", project=CLI_PROJECT, blocked_by=blockers
        )
    fake.add_issue(f"ABC-{last}", "Last, Urgent", project=CLI_PROJECT, priority=1)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    keys = [t["key"] for t in json.loads(result.stdout)]
    assert keys == [f"ABC-{last}", *(f"ABC-{n}" for n in range(blocked + 1, last))]


@pytest.mark.parametrize(
    ("description", "criteria"),
    [
        (CRITERIA, True),
        (CRITERIA.replace("criteria", "criteria  "), True),
        (CRAFT_2_TICKET, False),
        ("", False),
        (CRITERIA.replace("## Acceptance", "Text ## Acceptance"), False),
    ],
    ids=["heading", "trailing spaces", "craft 2 spec", "empty", "not a line"],
)
def test_next_marks_a_ticket_without_acceptance_criteria(
    craft_checkout: Path, board: Board, description: str, *, criteria: bool
) -> None:
    """`criteria` is true only for a line that is exactly `## Acceptance criteria`."""
    fake, url = board
    fake.add_issue("ABC-1", "Ticket", project=CLI_PROJECT, description=description)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)[0]["criteria"] is criteria


def test_next_prints_an_empty_list_when_none_is_ready(
    craft_checkout: Path, board: Board
) -> None:
    """With no ready ticket, `craft next` prints `[]`."""
    fake, url = board
    fake.add_issue("ABC-1", "Building", state="Building", project=CLI_PROJECT)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


def test_a_ticket_moved_back_to_todo_is_ready_again(
    craft_checkout: Path, board: Board
) -> None:
    """The owner clears a dead run's hold by moving its ticket back to Todo."""
    fake, url = board
    fake.add_issue("ABC-1", "Held", state="Building", project=CLI_PROJECT)
    run_craft(url, "state", "ABC-1", "Todo", cwd=craft_checkout)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert [t["key"] for t in json.loads(result.stdout)] == ["ABC-1"]


@pytest.mark.parametrize("name", ["waits-for-ok", "Waits-for-OK"])
def test_next_leaves_out_a_ticket_that_waits_for_the_owner(
    craft_checkout: Path, board: Board, name: str
) -> None:
    """A Todo ticket with the label is not printed, also when nothing blocks it."""
    fake, url = board
    fake.add_issue("ABC-1", "Waits", project=CLI_PROJECT, labels=("ui", name))
    fake.add_issue("ABC-2", "Ready", project=CLI_PROJECT, labels=("ui",))
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert [t["key"] for t in json.loads(result.stdout)] == ["ABC-2"]


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (HTTPStatus.BAD_REQUEST, "Query too complex"),
        (HTTPStatus.UNAUTHORIZED, "LINEAR_API_KEY"),
    ],
    ids=["refused", "sign-in"],
)
def test_next_shows_linear_s_refusal(
    craft_checkout: Path, board: Board, status: HTTPStatus, message: str
) -> None:
    """A refused request exits 1 with Linear's message, and the key hint on sign-in."""
    fake, url = board
    fake.http_status = status
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 1
    assert message in result.stderr
    assert "Traceback" not in result.stderr


def test_next_says_when_linear_cannot_be_reached(craft_checkout: Path) -> None:
    """With no server at the URL, the CLI says it cannot reach Linear."""
    result = run_craft("http://127.0.0.1:9/graphql", "next", cwd=craft_checkout)
    assert result.returncode == 1
    assert "cannot reach Linear" in result.stderr


def test_start_moves_the_ticket_and_branches_from_the_latest_base(
    craft_checkout: Path, board: Board
) -> None:
    """A ready ticket moves to Building, on a new branch at the latest `origin` base."""
    fake, url = board
    fake.add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    latest = push_from_clone(craft_checkout, CLI_BASE, "newer")
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "abc-7/add-the-version-endpoint\n"
    assert fake.issue_state("ABC-7") == "Building"
    assert head(craft_checkout) == ("abc-7/add-the-version-endpoint", latest)


def test_start_checks_out_a_branch_that_origin_has(
    craft_checkout: Path, board: Board
) -> None:
    """A ticket branch already on `origin` is checked out with its commits."""
    fake, url = board
    fake.add_issue("ABC-7", "Resume", project=CLI_PROJECT, blocked_by=())
    pushed = push_from_clone(craft_checkout, "abc-7/resume", "work")
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert head(craft_checkout) == ("abc-7/resume", pushed)


def test_start_checks_out_a_local_branch(craft_checkout: Path, board: Board) -> None:
    """A ticket branch that the checkout already has keeps its commits."""
    fake, url = board
    fake.add_issue("ABC-7", "Resume", project=CLI_PROJECT)
    git(craft_checkout, "checkout", "-q", "-b", "abc-7/resume")
    git(craft_checkout, "commit", "-q", "--allow-empty", "-m", "local work")
    local = git(craft_checkout, "rev-parse", "HEAD")
    git(craft_checkout, "checkout", "-q", CLI_BASE)
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert head(craft_checkout) == ("abc-7/resume", local)


def test_a_long_title_gives_a_short_clean_slug(
    craft_checkout: Path, board: Board
) -> None:
    """The slug has at most 50 characters, and no `-` at an end or twice in a row."""
    fake, url = board
    fake.add_issue("ABC-7", LONG_TITLE, project=CLI_PROJECT)
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    slug = result.stdout.strip().removeprefix("abc-7/")
    assert len(slug) <= SLUG_LENGTH
    assert SLUG.match(slug), slug


def test_a_title_without_letters_gives_the_slug_ticket(
    craft_checkout: Path, board: Board
) -> None:
    """A title with no letter or digit gets the slug `ticket`."""
    fake, url = board
    fake.add_issue("ABC-7", "?!", project=CLI_PROJECT)
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.stdout == "abc-7/ticket\n"


@pytest.mark.parametrize(
    "case",
    [
        ("Building", CLI_PROJECT, "Done", "is in Building, not Todo"),
        ("Todo", CLI_PROJECT, "In Review", "is blocked by ABC-1 (In Review)"),
        ("Todo", "Other app", "Done", "is in Linear project Other app"),
        ("Todo", None, "Done", "is in Linear project none"),
    ],
    ids=["not todo", "open blocker", "other project", "no project"],
)
def test_start_refuses_a_ticket_that_is_not_ready(
    craft_checkout: Path, board: Board, case: tuple[str, str | None, str, str]
) -> None:
    """A refused ticket keeps its state, and the checkout keeps its branch."""
    state, project, blocker, reason = case
    fake, url = board
    fake.add_issue("ABC-1", "Blocker", state=blocker, project=CLI_PROJECT)
    fake.add_issue(
        "ABC-7", "Not ready", state=state, project=project, blocked_by=("ABC-1",)
    )
    before = head(craft_checkout)
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 1
    assert f"ABC-7 {reason}" in result.stderr
    assert fake.issue_state("ABC-7") == state
    assert fake.mutations == []
    assert head(craft_checkout) == before


@pytest.mark.parametrize("state", ["Backlog", "Todo", "Building"])
def test_start_refuses_a_ticket_that_waits_for_the_owner(
    craft_checkout: Path, board: Board, state: str
) -> None:
    """The label refuses the start in any state, and names the owner's OK."""
    fake, url = board
    fake.add_issue(
        "ABC-7", "Waits", state=state, project=CLI_PROJECT, labels=("waits-for-ok",)
    )
    before = head(craft_checkout)
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 1
    assert result.stderr == (
        "craft: ABC-7 has the waits-for-ok label: it waits for the owner's OK\n"
    )
    assert fake.mutations == []
    assert head(craft_checkout) == before


def test_a_git_failure_moves_the_ticket_back_to_todo(
    craft_checkout: Path, board: Board
) -> None:
    """When git fails, no stale hold stays, and the message is git's."""
    fake, url = board
    fake.add_issue("ABC-7", "Add it", project=CLI_PROJECT)
    git(craft_checkout, "remote", "set-url", "origin", str(craft_checkout / "gone.git"))
    result = run_craft(url, "start", "ABC-7", cwd=craft_checkout)
    assert result.returncode == 1
    assert "gone.git" in result.stderr
    assert fake.issue_state("ABC-7") == "Todo"


def test_state_moves_the_ticket(craft_checkout: Path, board: Board) -> None:
    """`craft state` moves a ticket to the named state and prints one line."""
    fake, url = board
    fake.add_issue("ABC-7", "Review me", state="Building", project=CLI_PROJECT)
    result = run_craft(url, "state", "ABC-7", "In Review", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "ABC-7: In Review\n"
    assert fake.issue_state("ABC-7") == "In Review"


def test_state_refuses_an_unknown_state(craft_checkout: Path, board: Board) -> None:
    """An unknown state name lists the team's states and changes nothing."""
    fake, url = board
    fake.add_issue("ABC-7", "Review me", state="Building", project=CLI_PROJECT)
    result = run_craft(url, "state", "ABC-7", "In Progress", cwd=craft_checkout)
    assert result.returncode == 1
    assert "Ready to build" in result.stderr
    assert "Needs human" in result.stderr
    assert fake.issue_state("ABC-7") == "Building"


def test_comment_posts_the_head_line(craft_checkout: Path, board: Board) -> None:
    """The comment is exactly `🤖 <step>: <result> — <line>`."""
    fake, url = board
    ticket = fake.add_issue("ABC-7", "Comment", project=CLI_PROJECT)
    args = ("comment", "ABC-7", "build", "success", "PR https://x.example/1")
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    body = "🤖 build: success — PR https://x.example/1"
    assert [(c["issue"], c["body"]) for c in fake.comments] == [(ticket["id"], body)]


def test_comment_without_a_line_posts_only_step_and_result(
    craft_checkout: Path, board: Board
) -> None:
    """With no `<line>`, the comment is exactly `🤖 <step>: <result>`."""
    fake, url = board
    ticket = fake.add_issue("ABC-7", "Comment", project=CLI_PROJECT)
    result = run_craft(
        url, "comment", "ABC-7", "Approved", "plan (in chat)", cwd=craft_checkout
    )
    assert result.returncode == 0, result.stderr
    posted = [(c["issue"], c["body"]) for c in fake.comments]
    assert posted == [(ticket["id"], "🤖 Approved: plan (in chat)")]


def test_comment_without_a_line_keeps_the_body(
    craft_checkout: Path, board: Board
) -> None:
    """`comment <key> Gate plan --body-file -` posts `🤖 Gate: plan` and the body."""
    fake, url = board
    fake.add_issue("ABC-7", "Comment", project=CLI_PROJECT)
    args = ("comment", "ABC-7", "Gate", "plan", "--body-file", "-")
    result = run_craft(url, *args, cwd=craft_checkout, input=BODY)
    assert result.returncode == 0, result.stderr
    expected = "🤖 Gate: plan\n\nReview 1.\n\n**Blocking**\n1. A finding."
    assert fake.comments[0]["body"] == expected


BODY = "Review 1.\n\n**Blocking**\n1. A finding.\n"


@pytest.mark.parametrize("from_stdin", [False, True], ids=["file", "stdin"])
def test_comment_adds_a_body_below_the_head_line(
    craft_checkout: Path, board: Board, *, from_stdin: bool
) -> None:
    """A body file, or stdin for `-`, goes below the head line after a blank line."""
    fake, url = board
    fake.add_issue("ABC-7", "Comment", project=CLI_PROJECT)
    body_file = craft_checkout.parent / "body.md"
    body_file.write_text(BODY, encoding="utf-8")
    path = "-" if from_stdin else str(body_file)
    args = ("comment", "ABC-7", "review", "FAIL", "1 blocking", "--body-file", path)
    result = run_craft(url, *args, cwd=craft_checkout, input=BODY)
    assert result.returncode == 0, result.stderr
    expected = (
        "🤖 review: FAIL — 1 blocking\n\nReview 1.\n\n**Blocking**\n1. A finding."
    )
    assert fake.comments[0]["body"] == expected


@pytest.mark.parametrize(
    ("fields", "body"),
    [
        (("build", "", "line"), None),
        (("build", "success", "two\nlines"), None),
        (("build", "success", ""), None),
        (("build", "success", " "), None),
        (("build", "success", "line"), " \n"),
        (("build", "success", "line"), "missing"),
    ],
    ids=[
        "empty field",
        "newline",
        "empty line",
        "blank line",
        "empty body",
        "unreadable body file",
    ],
)
def test_comment_refuses_a_bad_field_or_body(
    craft_checkout: Path, board: Board, fields: tuple[str, ...], body: str | None
) -> None:
    """A bad head field or body exits 1, and no comment is posted."""
    fake, url = board
    fake.add_issue("ABC-7", "Comment", project=CLI_PROJECT)
    args = ["comment", "ABC-7", *fields]
    if body is not None:
        body_file = craft_checkout.parent / "body.md"
        if body != "missing":
            body_file.write_text(body, encoding="utf-8")
        args += ["--body-file", str(body_file)]
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert fake.comments == []
