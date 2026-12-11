# Copyright (C) 2026 Theo van Oostrum
"""`scores.py` prints the audit-wide rows of the `## Scores` table.

The script runs as a command, as the audit runs it. Every fixture is synthetic:
the projects, tickets, and results are made up (`docs/adr/0009`).
"""

from pathlib import Path

from tests.audit_fixtures import (
    BLIND_SPOTS,
    BLOCKING,
    NO_RUBRIC,
    ROUNDS,
    audit_ticket,
    escapes_key,
    judged,
    per_version,
    review_checks,
    score_row,
    scores_output,
    searched,
    trace,
)
from tests.skill_text import table


def test_audit_wide_rows_follow_the_rows_per_craft_version(tmp_path: Path) -> None:
    """One `all` row per item, after every craft version, with no Process logic."""
    out = scores_output(
        tmp_path,
        [audit_ticket(1, judged("2.9.1")), audit_ticket(2, judged("2.9.2"))],
        per_version=[per_version("review", v, "fail") for v in ("2.9.1", "2.9.2")],
        escapes=escapes_key([searched(1, "2.9.1"), searched(2)], []),
    )
    review = [
        (r["Craft version"], r["Item"]) for r in table(out) if r["Rubric"] == "Review"
    ]
    assert review[-7:] == [
        ("all", "Phase score"),
        ("all", "Read in context"),
        ("all", "Criteria evidence"),
        ("all", "Design and maintainability"),
        ("all", ROUNDS),
        ("all", BLOCKING),
        ("all", BLIND_SPOTS),
    ]
    assert ("all", "Process logic") not in review
    assert {r["Craft version"] for r in table(out)[: len(review) - 7]} == {
        "2.9.1",
        "2.9.2",
    }


def test_an_audit_wide_check_counts_every_ticket(tmp_path: Path) -> None:
    """The share and the counts over all craft versions."""
    out = scores_output(
        tmp_path,
        [
            audit_ticket(1, judged("2.9.1", review_checks(design="pass"))),
            audit_ticket(2, judged("2.9.1", review_checks(design="partial"))),
            audit_ticket(3, judged("2.9.2", review_checks(design="fail"))),
            audit_ticket(4, judged("2.9.2", review_checks(design="no data"))),
        ],
    )
    design = score_row(out, "all", "Design and maintainability")
    assert (design["Judged"], design["Value"], design["Pass/partial/fail"]) == (
        "3",
        "0.33",
        "1/1/1",
    )
    phase = score_row(out, "all", "Phase score")
    assert (phase["Judged"], phase["Pass/partial/fail"]) == ("11", "9/1/1")


def test_an_audit_wide_median_is_over_the_tickets(tmp_path: Path) -> None:
    """Medians 1 (2.9.1) and 6 (2.9.2), but 5 over the five tickets."""
    out = scores_output(
        tmp_path,
        [
            audit_ticket(1, judged("2.9.1", blocking=1)),
            audit_ticket(2, judged("2.9.1", blocking=1)),
            audit_ticket(3, judged("2.9.1", rounds=None)),
            audit_ticket(4, judged("2.9.2", blocking=5)),
            audit_ticket(5, judged("2.9.2", blocking=10)),
            audit_ticket(6, judged("2.9.2", blocking=6)),
        ],
    )
    assert score_row(out, "2.9.1", BLOCKING)["Value"] == "1"
    assert score_row(out, "2.9.2", BLOCKING)["Value"] == "6"
    audit_wide = score_row(out, "all", BLOCKING)
    assert (audit_wide["Judged"], audit_wide["Value"]) == ("5", "5")


def test_an_audit_wide_mean_is_over_the_tickets(tmp_path: Path) -> None:
    """CRAFT-120 criterion 5: means 1 (2.9.1) and 3 (2.9.2), 7/3 over all."""
    out = scores_output(
        tmp_path,
        [
            audit_ticket(1, judged("2.9.1", rounds=1)),
            audit_ticket(2, judged("2.9.1", rounds=None)),
            audit_ticket(3, judged("2.9.2", rounds=2)),
            audit_ticket(4, judged("2.9.2", rounds=4)),
        ],
    )
    assert score_row(out, "2.9.1", ROUNDS)["Value"] == "1"
    assert score_row(out, "2.9.2", ROUNDS)["Value"] == "3"
    audit_wide = score_row(out, "all", ROUNDS)
    assert (audit_wide["Judged"], audit_wide["Value"]) == ("3", "2.33")


def test_an_audit_wide_escape_row_sums_its_rows(tmp_path: Path) -> None:
    """Judged is the sum of the Judged per craft version: spec tickets for review."""
    out = scores_output(
        tmp_path,
        [],
        escapes=escapes_key(
            [
                searched(1, "2.9.1"),
                searched(2, "2.9.1", spec=False),
                searched(3, "2.9.2"),
                searched(4, "2.9.2"),
            ],
            [trace(1), trace(2), trace(3, "build"), trace(4, "build")],
        ),
    )
    blind = score_row(out, "all", BLIND_SPOTS)
    assert (blind["Judged"], blind["Value"]) == ("3", "0.33")
    build = score_row(out, "all", "Escapes: build", NO_RUBRIC)
    assert (build["Judged"], build["Value"]) == ("4", "0.50")


def test_an_audit_wide_escape_row_with_no_judged_ticket_has_no_data(
    tmp_path: Path,
) -> None:
    """Summed Judged 0 is no data, as in its rows per craft version."""
    out = scores_output(
        tmp_path, [], escapes=escapes_key([searched(1, spec=False)], [])
    )
    blind = score_row(out, "all", BLIND_SPOTS)
    assert (blind["Judged"], blind["Value"]) == ("0", "no data")


def test_a_check_per_craft_version_has_no_audit_wide_row(tmp_path: Path) -> None:
    """Process logic is judged once per craft version, so it stays per version."""
    out = scores_output(
        tmp_path,
        [audit_ticket(1, judged("2.9.2"))],
        per_version=[per_version("review", "2.9.2", "fail")],
    )
    assert [r for r in table(out) if r["Item"] == "Process logic"] == [
        score_row(out, "2.9.2", "Process logic")
    ]


def test_an_audit_wide_row_has_its_trend(tmp_path: Path) -> None:
    """At last audit reads the previous report's row with `all`."""
    first = scores_output(tmp_path, [audit_ticket(1, judged("2.9.1", rounds=3))])
    second = scores_output(
        tmp_path,
        [audit_ticket(2, judged("2.9.2", rounds=4))],
        previous=first,
    )
    audit_wide = score_row(second, "all", ROUNDS)
    assert (audit_wide["Value"], audit_wide["At last audit"]) == ("4", "3")
    assert score_row(second, "2.9.2", ROUNDS)["At last audit"] == "—"
