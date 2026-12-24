# Copyright (C) 2026 Theo van Oostrum
"""`craft ticket create`: a short ticket in Backlog, checked before any write.

The CLI runs as a subprocess in a real git checkout, against the fake Linear of
`tests/cli_fakes.py`.
"""

from pathlib import Path

import pytest

from tests.cli_fakes import (
    CLI_PARTS,
    CLI_PROJECT,
    CLI_TEAM,
    TICKET_BODY,
    Board,
    FakeLinear,
    run_craft,
    write_parts,
)
from tests.helpers import COMPLEXITY_LIMIT

BODY = TICKET_BODY
PLAN = "ABC-1"
BLOCKERS = ("ABC-2", "ABC-3")
# The next key of the board below: three issues exist.
NEW = "ABC-4"


def plan_board(fake: FakeLinear) -> None:
    """Add a plan ticket, two blockers, and the label `ui`."""
    fake.add_issue(PLAN, "Plan: Version", state="Specifying", project=CLI_PROJECT)
    for key in BLOCKERS:
        fake.add_issue(key, f"Blocker {key}", state="Backlog", project=CLI_PROJECT)
    fake.team(CLI_TEAM)["labels"].append("ui")


def create(
    craft_checkout: Path, url: str, *args: str, body: str = BODY
) -> tuple[int, str, str]:
    """Run `craft ticket create` with the body on stdin; return code and output."""
    command = ("ticket", "create", "--body-file", "-", *args)
    result = run_craft(url, *command, cwd=craft_checkout, input=body)
    return result.returncode, result.stdout, result.stderr


def test_create_makes_a_backlog_ticket_in_the_project(
    craft_checkout: Path, board: Board
) -> None:
    """With only a title and a body, the ticket is in Backlog, with No priority."""
    fake, url = board
    plan_board(fake)
    code, stdout, stderr = create(craft_checkout, url, "--title", "Show the version")
    assert code == 0, stderr
    assert stdout == f"{NEW} https://linear.example/issue/{NEW}\n"
    ticket = fake.issues[NEW]
    assert ticket["title"] == "Show the version"
    assert ticket["description"] == BODY.rstrip("\n")
    assert ticket["project"] == CLI_PROJECT
    assert fake.issue_state(NEW) == "Backlog"
    assert ticket["priority"] == 0
    assert ticket["parent"] is None


def full_args(*labels: str) -> list[str]:
    """Return the arguments that set every option of a new ticket."""
    args = ["--title", "Show the version", "--parent", PLAN]
    for key in BLOCKERS:
        args += ["--blocked-by", key]
    for label in labels:
        args += ["--label", label]
    return [*args, "--milestone", "Version: Core", "--priority", "High"]


def test_create_sets_every_option(craft_checkout: Path, board: Board) -> None:
    """Parent, blockers, labels, milestone, and priority; a missing label is created."""
    fake, url = board
    plan_board(fake)
    code, _, stderr = create(craft_checkout, url, *full_args("ui", "cli"))
    assert code == 0, stderr
    ticket = fake.issues[NEW]
    high = 2  # Linear's number for the priority High.
    assert ticket["parent"] == PLAN
    assert ticket["blocked_by"] == list(BLOCKERS)
    assert ticket["labels"] == ["ui", "cli"]
    assert ticket["milestone"] == "Version: Core"
    assert ticket["priority"] == high
    assert fake.team(CLI_TEAM)["labels"] == ["ui", "cli"]
    assert fake.milestones == {CLI_PROJECT: ["Version: Core"]}
    assert fake.issue_state(NEW) == "Backlog"


def test_create_writes_each_relation_while_the_ticket_is_in_backlog(
    craft_checkout: Path, board: Board
) -> None:
    """No `craft next` can print the ticket before all its blockers are set."""
    fake, url = board
    plan_board(fake)
    code, _, stderr = create(craft_checkout, url, *full_args())
    assert code == 0, stderr
    assert fake.relation_write_states == ["Backlog"] * len(BLOCKERS)


def test_create_reuses_an_existing_milestone(
    craft_checkout: Path, board: Board
) -> None:
    """A milestone that the project has is used, not created again."""
    fake, url = board
    plan_board(fake)
    fake.milestones[CLI_PROJECT] = ["Version: Core"]
    code, _, stderr = create(craft_checkout, url, *full_args())
    assert code == 0, stderr
    assert fake.milestones == {CLI_PROJECT: ["Version: Core"]}
    assert "CreateMilestone" not in fake.mutations
    assert fake.issues[NEW]["milestone"] == "Version: Core"


def test_create_again_with_the_parent_makes_no_duplicate(
    craft_checkout: Path, board: Board
) -> None:
    """A sub-issue with the same title gets the missing parts and keeps its state."""
    fake, url = board
    plan_board(fake)
    fake.add_issue(
        NEW,
        "Show the version",
        state="Todo",
        project=CLI_PROJECT,
        parent=PLAN,
        blocked_by=BLOCKERS[:1],
    )
    code, stdout, stderr = create(craft_checkout, url, *full_args("ui"))
    assert code == 0, stderr
    assert stdout == f"{NEW} https://linear.example/issue/{NEW}\n"
    assert "CreateIssue" not in fake.mutations
    assert len(fake.issues) == len((PLAN, *BLOCKERS, NEW))
    ticket = fake.issues[NEW]
    assert ticket["blocked_by"] == list(BLOCKERS)
    assert ticket["labels"] == ["ui"]
    assert ticket["milestone"] == "Version: Core"
    assert fake.issue_state(NEW) == "Todo"


def test_create_with_a_parent_of_other_sub_issues_makes_a_new_ticket(
    craft_checkout: Path, board: Board
) -> None:
    """A parent whose sub-issues have other titles gets one more sub-issue."""
    fake, url = board
    plan_board(fake)
    fake.add_issue("ABC-4", "Other work", project=CLI_PROJECT, parent=PLAN)
    code, stdout, stderr = create(craft_checkout, url, *full_args())
    assert code == 0, stderr
    assert stdout.startswith("ABC-5 ")
    assert fake.issues["ABC-5"]["parent"] == PLAN
    assert fake.issues["ABC-4"]["title"] == "Other work"


def test_create_twice_adds_nothing_the_second_time(
    craft_checkout: Path, board: Board
) -> None:
    """A rerun of the same create writes no relation, label, or milestone again."""
    fake, url = board
    plan_board(fake)
    assert create(craft_checkout, url, *full_args("ui"))[0] == 0
    writes = len(fake.mutations)
    code, stdout, stderr = create(craft_checkout, url, *full_args("ui"))
    assert code == 0, stderr
    assert stdout.startswith(f"{NEW} ")
    assert len(fake.mutations) == writes
    assert fake.issues[NEW]["blocked_by"] == list(BLOCKERS)


def test_create_blocks_existing_tickets(craft_checkout: Path, board: Board) -> None:
    """Each `--blocks` ticket is blocked by the new one, and keeps its blockers."""
    fake, url = board
    plan_board(fake)
    fake.issues[BLOCKERS[0]]["blocked_by"] = [PLAN]
    args = ["--title", "T", *(a for key in BLOCKERS for a in ("--blocks", key))]
    code, _, stderr = create(craft_checkout, url, *args)
    assert code == 0, stderr
    assert fake.issues[BLOCKERS[0]]["blocked_by"] == [PLAN, NEW]
    assert fake.issues[BLOCKERS[1]]["blocked_by"] == [NEW]
    assert fake.issues[NEW]["blocked_by"] == []


def test_create_again_adds_no_second_blocks_relation(
    craft_checkout: Path, board: Board
) -> None:
    """A rerun, and a key given twice in another case, add the relation once."""
    fake, url = board
    plan_board(fake)
    blocked = BLOCKERS[0]
    args = ["--title", "T", "--parent", PLAN, "--blocks", blocked]
    assert create(craft_checkout, url, *args, "--blocks", blocked.lower())[0] == 0
    code, stdout, stderr = create(craft_checkout, url, *args)
    assert code == 0, stderr
    assert stdout.startswith(f"{NEW} ")
    assert fake.issues[blocked]["blocked_by"] == [NEW]


def test_create_accepts_a_subheading(craft_checkout: Path, board: Board) -> None:
    """A `###` line inside a section is part of the body."""
    fake, url = board
    plan_board(fake)
    body = BODY + "\n### Screens\n\nThe version page.\n"
    code, _, stderr = create(craft_checkout, url, "--title", "T", body=body)
    assert code == 0, stderr
    assert "### Screens" in fake.issues[NEW]["description"]


INTENT = "## Intent\n\nWhy.\n"
CRITERIA = "## Acceptance criteria\n\n1. It works.\n"


@pytest.mark.parametrize(
    ("args", "body"),
    [
        (("--title", "T"), CRITERIA),
        (("--title", "T"), INTENT),
        (("--title", "T"), INTENT + INTENT + CRITERIA),
        (("--title", "T"), INTENT + CRITERIA + CRITERIA),
        (("--title", "T"), CRITERIA + INTENT),
        (("--title", "T"), "## Intent\n\n" + CRITERIA),
        (("--title", "T"), INTENT + "## Acceptance criteria\n\n"),
        (("--title", "T"), "Text.\n\n" + INTENT + CRITERIA),
        (("--title", "T"), INTENT + CRITERIA + "## Notes\n\nMore.\n"),
        (("--title", " "), BODY),
        (("--title", "T"), " \n"),
        (("--title", "T", "--blocked-by", "ABC-99"), BODY),
        (("--title", "T", "--blocks", "ABC-99"), BODY),
        (("--title", "T", "--parent", "ABC-99"), BODY),
        (("--title", "T", "--priority", "Highest"), BODY),
    ],
    ids=[
        "no intent",
        "no criteria",
        "intent twice",
        "criteria twice",
        "criteria first",
        "empty intent",
        "empty criteria",
        "text before intent",
        "other heading",
        "empty title",
        "empty body",
        "unknown blocker",
        "unknown blocked ticket",
        "unknown parent",
        "unknown priority",
    ],
)
def test_create_refuses_and_writes_nothing(
    craft_checkout: Path, board: Board, args: tuple[str, ...], body: str
) -> None:
    """A bad body, title, blocker, parent, or priority exits 1 before any write."""
    fake, url = board
    plan_board(fake)
    keys = set(fake.issues)
    code, _, stderr = create(craft_checkout, url, *args, body=body)
    assert code == 1
    assert stderr.startswith("craft: ")
    assert fake.mutations == []
    assert set(fake.issues) == keys


def test_create_adds_a_part_that_the_config_holds(
    craft_checkout: Path, board: Board
) -> None:
    """The part's label is created and added, also when it is given twice."""
    fake, url = board
    plan_board(fake)
    write_parts(craft_checkout, CLI_PARTS)
    code, _, stderr = create(
        craft_checkout, url, *full_args("ui", "part:ios", "part:ios")
    )
    assert code == 0, stderr
    assert fake.issues[NEW]["labels"] == ["ui", "part:ios"]


@pytest.mark.parametrize(
    "labels",
    [("part:android",), ("ui", "part:ios", "part:web")],
    ids=["unknown part", "two parts"],
)
def test_create_refuses_a_wrong_part_and_writes_nothing(
    craft_checkout: Path, board: Board, labels: tuple[str, ...]
) -> None:
    """An unknown part and a second part exit 1 before the ticket exists."""
    fake, url = board
    plan_board(fake)
    write_parts(craft_checkout, CLI_PARTS)
    code, stdout, stderr = create(craft_checkout, url, *full_args(*labels))
    assert (code, stdout) == (1, "")
    assert labels[-1] in stderr
    assert fake.mutations == []
    assert NEW not in fake.issues


def test_create_again_refuses_a_second_part_of_the_sub_issue(
    craft_checkout: Path, board: Board
) -> None:
    """A sub-issue of the same title that has another part gets no write."""
    fake, url = board
    plan_board(fake)
    write_parts(craft_checkout, CLI_PARTS)
    held = ("part:web",)
    fake.add_issue(
        NEW, "Show the version", project=CLI_PROJECT, parent=PLAN, labels=held
    )
    code, stdout, stderr = create(craft_checkout, url, *full_args("part:ios"))
    assert (code, stdout) == (1, "")
    assert "part:web" in stderr
    assert fake.mutations == []


def test_create_refuses_an_unreadable_body_file(
    craft_checkout: Path, board: Board
) -> None:
    """A body file that does not exist exits 1, and nothing is written."""
    fake, url = board
    missing = str(craft_checkout.parent / "missing.md")
    args = ("ticket", "create", "--title", "T", "--body-file", missing)
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert fake.mutations == []


@pytest.mark.parametrize(
    "args",
    [("--body-file", "-"), ("--title", "T")],
    ids=["no title", "no body file"],
)
def test_create_without_title_or_body_file_is_a_usage_error(
    craft_checkout: Path, board: Board, args: tuple[str, ...]
) -> None:
    """A missing `--title` or `--body-file` exits 2."""
    fake, url = board
    usage_error = 2
    result = run_craft(url, "ticket", "create", *args, cwd=craft_checkout, input=BODY)
    assert result.returncode == usage_error
    assert fake.mutations == []


def test_every_request_of_a_full_create_is_within_linear_s_limit(
    craft_checkout: Path, board: Board
) -> None:
    """With parent, blockers, labels, and milestone, no request is over 10,000."""
    fake, url = board
    plan_board(fake)
    code, _, stderr = create(craft_checkout, url, *full_args("ui", "cli"))
    assert code == 0, stderr
    assert max(fake.complexities) <= COMPLEXITY_LIMIT


def test_create_shows_linear_s_refusal_of_a_too_complex_query(
    craft_checkout: Path, board: Board
) -> None:
    """Over the limit, the CLI prints Linear's message and writes nothing."""
    fake, url = board
    plan_board(fake)
    fake.complexity_limit = 600  # Under the 663 that `TicketSetup` costs.
    code, stdout, stderr = create(craft_checkout, url, "--title", "Show the version")
    assert code == 1
    assert stdout == ""
    assert stderr == (
        "craft: Linear refused: The query is too complex. Complexity: 663. "
        "Maximum allowed complexity: 600.\n"
    )
    assert fake.mutations == []
