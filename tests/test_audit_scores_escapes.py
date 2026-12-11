# Copyright (C) 2026 Theo van Oostrum
"""`scores.py` prints the escape rows of the `## Scores` table.

The script runs as a command, as the audit runs it. Every fixture is synthetic:
the projects, tickets, and results are made up (`docs/adr/0009`).
"""

from pathlib import Path

import pytest

from tests.audit_fixtures import (
    BLIND_SPOTS,
    NO_RUBRIC,
    Json,
    audit_ticket,
    escapes_key,
    judged,
    per_version,
    review_checks,
    run_scores,
    score_row,
    scores_output,
    searched,
    trace,
)
from tests.skill_text import table


def escape_rows(out: str) -> list[tuple[str, str, str, str, str, str, str]]:
    """Return the escape rows: rubric, rubric version, craft version, item, cells."""
    return [
        (
            r["Rubric"],
            r["Rubric version"],
            r["Craft version"],
            r["Item"],
            r["Judged"],
            r["Value"],
            r["Pass/partial/fail"],
        )
        for r in table(out)
        if r["Item"] == BLIND_SPOTS or r["Rubric"] == NO_RUBRIC
    ]


def test_an_escape_row_is_a_rate_per_searched_ticket(tmp_path: Path) -> None:
    """One escape in 4 searched tickets is 0.25, with no pass/partial/fail."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key([searched(n) for n in (1, 2, 3, 4)], [trace(2)]),
    )
    blind = score_row(out, "2.9.2", BLIND_SPOTS)
    assert (blind["Rubric version"], blind["Judged"], blind["Value"]) == (
        "5",
        "4",
        "0.25",
    )
    assert blind["Pass/partial/fail"] == "—"


def test_each_phase_with_no_escape_item_gets_a_no_rubric_row(
    tmp_path: Path,
) -> None:
    """Q3: plan, spec, and build; the review phase has Blind spots."""
    out = scores_output(
        tmp_path, [], escapes=escapes_key([searched(1), searched(2)], [])
    )
    assert escape_rows(out) == [
        ("Review", "5", "2.9.2", BLIND_SPOTS, "2", "0.00", "—"),
        ("Review", "5", "all", BLIND_SPOTS, "2", "0.00", "—"),
        (NO_RUBRIC, "—", "2.9.2", "Escapes: plan", "2", "0.00", "—"),
        (NO_RUBRIC, "—", "all", "Escapes: plan", "2", "0.00", "—"),
        (NO_RUBRIC, "—", "2.9.2", "Escapes: spec", "2", "0.00", "—"),
        (NO_RUBRIC, "—", "all", "Escapes: spec", "2", "0.00", "—"),
        (NO_RUBRIC, "—", "2.9.2", "Escapes: build", "2", "0.00", "—"),
        (NO_RUBRIC, "—", "all", "Escapes: build", "2", "0.00", "—"),
    ]


def test_a_plan_escape_counts_in_the_plan_row(tmp_path: Path) -> None:
    """Review focus 5: a plan ticket's gate feedback, not in Blind spots."""
    plan = searched(1, spec=False)
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key(
            [plan, searched(2)],
            [
                {
                    "ticket": "CRAFT-1",
                    "source": "plan gate: split it",
                    "answer": "escape",
                }
                | {"phase": "plan"}
            ],
        ),
    )
    plan_row = score_row(out, "2.9.2", "Escapes: plan", NO_RUBRIC)
    assert (plan_row["Judged"], plan_row["Value"]) == ("2", "0.50")
    blind = score_row(out, "2.9.2", BLIND_SPOTS)
    assert (blind["Judged"], blind["Value"]) == ("1", "0.00")


@pytest.mark.parametrize("answer", ["not an escape", "not judged"])
def test_only_escape_answers_count(tmp_path: Path, answer: str) -> None:
    """Review focus 1: planned change, owner choice, and not judged add nothing."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key([searched(1)], [trace(1, answer=answer)]),
    )
    assert {r[5] for r in escape_rows(out)} == {"0.00"}


def test_a_ticket_with_no_source_lowers_the_rate(tmp_path: Path) -> None:
    """Review focus 4: no judge, 0 escapes, and still in Judged."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key([searched(1), searched(2)], [trace(1, "build")]),
    )
    build = score_row(out, "2.9.2", "Escapes: build", NO_RUBRIC)
    assert (build["Judged"], build["Value"]) == ("2", "0.50")


def test_a_review_escape_of_a_ticket_with_no_spec_is_in_no_rate(
    tmp_path: Path,
) -> None:
    """Blind spots judges only tickets with a `## Spec`, as its rubric applies."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key(
            [searched(1, spec=False), searched(2), searched(3)], [trace(1)]
        ),
    )
    blind = score_row(out, "2.9.2", BLIND_SPOTS)
    assert (blind["Judged"], blind["Value"]) == ("2", "0.00")


def test_a_review_row_with_no_ticket_with_a_spec_has_no_data(
    tmp_path: Path,
) -> None:
    """Judged 0 is no data, as for a check."""
    out = scores_output(
        tmp_path, [], escapes=escapes_key([searched(1, spec=False)], [trace(1)])
    )
    blind = score_row(out, "2.9.2", BLIND_SPOTS)
    assert (blind["Judged"], blind["Value"]) == ("0", "no data")


def test_an_escape_counts_at_the_version_of_its_phase(tmp_path: Path) -> None:
    """Criterion 6: one row per phase and craft version."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key(
            [searched(1, "2.9.1", review="2.9.2"), searched(2, "2.9.2")],
            [trace(1, "review"), trace(2, "build")],
        ),
    )
    assert score_row(out, "2.9.2", BLIND_SPOTS)["Value"] == "0.50"
    assert score_row(out, "2.9.1", "Escapes: build", NO_RUBRIC)["Value"] == "0.00"
    assert score_row(out, "2.9.2", "Escapes: build", NO_RUBRIC)["Value"] == "1.00"
    assert [
        r for r in escape_rows(out) if r[3] == BLIND_SPOTS and r[2] == "2.9.1"
    ] == []


def test_blind_spots_follows_the_review_rows_of_its_version(tmp_path: Path) -> None:
    """In rubric order, after Process logic; not in the Phase score."""
    out = scores_output(
        tmp_path,
        [audit_ticket(1, judged("2.9.2", review_checks("pass", "pass", "pass")))],
        per_version=[per_version("review", "2.9.2", "pass")],
        escapes=escapes_key([searched(1)], [trace(1)]),
    )
    items = [
        r["Item"]
        for r in table(out)
        if (r["Rubric"], r["Craft version"]) == ("Review", "2.9.2")
    ]
    assert items[-2:] == ["Process logic", BLIND_SPOTS]
    assert score_row(out, "2.9.2", "Phase score")["Value"] == "1.00"


def test_a_rubric_argument_prints_only_its_escape_row(tmp_path: Path) -> None:
    """Criterion 8: with rubric=build, no Blind spots row; No rubric rows stay."""
    out = scores_output(
        tmp_path,
        [],
        rubrics=["build"],
        escapes=escapes_key([searched(1)], [trace(1)]),
    )
    assert [r[3] for r in escape_rows(out) if r[2] != "all"] == [
        "Escapes: plan",
        "Escapes: spec",
        "Escapes: build",
    ]


def test_an_escape_row_has_its_trend(tmp_path: Path) -> None:
    """At last audit from the previous report's same row."""
    audit = escapes_key([searched(1), searched(2)], [trace(1, "spec")])
    first = scores_output(tmp_path, [], escapes=audit)
    second = scores_output(
        tmp_path,
        [],
        escapes=escapes_key([searched(3)], []),
        previous=first.replace("0.50", "0\\.50"),
    )
    spec = score_row(second, "2.9.2", "Escapes: spec", NO_RUBRIC)
    assert (spec["Value"], spec["At last audit"]) == ("0.00", "0.50")
    assert score_row(second, "2.9.2", BLIND_SPOTS)["At last audit"] == "0.00"


@pytest.mark.parametrize(
    ("bad", "error"),
    [
        (escapes_key([searched(1)], [trace(1, "deploy")]), "phase"),
        (escapes_key([searched(1)], [trace(2)]), "not a searched ticket"),
        (escapes_key([searched(1)], [trace(1, answer="maybe")]), "answer"),
        (
            escapes_key(
                [{"ticket": "CRAFT-1", "pr": 1, "spec": True, "versions": {}}], []
            ),
            "versions",
        ),
        (escapes_key([searched(1), searched(1)], []), "searched twice"),
    ],
)
def test_a_wrong_escapes_key_fails(tmp_path: Path, bad: Json, error: str) -> None:
    """The script names the problem and prints no table."""
    result = run_scores(tmp_path, [], escapes=bad)
    assert result.returncode == 2  # noqa: PLR2004 - the error code.
    assert error in result.stderr
    assert result.stdout == ""
