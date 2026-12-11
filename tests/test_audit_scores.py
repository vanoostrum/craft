# Copyright (C) 2026 Theo van Oostrum
"""`scores.py` prints the rows per craft version of the `## Scores` table.

The script runs as a command, as the audit runs it. Every fixture is synthetic:
the projects, tickets, and results are made up (`docs/adr/0009`).
"""

from pathlib import Path

import pytest

from tests.audit_fixtures import (
    BLOCKING,
    ROUNDS,
    SCORES,
    Json,
    audit_ticket,
    judged,
    per_version,
    review_checks,
    run_scores,
    score_row,
    scores_output,
)
from tests.skill_text import load_script, table, write_file

HEADER = load_script(SCORES).HEADER

SPEED = """# Speed rubric

Rubric version: 3
Phase: custom

## Items

### Quick

Kind: Check
Reads: The digest.
Score: The share that passes.
Pass: Quick.
Partial: Slow.
Fail: Very slow.

### Hooks

Kind: Check
Per: craft version
Reads: The hooks.
Score: Once per craft version.
Pass: Right.
Partial: Partly right.
Fail: Wrong.
"""


# The rows per craft version.


def test_the_table_has_its_heading_and_columns(tmp_path: Path) -> None:
    """A `## Scores` section with the fixed columns."""
    out = scores_output(tmp_path, [audit_ticket(1, judged("2.9.0"))])
    assert out.startswith("## Scores\n\n")
    assert tuple(table(out)[0]) == HEADER


def test_one_row_per_rubric_version_craft_version_and_item(tmp_path: Path) -> None:
    """Phase score first, then the items in rubric order, per craft version."""
    out = scores_output(
        tmp_path,
        [audit_ticket(1, judged("2.10.0")), audit_ticket(2, judged("2.9.0"))],
        per_version=[per_version("review", v, "pass") for v in ("2.10.0", "2.9.0")],
    )
    keys = [(r["Craft version"], r["Item"]) for r in table(out)]
    items = [
        "Phase score",
        "Read in context",
        "Criteria evidence",
        "Design and maintainability",
        ROUNDS,
        BLOCKING,
    ]
    assert keys == [
        *(("2.9.0", item) for item in items),
        ("2.9.0", "Process logic"),
        *(("2.10.0", item) for item in items),
        ("2.10.0", "Process logic"),
        *(("all", item) for item in items),
    ]
    assert {r["Rubric version"] for r in table(out)} == {"5"}


def test_a_check_row_shows_its_share_and_counts(tmp_path: Path) -> None:
    """Pass counts 1; partial and fail count 0; no data is not in the share."""
    out = scores_output(
        tmp_path,
        [
            audit_ticket(1, judged("2.9.0", review_checks(read="pass"))),
            audit_ticket(2, judged("2.9.0", review_checks(read="partial"))),
            audit_ticket(3, judged("2.9.0", review_checks(read="fail"))),
            audit_ticket(4, judged("2.9.0", review_checks(read="no data"))),
        ],
    )
    read = score_row(out, "2.9.0", "Read in context")
    assert (read["Judged"], read["Value"], read["Pass/partial/fail"]) == (
        "3",
        "0.33",
        "1/1/1",
    )


def test_the_phase_score_counts_only_per_ticket_checks(tmp_path: Path) -> None:
    """Process logic is shown next to it, not in it."""
    out = scores_output(
        tmp_path,
        [audit_ticket(1, judged("2.9.0", review_checks("pass", "pass", "fail")))],
        per_version=[per_version("review", "2.9.0", "fail")],
    )
    phase = score_row(out, "2.9.0", "Phase score")
    assert (phase["Judged"], phase["Value"], phase["Pass/partial/fail"]) == (
        "3",
        "0.67",
        "2/0/1",
    )
    logic = score_row(out, "2.9.0", "Process logic")
    assert (logic["Value"], logic["Judged"], logic["Pass/partial/fail"]) == (
        "fail",
        "—",
        "—",
    )


def test_measures_are_medians_or_means_per_craft_version(tmp_path: Path) -> None:
    """One row per value; no data is left out of the median and the mean.

    CRAFT-120 criterion 5: the Review rubric's `Aggregate:` line names Rounds
    until PASS as a mean; Blocking per round stays a median.
    """
    out = scores_output(
        tmp_path,
        [
            audit_ticket(1, judged("2.9.0", rounds=1, blocking=0)),
            audit_ticket(2, judged("2.9.0", rounds=2, blocking=1)),
            audit_ticket(3, judged("2.9.0", rounds=5, blocking=0.5)),
            audit_ticket(4, judged("2.9.0", rounds=None)),
        ],
    )
    assert score_row(out, "2.9.0", ROUNDS)["Value"] == "2.67"
    assert score_row(out, "2.9.0", ROUNDS)["Judged"] == "3"
    assert score_row(out, "2.9.0", BLOCKING)["Value"] == "0.50"


def test_a_version_with_no_data_says_so(tmp_path: Path) -> None:
    """Review focus 1: no transcripts gives no data, not a zero."""
    no_data = review_checks("no data", "pass", "no data")
    out = scores_output(
        tmp_path, [audit_ticket(1, judged("2.9.0", no_data, rounds=None))]
    )
    assert score_row(out, "2.9.0", "Read in context")["Value"] == "no data"
    assert score_row(out, "2.9.0", "Criteria evidence")["Value"] == "1.00"
    assert score_row(out, "2.9.0", ROUNDS)["Value"] == "no data"
    assert score_row(out, "2.9.0", ROUNDS)["Judged"] == "0"


def test_a_ticket_not_in_this_phase_counts_nowhere(tmp_path: Path) -> None:
    """Review focus 5: a plan PR is listed, but gets no row."""
    out = scores_output(tmp_path, [audit_ticket(1, "not in this phase")])
    assert table(out) == []
    assert "No tickets judged." in out


def test_a_custom_rubric_gets_its_rows(tmp_path: Path) -> None:
    """A custom rubric's checks, per ticket and per craft version."""
    write_file(tmp_path, "rubrics/custom/speed.md", SPEED)
    speed = {"craft_version": "2.9.0", "checks": {"Quick": "pass"}, "measures": {}}
    out = scores_output(
        tmp_path,
        [
            {
                "project": "Demo",
                "ticket": "CRAFT-1",
                "pr": 1,
                "rubrics": {"speed": speed},
            }
        ],
        per_version=[
            {"rubric": "speed", "craft_version": "2.9.0", "item": "Hooks"}
            | {"result": "partial"}
        ],
        rubrics=["speed"],
        rubrics_dir=tmp_path / "rubrics",
    )
    items = [
        (r["Rubric"], r["Rubric version"], r["Craft version"], r["Item"])
        for r in table(out)
    ]
    assert items == [
        ("Speed", "3", "2.9.0", "Phase score"),
        ("Speed", "3", "2.9.0", "Quick"),
        ("Speed", "3", "2.9.0", "Hooks"),
        ("Speed", "3", "all", "Phase score"),
        ("Speed", "3", "all", "Quick"),
    ]


# The value at the last audit.


def test_the_last_audit_value_comes_from_the_same_row(tmp_path: Path) -> None:
    """Same rubric, rubric version, craft version, and item; Linear escapes too."""
    first = scores_output(
        tmp_path, [audit_ticket(1, judged("2.9.0", review_checks("pass")))]
    )
    linear = first.replace("1.00", "1\\.00")
    second = scores_output(
        tmp_path,
        [audit_ticket(2, judged("2.9.0", review_checks("fail")))],
        previous=f"# Audit\n\n## Summary\n\nText.\n\n{linear}\n## Review\n",
    )
    assert score_row(second, "2.9.0", "Read in context")["At last audit"] == "1.00"
    assert score_row(second, "2.9.0", "Read in context")["Value"] == "0.00"
    assert score_row(second, "2.9.0", ROUNDS)["At last audit"] == "1"


def test_another_rubric_version_gives_dashes(tmp_path: Path) -> None:
    """Scores are compared only within one rubric version."""
    first = scores_output(tmp_path, [audit_ticket(1, judged("2.9.0"))])
    older = first.replace("| Review | 5 |", "| Review | 1 |")
    second = scores_output(tmp_path, [audit_ticket(2, judged("2.9.0"))], previous=older)
    assert {r["At last audit"] for r in table(second)} == {"—"}


def test_a_new_craft_version_gives_dashes(tmp_path: Path) -> None:
    """No row for 2.9.1 in the previous report."""
    first = scores_output(tmp_path, [audit_ticket(1, judged("2.9.0"))])
    second = scores_output(tmp_path, [audit_ticket(2, judged("2.9.1"))], previous=first)
    rows = [r for r in table(second) if r["Craft version"] != "all"]
    assert {r["At last audit"] for r in rows} == {"—"}


CRAFT_85 = """# Audit: 2026-11-23

## Summary

Rubric version 1.

## Scores

| Group | Project | Craft version | Rubric version | PRs | Major per PR | Design |
| --- | --- | --- | --- | --- | --- | --- |
| Craft | Craft | 2.9.0 | 1 | 2 | 0.50 | 1/0 |

## PRs

Window: 2026-11-16T10:00:00Z to 2026-11-23T10:00:00Z
"""


def test_a_craft_85_report_gives_dashes(tmp_path: Path) -> None:
    """Review focus 2: the old table has no Rubric or Item column."""
    out = scores_output(tmp_path, [audit_ticket(1, judged("2.9.0"))], previous=CRAFT_85)
    assert {r["At last audit"] for r in table(out)} == {"—"}


# Errors in the audit file.


@pytest.mark.parametrize(
    ("tickets", "per_version", "error"),
    [
        ([audit_ticket(1, judged("2.9.0", {"Speed": "pass"}))], [], "not a per-ticket"),
        ([audit_ticket(1, judged("2.9.0", review_checks(read="maybe")))], [], "result"),
        (
            [audit_ticket(1, judged("2.9.0") | {"measures": {"X": {}}})],
            [],
            "not a Measure",
        ),
        (
            [audit_ticket(1, judged("2.9.0"))],
            [{"rubric": "review", "craft_version": "2.9.0", "item": "Read in context"}],
            "not a check per craft version",
        ),
        (
            [{"project": "D", "ticket": "CRAFT-1", "pr": 1, "rubrics": {"x": "y"}}],
            [],
            "not a rubric of this run",
        ),
    ],
)
def test_a_wrong_audit_file_fails(
    tmp_path: Path, tickets: list[Json], per_version: list[Json], error: str
) -> None:
    """The script names the problem and prints no table."""
    for entry in per_version:
        entry.setdefault("result", "pass")
    result = run_scores(tmp_path, tickets, per_version=per_version)
    assert result.returncode == 2  # noqa: PLR2004 - the error code.
    assert error in result.stderr
    assert result.stdout == ""


# The Review and the Build rubric in one audit file.


def build_results(  # noqa: PLR0913 - one argument per result in the fixture.
    version: str,
    *,
    first: str = "pass",
    behavior: str = "pass",
    bent: str = "pass",
    evidence: str = "fail",
    environment: str = "partial",
    work: float | None = 30,
) -> Json:
    """Return one ticket's results for the Build rubric."""
    return {
        "craft_version": version,
        "checks": {
            "Tests first": first,
            "Tests check behavior": behavior,
            "Tests not bent": bent,
            "App evidence": evidence,
            "Environment failures": environment,
        },
        "measures": {
            "Attempts": {"Failed attempts": 1, "CI reds": 2, "Work minutes": work},
            "Feedback speed": {"Verify minutes": 3, "CI minutes": None},
        },
    }


def test_both_rubrics_print_their_rows_from_one_audit_file(tmp_path: Path) -> None:
    """A Build Phase score from its per-ticket checks only, and its Process logic."""
    both: Json = {
        "project": "Demo",
        "ticket": "CRAFT-1",
        "pr": 1,
        "rubrics": {"review": judged("2.9.2"), "build": build_results("2.9.2")},
    }
    no_build: Json = {
        "project": "Other",
        "ticket": "CRAFT-2",
        "pr": 2,
        "rubrics": {
            "review": judged("2.9.2"),
            "build": build_results(
                "2.9.2",
                first="no data",
                behavior="fail",
                bent="no data",
                evidence="no data",
                environment="no data",
                work=None,
            ),
        },
    }
    out = scores_output(
        tmp_path,
        [both, no_build],
        rubrics=["review", "build"],
        per_version=[
            per_version(rubric, "2.9.2", result)
            for rubric, result in (("review", "pass"), ("build", "fail"))
        ],
    )
    assert {r["Rubric"] for r in table(out)} == {"Review", "Build"}
    phase = score_row(out, "2.9.2", "Phase score", "Build")
    assert (phase["Judged"], phase["Value"], phase["Pass/partial/fail"]) == (
        "6",
        "0.50",
        "3/1/2",
    )
    assert score_row(out, "2.9.2", "Process logic", "Build")["Value"] == "fail"
    assert score_row(out, "2.9.2", "Process logic", "Review")["Value"] == "pass"
    work = score_row(out, "2.9.2", "Attempts: Work minutes", "Build")
    assert (work["Judged"], work["Value"]) == ("1", "30")
    assert score_row(out, "2.9.2", "Attempts: CI reds", "Build")["Judged"] == "2"
    assert score_row(out, "2.9.2", "Feedback speed: CI minutes", "Build")["Value"] == (
        "no data"
    )
