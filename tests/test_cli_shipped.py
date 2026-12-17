# Copyright (C) 2026 Theo van Oostrum
"""`craft shipped`: the what shipped report on the ticket after a merge.

The CLI runs as a subprocess in a real git checkout on the base branch, against
the fake Linear of `tests/cli_fakes.py` and the fake GitHub of
`tests/github_fakes.py`.
"""

from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

import pytest

from tests.cli_fakes import FakeLinear
from tests.github_fakes import FakeGitHub
from tests.skill_text import CLI_PROJECT, run_craft

type Board = tuple[FakeLinear, str]
type GitHub = tuple[FakeGitHub, dict[str, str]]

KEY = "ABC-7"
PULL = "https://github.com/owner/abc/pull/1"
HEAD_LINE = f"🤖 shipped: success — {PULL}"
WHAT = "## What changed\n\nThe app shows its version on `/version`."
FOR_YOU = "## For you\n\n- Delete the branch `abc-7/add-the-version-endpoint`."
BODY = f"{WHAT}\n\n{FOR_YOU}\n"
COMMENT_PAGE = 100
LOST_REPLY = "Linear did not answer"


def entry(n: int, ticket: str, kind: str, decision: str) -> str:
    """Return a Decision log entry as Linear stores it."""
    levels = "confidence n/a · stakes n/a"
    if kind != "merge approval":
        levels = "confidence medium · stakes low"
    return f"* #{n} · 2026-12-16 · {ticket} · {kind} · {decision} · {levels}"


@dataclass
class Shipped:
    """A checkout with the fake Linear and the fake GitHub, and ABC-7 merged."""

    checkout: Path
    linear: FakeLinear
    url: str
    gh: FakeGitHub
    env: dict[str, str]

    def run(self, body: str = BODY, *args: str) -> tuple[int, str, list[str]]:
        """Run `craft shipped ABC-7 --body-file -`; return code, stdout, stderr lines.

        `args` replaces the arguments after `shipped` when given.
        """
        given = args or (KEY, "--body-file", "-")
        result = run_craft(
            self.url,
            "shipped",
            *given,
            cwd=self.checkout,
            input=body,
            gh=self.env,
        )
        return result.returncode, result.stdout, result.stderr.splitlines()

    def log(self, *lines: str) -> None:
        """Hold these entries in the Decision log of the project."""
        content = "\n".join(lines)
        self.linear.add_document(
            "Decision log", content, CLI_PROJECT, "2026-12-16T00:00:00Z"
        )

    def bodies(self) -> list[str]:
        """Return the body of each comment that the fake Linear holds."""
        return [c["body"] for c in self.linear.comments]


@pytest.fixture
def shipped(craft_checkout: Path, board: Board, github: GitHub) -> Shipped:
    """Return the checkout and fakes, with ABC-7 Done and its PR merged."""
    fake, gh = board[0], github[0]
    fake.add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    fake.add_issue("ABC-1", "Plan: Abc app", project=CLI_PROJECT)
    gh.add_pull(
        "abc-7/add-the-version-endpoint", "abc123", state="closed", merge_sha="m1"
    )
    return Shipped(craft_checkout, fake, board[1], gh, github[1])


def comment_url(n: int) -> str:
    """Return the URL the fake Linear gives the n-th comment of ABC-7."""
    return f"https://linear.example/issue/{KEY}#comment-{n}"


def test_shipped_posts_the_report_and_prints_its_url(shipped: Shipped) -> None:
    """The head line, the body, and the two Decision log sections before For you."""
    shipped.log(
        entry(1, KEY, "agent", "Read the package version"),
        entry(2, KEY, "criterion", "Old: a JSON body. New: plain text. Why: the ADR"),
        entry(3, KEY, "agent", "Cache the version at start"),
    )
    code, out, err = shipped.run()
    assert (code, out) == (0, f"{comment_url(1)}\n"), err
    assert shipped.bodies() == [
        (
            f"{HEAD_LINE}\n\n{WHAT}\n\n"
            "## Decisions the agent took\n\n"
            "- #1 · Read the package version · confidence medium · stakes low\n"
            "- #3 · Cache the version at start · confidence medium · stakes low\n\n"
            "## Adjusted criteria\n\n"
            "- #2 · Old: a JSON body. New: plain text. Why: the ADR"
            " · confidence medium · stakes low\n\n"
            f"{FOR_YOU}"
        )
    ]


def test_the_report_lists_only_the_ticket_s_agent_and_criterion_entries(
    shipped: Shipped,
) -> None:
    """Parent, other ticket, and other kinds stay out; an overturn is marked."""
    shipped.log(
        entry(1, "ABC-1", "agent", "A plan-wide choice"),
        entry(2, "ABC-8", "agent", "Another ticket's choice"),
        entry(3, KEY, "answer", "The owner's answer"),
        entry(4, CLI_PROJECT, "merge approval", "m1"),
        entry(5, "abc-7", "agent", "Name the route /version"),
        entry(6, "ABC-1", "overturned", "#5: the route is /about"),
        entry(7, KEY, "overturned", "#2 was wrong"),
    )
    code, _, err = shipped.run(f"{WHAT}\n")
    assert code == 0, err
    assert shipped.bodies() == [
        (
            f"{HEAD_LINE}\n\n{WHAT}\n\n"
            "## Decisions the agent took\n\n"
            "- #5 · Name the route /version · confidence medium · stakes low"
            " · overturned by #6"
        )
    ]


def test_with_no_entries_the_report_is_the_body_alone(shipped: Shipped) -> None:
    """No agent or criterion entry of the ticket: no empty heading."""
    shipped.log(entry(1, "ABC-8", "agent", "Another ticket's choice"))
    code, _, err = shipped.run()
    assert code == 0, err
    assert shipped.bodies() == [f"{HEAD_LINE}\n\n{WHAT}\n\n{FOR_YOU}"]


def test_without_for_you_the_sections_go_at_the_end(shipped: Shipped) -> None:
    """A body with no `## For you` gets the sections after its last line."""
    shipped.log(entry(1, KEY, "criterion", "Old: 200. New: 204. Why: no body"))
    code, _, err = shipped.run(f"{WHAT}\n")
    assert code == 0, err
    assert shipped.bodies() == [
        (
            f"{HEAD_LINE}\n\n{WHAT}\n\n"
            "## Adjusted criteria\n\n"
            "- #1 · Old: 200. New: 204. Why: no body · confidence medium · stakes low"
        )
    ]


def test_the_report_links_the_newest_merged_pr(shipped: Shipped) -> None:
    """Of two merged PRs of the ticket into the base, the newest one counts."""
    newer = shipped.gh.add_pull(
        "abc-7/fix-the-version", "def456", state="closed", merge_sha="m2"
    )
    newer["merged_at"] = "2026-12-17T10:00:00Z"
    shipped.gh.add_pull("abc-7/closed-unmerged", "fed654", state="closed")
    code, _, err = shipped.run(f"{WHAT}\n")
    assert code == 0, err
    head = f"🤖 shipped: success — {newer['html_url']}"
    assert shipped.bodies() == [f"{head}\n\n{WHAT}"]


@pytest.mark.parametrize(
    ("args", "body", "why"),
    [
        ((), "\n  \n", "craft: the body file - is empty"),
        (
            (KEY, "--body-file", "missing.md"),
            "",
            "craft: cannot read the body file missing.md:",
        ),
    ],
    ids=["empty body", "unreadable body"],
)
def test_a_bad_body_exits_1_before_any_read(
    shipped: Shipped, args: tuple[str, ...], body: str, why: str
) -> None:
    """An empty or unreadable body posts nothing and reads nothing."""
    code, out, err = shipped.run(body, *args)
    assert (code, out, len(err)) == (1, "", 1)
    assert err[0].startswith(why)
    assert (shipped.gh.calls, shipped.linear.auth) == ([], [])


@pytest.mark.parametrize(
    ("base", "state"),
    [("dev", "open"), ("main", "closed")],
    ids=["only an open PR", "merged into another base"],
)
def test_no_merged_pr_exits_1(shipped: Shipped, base: str, state: str) -> None:
    """With no merged PR of the ticket into the base, nothing is posted."""
    shipped.gh.pulls.clear()
    merge_sha = "m1" if state == "closed" else None
    shipped.gh.add_pull(
        "abc-7/add-the-version-endpoint",
        "abc123",
        base=base,
        state=state,
        merge_sha=merge_sha,
    )
    code, out, err = shipped.run()
    assert (code, out, err) == (1, "", ["craft: no merged PR for ABC-7 into dev"])
    assert shipped.linear.comments == []


def test_a_linear_error_exits_1_and_posts_nothing(shipped: Shipped) -> None:
    """A refused comment write shows Linear's message."""
    shipped.linear.fail("CreateComment", "Rate limit exceeded")
    code, out, err = shipped.run()
    assert (code, out, err) == (1, "", ["craft: Linear refused: Rate limit exceeded"])
    assert shipped.linear.comments == []


def test_a_github_error_exits_1_and_posts_nothing(shipped: Shipped) -> None:
    """A failed `gh` call shows GitHub's message."""
    shipped.gh.down = (HTTPStatus.NOT_FOUND, "Not Found")
    code, out, err = shipped.run()
    assert (code, out, err) == (1, "", ["craft: GitHub refused: Not Found"])
    assert shipped.linear.comments == []


def test_a_run_again_prints_the_first_report(shipped: Shipped) -> None:
    """A second run prints the URL of the report and posts no second one."""
    first = shipped.run()
    again = shipped.run()
    assert first[:2] == again[:2] == (0, f"{comment_url(1)}\n")
    assert len(shipped.bodies()) == 1


def test_a_run_again_after_a_lost_reply_posts_no_second_report(
    shipped: Shipped,
) -> None:
    """The first post lands but its reply fails; the next run finds that report."""
    shipped.linear.fail("CreateComment", LOST_REPLY, after_run=True)
    first = shipped.run()
    shipped.linear.failing.clear()
    again = shipped.run()
    assert first == (1, "", [f"craft: Linear refused: {LOST_REPLY}"])
    assert again[:2] == (0, f"{comment_url(1)}\n")
    assert len(shipped.bodies()) == 1


def test_a_report_on_a_later_page_of_comments_counts(shipped: Shipped) -> None:
    """The ticket's report after more than a page of comments is found."""
    for second in range(COMMENT_PAGE):
        shipped.linear.add_comment(
            KEY,
            "🤖 build: success — PR",
            f"2026-12-17T08:{second // 60:02d}:{second % 60:02d}Z",
        )
    shipped.linear.add_comment(KEY, f"{HEAD_LINE}\n\n{WHAT}", "2026-12-17T09:00:00Z")
    code, out, err = shipped.run()
    assert (code, out) == (0, f"{comment_url(COMMENT_PAGE + 1)}\n"), err
    assert len(shipped.bodies()) == COMMENT_PAGE + 1
