# Copyright (C) 2026 Theo van Oostrum
"""`craft pr` and `craft attempts`.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py` and the fake GitHub of `tests/github_fakes.py`.
"""

import json
from http import HTTPStatus
from pathlib import Path

import pytest

from tests.cli_fakes import FakeLinear
from tests.github_fakes import FakeGitHub
from tests.skill_text import CLI_BASE, CLI_PROJECT, git, run_craft

type Board = tuple[FakeLinear, str]
type GitHub = tuple[FakeGitHub, dict[str, str]]

BRANCH = "abc-7/add-the-version-endpoint"
TITLE = "[ABC-7] Add the version endpoint"
PR_URL = "https://github.com/owner/abc/pull/1"
# More than one page of Linear comments: the CLI asks for 100 at a time.
TWO_PAGES = 101


@pytest.fixture
def branch(craft_checkout: Path, board: Board) -> Path:
    """Return the checkout on the ticket branch of ABC-7, a ticket of the board."""
    board[0].add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    git(craft_checkout, "checkout", "-q", "-b", BRANCH)
    return craft_checkout


def craft_pr(
    board: Board, github: GitHub, repo: Path, body: str = "Body one\n"
) -> tuple[int, str, str]:
    """Run `craft pr ABC-7` with a body on stdin; return code, stdout, stderr."""
    args = ("pr", "ABC-7", "--body-file", "-")
    result = run_craft(board[1], *args, cwd=repo, input=body, gh=github[1])
    return result.returncode, result.stdout, result.stderr


def test_pr_opens_a_pr_from_the_ticket_branch(
    branch: Path, board: Board, github: GitHub
) -> None:
    """With no open PR, `craft pr` opens one into the base and prints its URL."""
    fake, gh = board[0], github[0]
    code, out, err = craft_pr(board, github, branch)
    assert (code, out) == (0, f"{PR_URL}\n"), err
    [write] = gh.writes()
    assert (write.method, write.endpoint) == ("POST", "repos/owner/abc/pulls")
    assert write.body == {
        "title": TITLE,
        "head": BRANCH,
        "base": CLI_BASE,
        "body": "Body one",
    }
    assert (fake.mutations, fake.comments) == ([], [])


def test_pr_reads_the_body_from_a_file_and_takes_a_lowercase_key(
    branch: Path, board: Board, github: GitHub
) -> None:
    """`--body-file <path>` reads the file; the key is taken without regard to case."""
    (branch.parent / "body.md").write_text("From a file\n", encoding="utf-8")
    args = ("pr", "abc-7", "--body-file", str(branch.parent / "body.md"))
    result = run_craft(board[1], *args, cwd=branch, gh=github[1])
    assert result.returncode == 0, result.stderr
    assert github[0].pulls[0]["body"] == "From a file"
    assert github[0].pulls[0]["title"] == TITLE


@pytest.mark.parametrize("body", ["", " \n\n"], ids=["empty", "blank"])
def test_pr_refuses_an_empty_body(
    branch: Path, board: Board, github: GitHub, body: str
) -> None:
    """An empty body exits 1, and GitHub gets no write."""
    code, out, err = craft_pr(board, github, branch, body)
    assert (code, out) == (1, "")
    assert err.startswith("craft: the body file - is empty")
    assert github[0].writes() == []


def test_pr_refuses_an_unreadable_body_file(
    branch: Path, board: Board, github: GitHub
) -> None:
    """A body file that cannot be read exits 1, and GitHub gets no write."""
    args = ("pr", "ABC-7", "--body-file", str(branch.parent / "missing.md"))
    result = run_craft(board[1], *args, cwd=branch, gh=github[1])
    assert result.returncode == 1
    assert result.stderr.startswith("craft: cannot read the body file")
    assert github[0].calls == []


def test_a_second_run_updates_the_same_pr(
    branch: Path, board: Board, github: GitHub
) -> None:
    """A resumed run updates the title and body of its PR, and opens no second PR."""
    craft_pr(board, github, branch)
    board[0].issues["ABC-7"]["title"] = "Add the version route"
    code, out, err = craft_pr(board, github, branch, "Body two\n")
    assert (code, out) == (0, f"{PR_URL}\n"), err
    assert [w.method for w in github[0].writes()] == ["POST", "PATCH"]
    [pull] = github[0].pulls
    assert (pull["title"], pull["body"]) == (
        "[ABC-7] Add the version route",
        "Body two",
    )
    assert github[0].writes()[1].endpoint == "repos/owner/abc/pulls/1"


@pytest.mark.parametrize(
    ("pulls", "checkout", "why"),
    [
        ([], "feature/version", "branch feature/version does not start with abc-7/"),
        ([BRANCH, f"{BRANCH}-2"], BRANCH, "2 open PRs for ABC-7"),
        ([f"{BRANCH}-2"], BRANCH, f"from {BRANCH}-2, not {BRANCH}"),
    ],
    ids=["branch without the prefix", "two open PRs", "PR from another branch"],
)
def test_pr_refuses_without_a_write(  # noqa: PLR0913, PLR0917 - three fixtures and a case.
    branch: Path,
    board: Board,
    github: GitHub,
    pulls: list[str],
    checkout: str,
    why: str,
) -> None:
    """No prefix, two PRs, or another branch's PR: exit 1, and no write."""
    for ref in pulls:
        github[0].add_pull(ref, "abc")
    git(branch, "checkout", "-q", "-B", checkout)
    code, out, err = craft_pr(board, github, branch)
    assert (code, out) == (1, "")
    assert err.startswith("craft: ")
    assert why in err
    assert github[0].writes() == []


def test_pr_shows_github_s_refusal(branch: Path, board: Board, github: GitHub) -> None:
    """A failed `gh` call exits 1 with GitHub's message, without `gh:` and the code."""
    github[0].down = (HTTPStatus.SERVICE_UNAVAILABLE, "Service Unavailable")
    code, out, err = craft_pr(board, github, branch)
    assert (code, out, err) == (1, "", "craft: GitHub refused: Service Unavailable\n")


def attempts(board: Board, repo: Path) -> tuple[int, str, str]:
    """Run `craft attempts ABC-7`; return code, stdout, stderr."""
    result = run_craft(board[1], "attempts", "ABC-7", cwd=repo)
    return result.returncode, result.stdout, result.stderr


def at(minute: int) -> str:
    """Return an ISO time on the day of the test comments, at a minute."""
    return f"2026-12-17T{minute // 60:02d}:{minute % 60:02d}:00Z"


@pytest.mark.parametrize(
    ("comments", "count"),
    [
        ([], 0),
        ([(1, "🤖 build: retry 1 of 4 — CI failed on lint")], 1),
        (
            [
                (4, "🤖 build: retry 1 of 4 — review failed"),
                (2, "🤖 build: retry 2 of 4 — CI failed"),
                (1, "🤖 build: retry 1 of 4 — CI failed"),
                (3, "🤖 build: escalated — spec approach: the spec splits the CLI"),
                (5, "🤖 review: failed — 2 blocking"),
            ],
            1,
        ),
        (
            [
                (1, "🤖 build: retry 3 of 4 — CI failed"),
                (2, "🤖 resume: the run goes on in a new thread"),
                (3, "🤖 review: failed — 1 blocking"),
            ],
            0,
        ),
        ([(1, "🤖 review: failed — 1 blocking"), (2, "Owner: retry 2 of 4")], 0),
    ],
    ids=[
        "no comments",
        "one retry",
        "retry after an escalation, in mixed order",
        "no retry after a resume",
        "review failures and owner comments",
    ],
)
def test_attempts_counts_the_retries_since_the_last_reset(
    craft_checkout: Path, board: Board, comments: list[tuple[int, str]], count: int
) -> None:
    """The latest retry `<n>` after the latest escalation or resume, else 0."""
    board[0].add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    for minute, body in comments:
        board[0].add_comment("ABC-7", body, at(minute))
    code, out, err = attempts(board, craft_checkout)
    assert code == 0, err
    assert json.loads(out) == count


def test_attempts_reads_every_page(craft_checkout: Path, board: Board) -> None:
    """A retry comment on the second page of comments counts."""
    fake = board[0]
    fake.add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    for minute in range(TWO_PAGES - 1):
        fake.add_comment("ABC-7", "🤖 build: retry 1 of 4 — CI failed", at(minute))
    fake.add_comment("ABC-7", "🤖 build: retry 4 of 4 — CI failed", at(TWO_PAGES))
    code, out, err = attempts(board, craft_checkout)
    assert (code, json.loads(out)) == (0, 4), err


def test_attempts_shows_linear_s_refusal_on_a_later_page(
    craft_checkout: Path, board: Board
) -> None:
    """A Linear error on the second page prints no number and exits 1."""
    fake = board[0]
    fake.add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    for minute in range(TWO_PAGES):
        fake.add_comment("ABC-7", "🤖 build: retry 1 of 4 — CI failed", at(minute))
    fake.comments_fail_after = TWO_PAGES - 1
    code, out, err = attempts(board, craft_checkout)
    assert (code, out, err) == (1, "", "craft: Linear refused: Rate limit exceeded\n")
