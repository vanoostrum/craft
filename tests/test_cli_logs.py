# Copyright (C) 2026 Theo van Oostrum
"""`craft log decision`, `craft log finding`, and `craft log read`.

The logs are Linear documents of the fake Linear in `tests/cli_fakes.py`. A
hook on the fake plays a rival writer, which writes right after the CLI does.
"""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.cli_fakes import FakeLinear, Json
from tests.skill_text import CLI_PROJECT, run_craft

type Board = tuple[FakeLinear, str]

TODAY = datetime.now(UTC).date().isoformat()
OLD = "2026-12-01T00:00:00Z"
NEWER = "2026-12-02T00:00:00Z"
DECIDE = ("log", "decision", "--ticket", "ABC-7")
AGENT = (*DECIDE, "--kind", "agent", "--decision", "Use argparse")
LEVELS = ("--confidence", "high", "--stakes", "low")
FIND = (
    "log",
    "finding",
    "--source",
    "PR 12",
    "--label",
    "lens",
    "--what",
    "Dup in a.py",
)
# A log as Linear returns it: a heading, an intro line, and `* ` bullets.
FINDINGS = """# Findings log

The sweep reads this log.
- #0 · a line that is not an entry
* #5 · 2026-12-01 · PR 4 · open · lens · a · b · too many fields

* #1 · 2026-12-01 · PR 3 · open · lens · Long function in b.py
* #2 · 2026-12-02 · codebase review · open · rule candidate · Name the helper
"""
DECISIONS = """* #1 · 2026-12-01 · ABC-1 · answer · Keep · confidence high · stakes low
* #4 · 2026-12-02 · ABC-2 · agent · Use JSON · confidence medium · stakes medium
* #6 · 2026-12-03 · Abc app · merge approval · m1 · confidence n/a · stakes n/a
* #8 · 2026-12-04 · ABC-3 · agent · No prefix · high · low
"""
WRITES = {"CreateDocument", "UpdateDocument"}
REWRITES = 3


def log(fake: FakeLinear, title: str) -> str:
    """Return the content of the oldest document with this title."""
    held = sorted(
        (d for d in fake.documents if d["title"] == title), key=lambda d: d["createdAt"]
    )
    return str(held[0]["content"])


def writes(fake: FakeLinear) -> list[str]:
    """Return the document writes the CLI sent."""
    return [m for m in fake.mutations if m in WRITES]


RIVAL_DECISION = "ABC-9 · agent · Rival · confidence low · stakes low"
RIVAL_FINDING = "PR 9 · open · lens · Rival"


def rival(times: int, fields: str = RIVAL_DECISION) -> Callable[[Json], None]:
    """Return a hook that adds an entry with the CLI's new number, `times` times."""
    left = [times]

    def hook(document: Json) -> None:
        if left[0] == 0:
            return
        left[0] -= 1
        last = re.findall(r"#(\d+) · ", document["content"].splitlines()[-1])[0]
        document["content"] += f"\n- #{last} · {TODAY} · {fields}"

    return hook


def test_decision_creates_the_log_with_entry_1(
    craft_checkout: Path, board: Board
) -> None:
    """A missing Decision log is created in the project with entry `#1`."""
    fake, url = board
    result = run_craft(url, *AGENT, *LEVELS, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Decision log #1\n"
    line = (
        f"- #1 · {TODAY} · ABC-7 · agent · Use argparse · confidence high · stakes low"
    )
    assert log(fake, "Decision log") == FakeLinear.stored(line)
    assert fake.documents[0]["project"] == CLI_PROJECT


def test_decision_takes_one_more_than_the_highest_number(
    craft_checkout: Path, board: Board
) -> None:
    """A new entry goes below the others, numbered after the highest one."""
    fake, url = board
    fake.add_document("Decision log", DECISIONS, CLI_PROJECT, OLD)
    result = run_craft(url, *AGENT, *LEVELS, cwd=craft_checkout)
    assert result.stdout == "Decision log #7\n"
    assert log(fake, "Decision log").startswith(DECISIONS)
    assert log(fake, "Decision log").endswith(
        "· Use argparse · confidence high · stakes low"
    )


def test_a_merge_approval_writes_n_a(craft_checkout: Path, board: Board) -> None:
    """A merge approval takes no confidence or stakes, and writes `n/a` for both."""
    fake, url = board
    args = ("log", "decision", "--ticket", CLI_PROJECT, "--kind", "merge approval")
    result = run_craft(url, *args, "--decision", "cmsg_9", cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert log(fake, "Decision log").endswith("· confidence n/a · stakes n/a")


def test_an_overturned_decision_names_an_entry(
    craft_checkout: Path, board: Board
) -> None:
    """An `overturned` decision that names an entry of the log is written."""
    fake, url = board
    fake.add_document("Decision log", DECISIONS, CLI_PROJECT, OLD)
    args = (*DECIDE, "--kind", "overturned", "--decision", "#4: owner wants YAML")
    result = run_craft(url, *args, *LEVELS, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Decision log #7\n"


@pytest.mark.parametrize(
    "args",
    [
        (*DECIDE, "--kind", "guess", "--decision", "x", *LEVELS),
        (*AGENT, "--confidence", "high"),
        (*AGENT, "--confidence", "high", "--stakes", "huge"),
        (*DECIDE, "--kind", "merge approval", "--decision", "cmsg_9", *LEVELS),
        (*DECIDE, "--kind", "overturned", "--decision", "#5 was wrong", *LEVELS),
        (*DECIDE, "--kind", "agent", "--decision", " ", *LEVELS),
        (*DECIDE, "--kind", "agent", "--decision", "a · b", *LEVELS),
        (*DECIDE, "--kind", "agent", "--decision", "a\nb", *LEVELS),
    ],
    ids=[
        "unknown kind",
        "no stakes",
        "invalid stakes",
        "levels on a merge approval",
        "overturns no entry",
        "empty field",
        "separator in a field",
        "newline in a field",
    ],
)
def test_decision_refuses_a_bad_entry(
    craft_checkout: Path, board: Board, args: tuple[str, ...]
) -> None:
    """A bad decision exits 1, and Linear gets no write."""
    fake, url = board
    fake.add_document("Decision log", DECISIONS, CLI_PROJECT, OLD)
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert writes(fake) == []


def test_finding_creates_the_log_with_an_open_entry(
    craft_checkout: Path, board: Board
) -> None:
    """A finding is appended as `open`, in a new Findings log."""
    fake, url = board
    result = run_craft(url, *FIND, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Findings log #1\n"
    line = f"- #1 · {TODAY} · PR 12 · open · lens · Dup in a.py · fix none"
    assert log(fake, "Findings log") == FakeLinear.stored(line)


def test_a_status_change_keeps_every_other_line(
    craft_checkout: Path, board: Board
) -> None:
    """Only the status of the entry changes; the heading, intro, and bullets stay."""
    fake, url = board
    fake.add_document("Findings log", FINDINGS, CLI_PROJECT, OLD)
    args = ("log", "finding", "--entry", "2", "--status", "fixed")
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Findings log #2: fixed\n"
    expected = FINDINGS.replace(
        "review · open · rule candidate · Name the helper",
        "review · fixed · rule candidate · Name the helper · fix none",
    ).rstrip("\n")
    assert log(fake, "Findings log") == FakeLinear.stored(expected)


@pytest.mark.parametrize(
    "args",
    [
        ("--entry", "3", "--status", "fixed"),
        ("--entry", "two", "--status", "fixed"),
        ("--entry", "2", "--status", "done"),
        ("--entry", "2"),
        ("--entry", "2", "--status", "fixed", "--label", "lens"),
        ("--source", "PR 12", "--label", "lens"),
        ("--source", "PR 12", "--label", "lens", "--what", ""),
        ("--source", "PR · 12", "--label", "lens", "--what", "x"),
        ("--source", "PR 12", "--label", "lens", "--what", "a\nb"),
    ],
    ids=[
        "missing entry",
        "entry not a number",
        "invalid status",
        "no status",
        "both modes",
        "no what",
        "empty field",
        "separator in a field",
        "newline in a field",
    ],
)
def test_finding_refuses_a_bad_change(
    craft_checkout: Path, board: Board, args: tuple[str, ...]
) -> None:
    """A bad finding or status change exits 1, and Linear gets no write."""
    fake, url = board
    fake.add_document("Findings log", FINDINGS, CLI_PROJECT, OLD)
    result = run_craft(url, "log", "finding", *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert writes(fake) == []
    assert log(fake, "Findings log") == FINDINGS


def undo_status(times: int) -> Callable[[Json], None]:
    """Return a hook that sets entry `#2` back to `open`, `times` times."""
    left = [times]

    def hook(document: Json) -> None:
        if left[0] > 0:
            left[0] -= 1
            document["content"] = document["content"].replace("· fixed ·", "· open ·")

    return hook


@pytest.mark.parametrize(
    ("undone", "code", "count"), [(1, 0, 2), (1 + REWRITES, 1, 1 + REWRITES)]
)
def test_a_status_change_is_checked_and_rewritten(
    craft_checkout: Path, board: Board, undone: int, code: int, count: int
) -> None:
    """A status that another writer undid is written again, up to 3 times."""
    fake, url = board
    fake.add_document("Findings log", FINDINGS, CLI_PROJECT, OLD)
    fake.after_document_write.append(undo_status(undone))
    args = ("log", "finding", "--entry", "2", "--status", "fixed")
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == code
    assert len(writes(fake)) == count
    if code:
        assert "Findings log" in result.stderr
        assert "#2" in result.stderr


def read_log(url: str, checkout: Path, *args: str) -> list[Json]:
    """Run `craft log read` and return its JSON."""
    result = run_craft(url, "log", "read", *args, cwd=checkout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_read_parses_decisions_with_named_fields(
    craft_checkout: Path, board: Board
) -> None:
    """Each entry of the Decision log comes back with its named fields."""
    fake, url = board
    fake.add_document("Decision log", DECISIONS, CLI_PROJECT, OLD)
    entries = read_log(
        url, craft_checkout, "decision", "--ticket", "ABC-2", "--kind", "agent"
    )
    assert entries == [
        {
            "n": 4,
            "date": "2026-12-02",
            "ticket": "ABC-2",
            "kind": "agent",
            "decision": "Use JSON",
            "confidence": "medium",
            "stakes": "medium",
        }
    ]


def test_read_skips_other_lines_and_filters_findings(
    craft_checkout: Path, board: Board
) -> None:
    """A read skips the heading and the intro, and filters by status and source."""
    fake, url = board
    fake.add_document("Findings log", FINDINGS, CLI_PROJECT, OLD)
    assert [e["n"] for e in read_log(url, craft_checkout, "finding")] == [1, 2]
    held = read_log(
        url, craft_checkout, "finding", "--ticket", "PR 3", "--status", "open"
    )
    assert held == [
        {
            "n": 1,
            "date": "2026-12-01",
            "source": "PR 3",
            "status": "open",
            "label": "lens",
            "what": "Long function in b.py",
            "fix": None,
        }
    ]
    assert read_log(url, craft_checkout, "finding", "--status", "fixed") == []


def test_read_of_a_missing_log_prints_an_empty_list(
    craft_checkout: Path, board: Board
) -> None:
    """A log that does not exist yet reads as `[]`."""
    _, url = board
    assert read_log(url, craft_checkout, "decision") == []


def test_reads_and_writes_use_the_oldest_of_two_logs(
    craft_checkout: Path, board: Board
) -> None:
    """With two documents of one title, the CLI reads and writes the oldest."""
    fake, url = board
    newer = fake.add_document(
        "Findings log", "- #9 · 2026-12-09 · PR 9 · open · x · y", CLI_PROJECT, NEWER
    )
    fake.add_document("Findings log", FINDINGS, CLI_PROJECT, OLD)
    assert [e["n"] for e in read_log(url, craft_checkout, "finding")] == [1, 2]
    result = run_craft(url, *FIND, cwd=craft_checkout)
    assert result.stdout == "Findings log #3\n"
    assert read_log(url, craft_checkout, "finding")[-1]["what"] == "Dup in a.py"
    assert newer["content"].startswith("- #9")
    assert "Dup in a.py" not in newer["content"]


def test_a_shared_number_is_renumbered(craft_checkout: Path, board: Board) -> None:
    """When a rival takes the CLI's number, the CLI renumbers; both entries stay."""
    fake, url = board
    fake.add_document("Decision log", DECISIONS, CLI_PROJECT, OLD)
    fake.after_document_write.append(rival(1))
    result = run_craft(url, *AGENT, *LEVELS, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Decision log #8\n"
    entries = read_log(url, craft_checkout, "decision")
    assert [e["n"] for e in entries] == [1, 4, 6, 7, 8]
    assert [e["decision"] for e in entries[-2:]] == ["Rival", "Use argparse"]
    assert log(fake, "Decision log").startswith(DECISIONS)


def test_a_number_never_unique_fails_after_three_rewrites(
    craft_checkout: Path, board: Board
) -> None:
    """When the third rewrite shares its number too, the CLI names the log and entry."""
    fake, url = board
    fake.after_document_write.append(rival(1 + REWRITES))
    result = run_craft(url, *AGENT, *LEVELS, cwd=craft_checkout)
    assert result.returncode == 1
    assert len(writes(fake)) == 1 + REWRITES
    assert "Decision log" in result.stderr
    assert "Use argparse" in result.stderr


def test_read_refuses_a_filter_the_log_has_not(
    craft_checkout: Path, board: Board
) -> None:
    """`--kind` filters the Decision log only, and `--status` the Findings log only."""
    _, url = board
    result = run_craft(
        url, "log", "read", "finding", "--kind", "agent", cwd=craft_checkout
    )
    assert result.returncode == 1


def test_a_log_of_a_missing_project_exits_1(craft_checkout: Path, board: Board) -> None:
    """A Linear project that the team does not have is named, and nothing is written."""
    fake, url = board
    fake.team("ABC")["projects"].remove(CLI_PROJECT)
    result = run_craft(url, *FIND, cwd=craft_checkout)
    assert result.returncode == 1
    assert f"no Linear project {CLI_PROJECT}" in result.stderr
    assert writes(fake) == []


# A finding whose fields Linear rewrites: a URL, a file name, `_x_`, and one backtick.
PR_URL = "https://github.com/owner/abc/pull/12"
REWRITTEN = ("log", "finding", "--source", PR_URL, "--label", "lens")
WHAT = "Dup in a.py and _b_ with one ` tick"


def test_an_entry_that_linear_rewrites_is_written_once(
    craft_checkout: Path, board: Board
) -> None:
    """An entry passes the check after Linear links and escapes its fields."""
    fake, url = board
    result = run_craft(url, *REWRITTEN, "--what", WHAT, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Findings log #1\n"
    assert f"[{PR_URL}](<{PR_URL}>)" in log(fake, "Findings log")
    assert len(writes(fake)) == 1


def test_a_read_takes_out_linear_s_links_and_escapes(
    craft_checkout: Path, board: Board
) -> None:
    """A read gives the URL and the file name back, and `--ticket` matches the URL."""
    _, url = board
    run_craft(url, *REWRITTEN, "--what", WHAT, cwd=craft_checkout)
    held = read_log(url, craft_checkout, "finding", "--ticket", PR_URL)
    assert [(e["source"], e["what"]) for e in held] == [
        (PR_URL, "Dup in a.py and *b* with one ` tick")
    ]


def test_a_rewritten_entry_is_renumbered_once(
    craft_checkout: Path, board: Board
) -> None:
    """After a rival takes its number, the rewritten entry has one copy, renumbered."""
    fake, url = board
    fake.after_document_write.append(rival(1, RIVAL_FINDING))
    result = run_craft(url, *REWRITTEN, "--what", WHAT, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Findings log #2\n"
    assert log(fake, "Findings log").count(PR_URL) == 2  # noqa: PLR2004 - one link, its text and its target.
    result = run_craft(
        url, "log", "finding", "--entry", "2", "--status", "fixed", cwd=craft_checkout
    )
    assert result.returncode == 0, result.stderr
    assert read_log(url, craft_checkout, "finding", "--status", "fixed")[0]["n"] == 2  # noqa: PLR2004 - the renumbered entry.


# A field with a link that the writer typed, and a field with backslashes.
TYPED_LINK = f"Dup, see [the PR]({PR_URL})"
BACKSLASHES = r"Path C:\tmp\x in a test"


def test_a_status_change_keeps_a_link_that_the_writer_typed(
    craft_checkout: Path, board: Board
) -> None:
    """A status change keeps the target of a typed link; a read gives the link back."""
    fake, url = board
    run_craft(url, *FIND[:-1], TYPED_LINK, cwd=craft_checkout)
    result = run_craft(
        url, "log", "finding", "--entry", "1", "--status", "fixed", cwd=craft_checkout
    )
    assert result.returncode == 0, result.stderr
    line = f"- #1 · {TODAY} · PR 12 · fixed · lens · {TYPED_LINK} · fix none"
    assert log(fake, "Findings log") == FakeLinear.stored(line)
    held = read_log(url, craft_checkout, "finding", "--status", "fixed")
    assert [e["what"] for e in held] == [TYPED_LINK]


def test_a_backslash_in_a_field_reads_back(craft_checkout: Path, board: Board) -> None:
    """A backslash before a letter is no escape: a read gives the field as written."""
    _, url = board
    result = run_craft(url, *FIND[:-1], BACKSLASHES, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert [e["what"] for e in read_log(url, craft_checkout, "finding")] == [
        BACKSLASHES
    ]


# A log with both forms: old 4-field entries, new entries with a fix field,
# and a `<what>` that ends with a key, which is no fix field.
BOTH_FORMS = """# Findings log

* #1 · 2026-12-01 · PR 3 · open · lens · Long function in b.py
* #2 · 2026-12-02 · PR 4 · open · spec · Rename it · fix ABC-9
* #3 · 2026-12-03 · PR 5 · open · lens · Same as fix ABC-9
* #4 · 2026-12-04 · PR 6 · fixed · lens · Done before · fix none
* #5 · 2026-12-05 · PR 7 · open · lens · Another place · fix none
"""


def fix(entry: str, key: str, *more: str) -> tuple[str, ...]:
    """Return the arguments of `craft log finding --entry <n> --fix <key>`."""
    return ("log", "finding", "--entry", entry, "--fix", key, *more)


@pytest.fixture
def fix_board(board: Board) -> Board:
    """Return a board with the Findings log of both forms, and fix tickets.

    `ABC-9` and `ABC-10` are in the config's project, `ABC-11` in `Craft`, and
    `ABC-12` in another project.
    """
    fake, url = board
    fake.team("ABC")["projects"].append("Craft")
    fake.add_document("Findings log", BOTH_FORMS, CLI_PROJECT, OLD)
    for key, project in (
        ("ABC-9", CLI_PROJECT),
        ("ABC-10", CLI_PROJECT),
        ("ABC-11", "Craft"),
        ("ABC-12", "Other app"),
    ):
        fake.add_issue(key, f"Fix {key}", state="Backlog", project=project)
    return fake, url


def test_read_gives_the_fix_of_both_forms(craft_checkout: Path, fix_board: Board) -> None:
    """An old entry and `fix none` read as `null`; a key in `<what>` is no fix."""
    _, url = fix_board
    held = read_log(url, craft_checkout, "finding")
    assert [(e["n"], e["fix"]) for e in held] == [
        (1, None),
        (2, "ABC-9"),
        (3, None),
        (4, None),
        (5, None),
    ]
    assert held[2]["what"] == "Same as fix ABC-9"


def test_read_filters_by_fix(craft_checkout: Path, fix_board: Board) -> None:
    """`--fix <KEY>` gives only the entries that hold that key."""
    _, url = fix_board
    held = read_log(url, craft_checkout, "finding", "--fix", "ABC-9")
    assert [e["n"] for e in held] == [2]


def test_a_status_change_of_an_old_entry_writes_the_new_form(
    craft_checkout: Path, fix_board: Board
) -> None:
    """`--entry` finds an old entry; the rewrite adds `fix none`."""
    fake, url = fix_board
    args = ("log", "finding", "--entry", "1", "--status", "dropped")
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    line = "* #1 · 2026-12-01 · PR 3 · dropped · lens · Long function in b.py · fix none"
    assert FakeLinear.stored(line) in log(fake, "Findings log").splitlines()


@pytest.mark.parametrize(
    ("entry", "key", "more", "status"),
    [
        ("1", "ABC-10", (), "open"),
        ("5", "ABC-11", (), "open"),
        ("3", "ABC-10", ("--status", "fixed"), "fixed"),
    ],
    ids=["old entry", "craft project", "with a status"],
)
def test_fix_writes_the_key(  # noqa: PLR0913 - the fixtures and the case.
    craft_checkout: Path,
    fix_board: Board,
    entry: str,
    key: str,
    more: tuple[str, ...],
    status: str,
) -> None:
    """`--fix` writes the key into an `open` entry, with or without `--status`."""
    fake, url = fix_board
    result = run_craft(url, *fix(entry, key, *more), cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    held = read_log(url, craft_checkout, "finding", "--fix", key)
    assert [(e["n"], e["status"]) for e in held] == [(int(entry), status)]
    assert log(fake, "Findings log").count(f"fix {key}") == 1


def test_the_same_key_again_changes_nothing(
    craft_checkout: Path, fix_board: Board
) -> None:
    """`--fix` with the key the entry already holds exits 0 with no write."""
    fake, url = fix_board
    result = run_craft(url, *fix("2", "ABC-9"), cwd=craft_checkout)
    assert result.returncode == 0, result.stderr
    assert writes(fake) == []
    assert log(fake, "Findings log") == BOTH_FORMS


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (fix("1", "ABC-99"), "Entity not found"),
        (fix("1", "ABC-12"), "Other app"),
        (fix("4", "ABC-9"), "not open"),
        (fix("2", "ABC-10"), "ABC-9"),
        (fix("9", "ABC-9"), "no entry #9"),
        (fix("1", "ABC-9", "--status", "done"), "--status"),
        (fix("1", "ABC-9", "--what", "x"), "--entry"),
    ],
    ids=[
        "unknown key",
        "other project",
        "entry not open",
        "another fix key",
        "missing entry",
        "invalid status",
        "both modes",
    ],
)
def test_fix_refuses(
    craft_checkout: Path, fix_board: Board, args: tuple[str, ...], error: str
) -> None:
    """A refused `--fix` exits 1 with its reason, and changes nothing."""
    fake, url = fix_board
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert error in result.stderr
    assert writes(fake) == []
    assert log(fake, "Findings log") == BOTH_FORMS


def undo_fix(times: int) -> Callable[[Json], None]:
    """Return a hook that takes the key `ABC-10` out again, `times` times."""
    left = [times]

    def hook(document: Json) -> None:
        if left[0] > 0:
            left[0] -= 1
            document["content"] = document["content"].replace("fix ABC-10", "fix none")

    return hook


@pytest.mark.parametrize(
    ("undone", "code", "count"), [(1, 0, 2), (1 + REWRITES, 1, 1 + REWRITES)]
)
def test_a_fix_is_checked_and_rewritten(  # noqa: PLR0913 - the fixtures and the case.
    craft_checkout: Path, fix_board: Board, undone: int, code: int, count: int
) -> None:
    """A fix key that another writer took out is written again, up to 3 times."""
    fake, url = fix_board
    fake.after_document_write.append(undo_fix(undone))
    result = run_craft(url, *fix("5", "ABC-10"), cwd=craft_checkout)
    assert result.returncode == code
    assert len(writes(fake)) == count
    if code:
        assert "#5" in result.stderr
        assert "ABC-10" in result.stderr
