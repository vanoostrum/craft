# Copyright (C) 2026 Theo van Oostrum
"""The fixtures of the audit script tests: `scores.py`, `labels.py`, and `rounds.py`.

Every fixture is synthetic: the projects, tickets, and results are made up
(`docs/adr/0009`).
"""

import json
import subprocess
from pathlib import Path
from typing import Any

from tests.helpers import AUDIT_SCRIPTS, run_python, table

# The fixtures of the `scores.py` tests.

type Json = dict[str, object]

SCORES = AUDIT_SCRIPTS / "scores.py"
ROUNDS = "Findings rounds: Rounds until PASS"
BLOCKING = "Findings rounds: Blocking per round"
BLIND_SPOTS = "Blind spots"
NO_RUBRIC = "No rubric"
ESCAPE_PHASES = ("plan", "build", "review")


def review_checks(
    read: str = "pass", criteria: str = "pass", design: str = "fail"
) -> dict[str, str]:
    """Return the per-ticket check results of the Review rubric."""
    return {
        "Read in context": read,
        "Criteria evidence": criteria,
        "Design and maintainability": design,
    }


def judged(
    version: str,
    results: dict[str, str] | None = None,
    rounds: float | None = 1,
    blocking: float = 0,
) -> Json:
    """Return one ticket's results for the Review rubric."""
    values = {
        "Rounds until PASS": rounds,
        "Blocking per round": None if rounds is None else blocking,
    }
    return {
        "craft_version": version,
        "checks": review_checks() if results is None else results,
        "measures": {"Findings rounds": values},
    }


def audit_ticket(number: int, review: Json | str, project: str = "Demo") -> Json:
    """Return one audited ticket."""
    return {
        "project": project,
        "ticket": f"CRAFT-{number}",
        "pr": number,
        "rubrics": {"review": review},
    }


def per_version(rubric: str, version: str, result: str) -> Json:
    """Return the Process logic result of one rubric at one craft version."""
    return {
        "rubric": rubric,
        "craft_version": version,
        "item": "Process logic",
        "result": result,
    }


def searched(
    number: int,
    version: str = "2.9.2",
    *,
    spec: bool = True,
    **versions: str,
) -> Json:
    """Return one searched ticket, at one craft version in every phase."""
    return {
        "ticket": f"CRAFT-{number}",
        "pr": number,
        "spec": spec,
        "versions": {phase: versions.get(phase, version) for phase in ESCAPE_PHASES},
    }


def trace(number: int, phase: str = "review", answer: str = "escape") -> Json:
    """Return one trace of a fix PR candidate."""
    found: Json = {
        "ticket": f"CRAFT-{number}",
        "source": f"vanoostrum/demo#{number + 100}",
        "answer": answer,
    }
    if answer == "escape":
        found["phase"] = phase
    else:
        found["reason"] = "planned change"
    return found


def escapes_key(tickets: list[Json], traces: list[Json]) -> Json:
    """Return the `escapes` key of `audit.json`."""
    return {"searched": tickets, "traces": traces}


def run_scores(  # noqa: PLR0913 - each argument is one part of the fixture.
    tmp_path: Path,
    tickets: list[Json],
    *,
    per_version: list[Json] | None = None,
    previous: str | None = None,
    rubrics: list[str] | None = None,
    rubrics_dir: Path | None = None,
    escapes: Json | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `scores.py` on an audit file and an optional previous report."""
    audit = tmp_path / "audit.json"
    content: Json = {
        "rubrics": rubrics or ["review"],
        "tickets": tickets,
        "per_version": per_version or [],
    }
    if escapes is not None:
        content["escapes"] = escapes
    audit.write_text(json.dumps(content), encoding="utf-8")
    args = [] if rubrics_dir is None else ["--rubrics", str(rubrics_dir)]
    args.append(str(audit))
    if previous is not None:
        old = tmp_path / "previous.md"
        old.write_text(previous, encoding="utf-8")
        args.append(str(old))
    return run_python(SCORES, *args)


def scores_output(tmp_path: Path, tickets: list[Json], **kwargs: Any) -> str:  # noqa: ANN401 - passed on to `run_scores`.
    """Run `scores.py`, check that it passed, and return its output."""
    result = run_scores(tmp_path, tickets, **kwargs)
    assert result.returncode == 0, result.stderr
    return result.stdout


def score_row(
    output: str, version: str, item: str, rubric: str = "Review"
) -> dict[str, str]:
    """Return the `## Scores` row of one rubric, craft version, and item."""
    rows = [
        r
        for r in table(output)
        if (r["Rubric"], r["Craft version"], r["Item"]) == (rubric, version, item)
    ]
    assert len(rows) == 1, (version, item, output)
    return rows[0]


# The fixtures of the `labels.py` and `rounds.py` tests.


def comments_file(tmp_path: Path, *bodies: str) -> Path:
    """Write `comments.json` with one `created_at` per body, in order; return it."""
    path = tmp_path / "comments.json"
    comments = [
        {"body": body, "created_at": f"2026-11-20T10:{i:02d}:00Z"}
        for i, body in enumerate(bodies)
    ]
    path.write_text(json.dumps(comments), encoding="utf-8")
    return path


def findings_log_file(tmp_path: Path, *lines: str) -> Path:
    """Write a Findings log document with these lines; return it."""
    path = tmp_path / "findings.md"
    path.write_text("\n".join(["# Findings log", "", *lines]) + "\n", encoding="utf-8")
    return path
