# Copyright (C) 2026 Theo van Oostrum
"""`craft merge`: its four checks, the squash merge, and a run again after a merge.

The CLI runs as a subprocess in a real git checkout on the base branch, against
the fake Linear of `tests/cli_fakes.py` and the fake GitHub of
`tests/github_fakes.py`.
"""

from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

import pytest

from tests.cli_fakes import FakeLinear, Json
from tests.github_fakes import Call, FakeGitHub
from tests.skill_text import CLI_CONFIG, CLI_PROJECT, run_craft

type Board = tuple[FakeLinear, str]
type GitHub = tuple[FakeGitHub, dict[str, str]]

BRANCH = "abc-7/add-the-version-endpoint"
HEAD = "abc123"
PUSHED = "2026-12-17T08:00:00Z"
BEFORE_PUSH = "2026-12-17T07:00:00Z"
AFTER_PUSH = "2026-12-17T09:00:00Z"
PASS_VERDICT = "Review of the PR.\n\nPASS — 0 blocking, 1 non-blocking\n"  # noqa: S105 - a verdict, not a password.
FAIL_VERDICT = (
    "Review of the PR.\n\nFAIL — 2 blocking, 0 non-blocking (follow-up review)"
)
NO_LEVELS = "confidence n/a · stakes n/a"
HIGH = "confidence high · stakes high"


def entry(n: int, ticket: str, kind: str, decision: str, levels: str = HIGH) -> str:
    """Return a Decision log entry as Linear stores it."""
    return f"* #{n} · 2026-12-16 · {ticket} · {kind} · {decision} · {levels}"


APPROVAL = entry(3, CLI_PROJECT, "merge approval", "m1", NO_LEVELS)
MERGED = "https://github.com/owner/abc/commit/squash1\n"
UNMET_ALL = [
    "craft: checks: e2e has no run",
    "craft: review: no verdict from an owner, member, or collaborator",
    "craft: approval: the Decision log has no merge approval for Abc app",
    "craft: base: dev has 2 commit(s) that the head lacks",
]
NO_CONFIG_CHECKS = "| Required CI checks | `checks`, `e2e` |"


@dataclass
class Merge:
    """A checkout on the base branch, with the fake Linear and the fake GitHub."""

    checkout: Path
    linear: FakeLinear
    url: str
    gh: FakeGitHub
    env: dict[str, str]

    def run(self) -> tuple[int, str, list[str]]:
        """Run `craft merge ABC-7`; return code, stdout, and the stderr lines."""
        args = ("merge", "ABC-7")
        result = run_craft(self.url, *args, cwd=self.checkout, gh=self.env)
        return result.returncode, result.stdout, result.stderr.splitlines()

    def merges(self) -> list[Call]:
        """Return the merge calls that the fake GitHub received."""
        return [c for c in self.gh.calls if c.method == "PUT"]


def run_record(name: str, conclusion: str | None, status: str = "completed") -> Json:
    """Return a check run as GitHub lists it."""
    return {"name": name, "status": status, "conclusion": conclusion}


def comment(body: str, created: str, association: str = "OWNER") -> Json:
    """Return a PR issue comment as GitHub lists it."""
    return {"body": body, "created_at": created, "author_association": association}


@pytest.fixture
def setup(craft_checkout: Path, board: Board, github: GitHub) -> Merge:
    """Return the checkout and fakes, with no PR yet."""
    return Merge(craft_checkout, board[0], board[1], github[0], github[1])


@pytest.fixture
def ready(setup: Merge) -> Merge:
    """Return the setup where every check of the PR of ABC-7 holds."""
    fake, gh = setup.linear, setup.gh
    fake.add_issue("ABC-7", "Add the version endpoint", project=CLI_PROJECT)
    fake.add_document("Decision log", APPROVAL, CLI_PROJECT, "2026-12-16T00:00:00Z")
    gh.add_pull(BRANCH, HEAD)
    gh.check_runs[HEAD] = [
        run_record("checks", "success"),
        run_record("e2e", "success"),
        run_record("metrics", "failure"),
    ]
    gh.pushes[BRANCH] = [
        {"after": "old999", "timestamp": "2026-12-17T06:00:00Z"},
        {"after": HEAD, "timestamp": PUSHED},
    ]
    gh.comments[1] = [comment(PASS_VERDICT, AFTER_PUSH)]
    return setup


def test_merge_squashes_the_pr_when_every_check_holds(ready: Merge) -> None:
    """One squash merge at the head sha, with the craft title and trailer."""
    code, out, err = ready.run()
    assert (code, out) == (0, MERGED), err
    [merge] = ready.merges()
    assert merge.endpoint == "repos/owner/abc/pulls/1/merge"
    assert merge.body == {
        "merge_method": "squash",
        "sha": HEAD,
        "commit_title": "[ABC-7] Add the version endpoint (#1)",
        "commit_message": "Craft-Issue: ABC-7",
    }
    assert (ready.linear.mutations, ready.linear.comments) == ([], [])


def test_merge_lists_every_unmet_check(ready: Merge) -> None:
    """With all four checks unmet, each gets its own line, and nothing merges."""
    ready.gh.check_runs[HEAD].pop(1)
    ready.gh.comments[1] = []
    ready.linear.documents.clear()
    ready.gh.behind[HEAD] = 2
    code, out, err = ready.run()
    assert (code, out, err) == (1, "", UNMET_ALL)
    assert ready.merges() == []
    assert (ready.linear.mutations, ready.linear.comments) == ([], [])


@pytest.mark.parametrize(
    ("runs", "why"),
    [
        ([run_record("checks", "success")], "e2e has no run"),
        (
            [run_record("checks", "success"), run_record("e2e", None, "in_progress")],
            "e2e is in_progress",
        ),
        (
            [run_record("checks", "failure"), run_record("e2e", "success")],
            "checks is failure",
        ),
        (
            [
                run_record("checks", "success"),
                run_record("e2e", "success"),
                run_record("e2e", "failure"),
            ],
            "e2e is failure",
        ),
    ],
    ids=["missing", "running", "failed", "one of two runs failed"],
)
def test_the_checks_check_fails_on_a_run_that_is_not_green(
    ready: Merge,
    runs: list[Json],
    why: str,
) -> None:
    """A missing, running, or failed run of a required name fails `checks`."""
    ready.gh.check_runs[HEAD] = runs
    code, _, err = ready.run()
    assert (code, err) == (1, [f"craft: checks: {why}"])
    assert ready.merges() == []


def test_neutral_and_skipped_runs_are_green(ready: Merge) -> None:
    """A run that ends `neutral` or `skipped` counts as green."""
    ready.gh.check_runs[HEAD] = [
        run_record("checks", "neutral"),
        run_record("e2e", "skipped"),
        run_record("e2e", "success"),
    ]
    code, out, err = ready.run()
    assert (code, out) == (0, MERGED), err


@pytest.mark.parametrize(
    ("head_value", "code", "err"),
    [
        ("`e2e`", 0, []),
        (
            "none yet",
            1,
            ["craft: checks: Required CI checks is `none yet` at the PR head"],
        ),
    ],
    ids=["set at the head", "none yet at the head"],
)
def test_none_yet_reads_the_checks_at_the_pr_head(
    ready: Merge,
    head_value: str,
    code: int,
    err: list[str],
) -> None:
    """With `none yet` in the checkout, the value in the PR head's config counts."""
    none_yet = CLI_CONFIG.replace(NO_CONFIG_CHECKS, "| Required CI checks | none yet |")
    (ready.checkout / ".claude" / "craft.md").write_text(none_yet, encoding="utf-8")
    at_head = CLI_CONFIG.replace(
        NO_CONFIG_CHECKS, f"| Required CI checks | {head_value} |"
    )
    ready.gh.files[".claude/craft.md", HEAD] = at_head
    ready.gh.check_runs[HEAD] = [run_record("e2e", "success")]
    result = ready.run()
    assert (result[0], result[2]) == (code, err)


@pytest.mark.parametrize(
    ("comments", "pushes", "why"),
    [
        (
            [comment(PASS_VERDICT, AFTER_PUSH, "NONE")],
            None,
            "no verdict from an owner, member, or collaborator",
        ),
        (
            [
                comment(PASS_VERDICT, BEFORE_PUSH),
                comment(FAIL_VERDICT, AFTER_PUSH, "MEMBER"),
            ],
            None,
            f"the latest verdict is FAIL ({AFTER_PUSH})",
        ),
        (
            [comment(PASS_VERDICT, BEFORE_PUSH)],
            None,
            f"the latest verdict ({BEFORE_PUSH}) is older than the head",
        ),
        (
            [comment(PASS_VERDICT, AFTER_PUSH)],
            [],
            f"no push record for the head {HEAD}",
        ),
        (
            [comment(f"{PASS_VERDICT}\nThe owner may still object.", AFTER_PUSH)],
            None,
            "no verdict from an owner, member, or collaborator",
        ),
        (
            [comment(PASS_VERDICT, AFTER_PUSH)],
            [{"after": HEAD, "timestamp": "2026-12-17T10:00:00Z"}],
            f"the latest verdict ({AFTER_PUSH}) is older than the head",
        ),
    ],
    ids=[
        "a stranger's PASS",
        "latest verdict FAIL",
        "verdict older than the push",
        "no push record",
        "verdict line above the last line",
        "pushed again after the PASS",
    ],
)
def test_the_review_check_needs_a_reviewer_s_pass_after_the_push(
    ready: Merge,
    comments: list[Json],
    pushes: list[Json] | None,
    why: str,
) -> None:
    """The latest reviewer verdict must be PASS and newer than the push of the head."""
    ready.gh.comments[1] = comments
    if pushes is not None:
        ready.gh.pushes[BRANCH] = pushes
    code, _, err = ready.run()
    assert (code, err) == (1, [f"craft: review: {why}"])
    assert ready.merges() == []


def test_a_collaborator_s_pass_after_a_stranger_s_fail_counts(ready: Merge) -> None:
    """Only verdicts of owners, members, and collaborators count."""
    ready.gh.comments[1] = [
        comment(PASS_VERDICT, AFTER_PUSH, "COLLABORATOR"),
        comment(FAIL_VERDICT, "2026-12-17T09:30:00Z", "CONTRIBUTOR"),
    ]
    code, out, err = ready.run()
    assert (code, out) == (0, MERGED), err


@pytest.mark.parametrize(
    "log",
    [
        "",
        f"{APPROVAL}\n{entry(4, CLI_PROJECT, 'overturned', '#3: stop merging')}",
        entry(3, "Other app", "merge approval", "m1", NO_LEVELS),
        entry(3, CLI_PROJECT, "agent", "merge approval"),
    ],
    ids=["no log", "overturned", "another project", "another kind"],
)
def test_the_approval_check_needs_a_standing_merge_approval(
    ready: Merge, log: str
) -> None:
    """A merge approval for the project that no later `overturned` entry names."""
    ready.linear.documents.clear()
    if log:
        ready.linear.add_document(
            "Decision log", log, CLI_PROJECT, "2026-12-16T00:00:00Z"
        )
    code, _, err = ready.run()
    why = "the Decision log has no merge approval for Abc app"
    assert (code, err) == (1, [f"craft: approval: {why}"])


def test_an_overturn_named_before_the_approval_does_not_revoke_it(ready: Merge) -> None:
    """Only a later `overturned` entry revokes the approval that it names."""
    ready.linear.documents[0]["content"] = (
        f"{entry(2, 'ABC-1', 'overturned', '#3 was premature')}\n{APPROVAL}"
    )
    code, out, err = ready.run()
    assert (code, out) == (0, MERGED), err


def test_the_base_check_fails_when_the_base_moved(ready: Merge) -> None:
    """A base with commits that the head lacks fails `base`."""
    ready.gh.behind[HEAD] = 1
    code, _, err = ready.run()
    assert (code, err) == (1, ["craft: base: dev has 1 commit(s) that the head lacks"])


def test_a_refused_merge_tries_no_other_way(ready: Merge) -> None:
    """GitHub's refusal exits 1 with its message, after one merge call."""
    ready.gh.merge_refusal = (
        HTTPStatus.METHOD_NOT_ALLOWED,
        "Pull Request is not mergeable",
    )
    code, out, err = ready.run()
    assert (code, out, err) == (
        1,
        "",
        ["craft: refused: Pull Request is not mergeable"],
    )
    assert len(ready.merges()) == 1
    assert ready.gh.pulls[0]["state"] == "open"


def test_a_run_again_after_the_merge_prints_the_merge_commit(ready: Merge) -> None:
    """A run that died after its merge runs again: same commit, no second merge."""
    first = ready.run()
    again = ready.run()
    assert first[:2] == again[:2] == (0, MERGED)
    assert len(ready.merges()) == 1


def test_merge_without_an_open_or_merged_pr_exits_1(setup: Merge) -> None:
    """With no PR for the ticket, nothing merges."""
    setup.gh.add_pull("abc-8/other", "def456")
    setup.gh.add_pull("abc-7/closed", "fed654", state="closed")
    code, out, err = setup.run()
    assert (code, out, err) == (
        1,
        "",
        ["craft: no open or merged PR for ABC-7 into dev"],
    )
    assert setup.merges() == []


def test_merge_shows_github_s_refusal(setup: Merge) -> None:
    """A failed `gh` call before the merge exits 1 with `GitHub refused:`."""
    setup.gh.down = (HTTPStatus.NOT_FOUND, "Not Found")
    code, out, err = setup.run()
    assert (code, out, err) == (1, "", ["craft: GitHub refused: Not Found"])
