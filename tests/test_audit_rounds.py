# Copyright (C) 2026 Theo van Oostrum
"""`rounds.py` scores the Findings rounds measure from a PR's comments.

The script runs as a command, as the audit runs it. The comments are made up.
"""

import json
from pathlib import Path
from typing import Any

from tests.audit_fixtures import FOOTER, comments_file
from tests.skill_text import AUDIT_SCRIPTS, run_python

SCRIPT = AUDIT_SCRIPTS / "rounds.py"
VALUES = (
    "Rounds until PASS",
    "Blocking per round",
    "Failed round 1",
    "Five or more rounds",
)
NO_DATA = {"status": "no data", "values": dict.fromkeys(VALUES)}


def review(verdict: str) -> str:
    """Return a review comment that ends with a verdict line and the footer."""
    return f"## Blocking\n\nNone.\n\n{verdict}{FOOTER}"


def values(*found: float) -> dict[str, float]:
    """Return the four values of `rounds.py`, in order."""
    return dict(zip(VALUES, found, strict=True))


def rounds(tmp_path: Path, *bodies: str) -> dict[str, Any]:
    """Run `rounds.py` on comments with these bodies, and return its JSON."""
    done = run_python(SCRIPT, str(comments_file(tmp_path, *bodies)), check=True)
    return json.loads(done.stdout)


# Criterion 8: rounds and blocking findings.


def test_one_pass_is_one_round(tmp_path: Path) -> None:
    """A PR that passed in its full review."""
    out = rounds(tmp_path, review("PASS — 0 blocking, 2 non-blocking"))
    assert out == {"status": "PASS", "values": values(1, 0.0, 0, 0)}


def test_rounds_count_up_to_the_first_pass(tmp_path: Path) -> None:
    """Follow-up verdict lines count, and later comments do not."""
    out = rounds(
        tmp_path,
        review("FAIL — 3 blocking, 1 non-blocking"),
        "🤖 fix: fixed all three.",
        review("FAIL — 1 blocking, 0 non-blocking (follow-up review)"),
        review("PASS — 0 blocking, 1 non-blocking (follow-up review)"),
        review("FAIL — 9 blocking, 0 non-blocking (follow-up review)"),
    )
    assert out["status"] == "PASS"
    assert out["values"] == values(3, 4 / 3, 1, 0)


def test_a_pr_without_a_pass_gets_no_pass(tmp_path: Path) -> None:
    """Review focus 4: an escalated merge still counts its rounds."""
    out = rounds(
        tmp_path,
        review("FAIL — 2 blocking, 0 non-blocking"),
        review("FAIL — 2 blocking, 0 non-blocking (follow-up review)"),
    )
    assert out == {"status": "no PASS", "values": values(2, 2.0, 1, 0)}


def test_a_pr_without_a_verdict_line_has_no_data(tmp_path: Path) -> None:
    """Such as a review from before craft 2.9.0, with a bare PASS."""
    out = rounds(tmp_path, review("PASS"), "Looks good.")
    assert out == NO_DATA


def test_a_pr_without_comments_has_no_data(tmp_path: Path) -> None:
    """An empty comment list."""
    assert rounds(tmp_path) == NO_DATA


def test_a_quoted_verdict_line_is_not_a_round(tmp_path: Path) -> None:
    """Only a line that holds only the verdict counts, at most one per comment."""
    out = rounds(
        tmp_path,
        review("FAIL — 1 blocking, 0 non-blocking"),
        "The review said `FAIL — 1 blocking, 0 non-blocking`, fixed now.",
        "> FAIL — 1 blocking, 0 non-blocking\n\nFixed.",
        review("PASS — 0 blocking, 0 non-blocking (follow-up review)"),
    )
    assert out["values"]["Rounds until PASS"] == 2  # noqa: PLR2004 - FAIL, then PASS.


def test_one_comment_counts_once(tmp_path: Path) -> None:
    """A comment that holds two verdict lines counts its last one."""
    body = "FAIL — 4 blocking, 0 non-blocking\n\nPASS — 0 blocking, 0 non-blocking"
    out = rounds(tmp_path, body)
    assert out["values"] == values(1, 0.0, 0, 0)


# CRAFT-120 criterion 6: Failed round 1 and Five or more rounds.

FAIL = "FAIL — 1 blocking, 0 non-blocking (follow-up review)"
PASSED = "PASS — 0 blocking, 0 non-blocking (follow-up review)"


def test_a_first_round_fail_counts_once(tmp_path: Path) -> None:
    """Failed round 1 reads only the first verdict line."""
    out = rounds(tmp_path, review("FAIL — 2 blocking, 0 non-blocking"), review(PASSED))
    assert out["values"]["Failed round 1"] == 1
    out = rounds(tmp_path, review("PASS — 0 blocking, 0 non-blocking"), review(FAIL))
    assert out["values"]["Failed round 1"] == 0


def test_five_rounds_up_to_the_first_pass_count(tmp_path: Path) -> None:
    """Four FAILs and then a PASS: five rounds."""
    out = rounds(tmp_path, *[review(FAIL)] * 4, review(PASSED))
    assert out["values"]["Five or more rounds"] == 1


def test_four_rounds_are_not_five(tmp_path: Path) -> None:
    """Three FAILs and then a PASS: four rounds."""
    out = rounds(tmp_path, *[review(FAIL)] * 3, review(PASSED))
    assert out["values"]["Five or more rounds"] == 0


def test_rounds_after_the_first_pass_do_not_count(tmp_path: Path) -> None:
    """A PASS in round 2, then 3 more reviews after gate feedback, gives 0."""
    out = rounds(tmp_path, review(FAIL), review(PASSED), *[review(PASSED)] * 3)
    assert out["values"]["Five or more rounds"] == 0


def test_five_rounds_without_a_pass_count(tmp_path: Path) -> None:
    """A PR with no PASS counts all its verdict lines."""
    out = rounds(tmp_path, *[review(FAIL)] * 5)
    assert out["status"] == "no PASS"
    assert out["values"]["Five or more rounds"] == 1
