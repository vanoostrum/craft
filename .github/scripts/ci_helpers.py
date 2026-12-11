# Copyright (C) 2026 Theo van Oostrum
"""Shared helpers of the CI scripts in `.github/scripts/`.

Helpers that the CI scripts share: `evals_gate.py` and `eval_scores.py` of the
`evals` job, and `reviewer_cases.py` of the `reviewer-cases` job. A change here
reaches both jobs.
"""

import os
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

# The metric report owns the git runner.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / ".claude/skills/project-verify/scripts"),
)
from metric_report import git

KEY = "ANTHROPIC_API_KEY"


def changed_files(base: str) -> list[str]:
    """Return the files that the head commit changes since `base`."""
    diff = git("diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD")
    return [path for path in diff.split("\0") if path]


def key_missing() -> bool:
    """Return whether the secret is empty, and say how to add it when it is."""
    if os.environ.get(KEY, "").strip():
        return False
    print(  # noqa: T201 - the reason is the job log.
        f"The secret {KEY} is empty. Add it on the repository in Settings, "
        "Secrets and variables, Actions."
    )
    return True


def case_runs(result: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield each case's name and each of its runs, from an eval result."""
    for case in result["cases"]:
        for run in case["arms"]["with"]:
            yield case["name"], run


def write_lines(variable: str, lines: Iterable[str]) -> None:
    """Append `lines` to the file that the environment variable names, if any."""
    path = os.environ.get(variable, "")
    if path != "":
        with Path(path).open("a", encoding="utf-8") as file:
            file.writelines(f"{line}\n" for line in lines)
