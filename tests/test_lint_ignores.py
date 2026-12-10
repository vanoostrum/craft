# Copyright (C) 2026 Theo van Oostrum
"""Each `# noqa` in the release and CI scripts and in the plugin gives its reason.

`docs/engineering.md` **Fix the lint, do not ignore it.** says that a needed
ignore covers one line and gives its reason, as `# noqa: <codes> - <reason>`.
"""

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

from tests.skill_text import PYPROJECT, ROOT, git

SCRIPTS = [
    ".claude/skills/project-verify/scripts/metric_report.py",
    ".claude/skills/release/scripts/release_prep.py",
    ".claude/skills/release/scripts/release_metrics.py",
    ".github/scripts/ci_helpers.py",
    ".github/scripts/eval_scores.py",
    ".github/scripts/evals_gate.py",
    ".github/scripts/release_tag.py",
    ".github/scripts/reviewer_cases.py",
    ".github/scripts/reviewer_section.py",
]


def tracked(*patterns: str) -> list[str]:
    """Return the tracked files that match the git pathspecs."""
    return git(ROOT, "ls-files", "--", *patterns).splitlines()


# CRAFT-308: the plugin's Python files follow the same rule.
CHECKED = [*SCRIPTS, *tracked("plugins/**/*.py")]
NOQA = re.compile(r"# noqa\b(?P<rest>.*)$")
WITH_REASON = re.compile(r": [A-Z]+\d+(?:, ?[A-Z]+\d+)* - \S")


@pytest.mark.parametrize("script", CHECKED)
def test_each_noqa_gives_its_reason(script: str) -> None:
    """A `# noqa` without ` - <reason>` after its codes fails, with its line."""
    lines = (ROOT / script).read_text(encoding="utf-8").splitlines()
    bare = [
        f"{script}:{number}"
        for number, line in enumerate(lines, start=1)
        if (match := NOQA.search(line)) and not WITH_REASON.match(match["rest"])
    ]
    assert bare == []


# CRAFT-306: only `pyproject.toml` turns a rule off for more than one line.

# The rules that conflict with the Ruff formatter or with another selected rule.
CONFLICTS = {"COM812", "D203", "D213"}
# pytest checks with `assert`, so `S101` is off in the tests only.
FOLDER_IGNORES = {"tests/**/*.py": ["S101"]}
# Keys that turn rules off or drop files beyond `ignore` and `per-file-ignores`.
WIDER_KEYS = {"extend", "extend-ignore", "extend-per-file-ignores"}
EXCLUDE_KEYS = {"exclude", "extend-exclude"}
# A file-level suppression comment, also indented and in any case, as Ruff reads
# it. Built in parts, so this file does not match.
FILE_NOQA = re.compile(
    r"^[ \t]*#[ \t]*(?:ruff|flake8)" + r"[ \t]*:[ \t]*noqa\b",
    re.MULTILINE | re.IGNORECASE,
)


def ruff_config() -> dict[str, Any]:
    """Return the `[tool.ruff]` table of `pyproject.toml`."""
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["ruff"]


def test_ruff_ignores_only_formatter_and_rule_conflicts() -> None:
    """The repo-wide `ignore` holds only the three conflicting rules."""
    assert set(ruff_config()["lint"]["ignore"]) == CONFLICTS


def test_only_tests_turn_off_a_rule_by_folder() -> None:
    """`per-file-ignores` turns off only `S101`, and only in `tests/`."""
    assert ruff_config()["lint"]["per-file-ignores"] == FOLDER_IGNORES


def test_each_broad_ignore_gives_its_reason() -> None:
    """Each kept ignore has a reason comment: on its line, or on the line above."""
    lines = PYPROJECT.read_text(encoding="utf-8").splitlines()
    for code in CONFLICTS:
        line = next(line for line in lines if line.strip().startswith(f'"{code}"'))
        assert re.search(r"# \S", line), code
    for pattern in FOLDER_IGNORES:
        number = next(
            n for n, line in enumerate(lines) if line.startswith(f'"{pattern}"')
        )
        assert lines[number - 1].startswith("# "), pattern


@pytest.mark.parametrize("table", ["ruff", "lint"])
def test_no_wider_ignore_or_exclude(table: str) -> None:
    """Neither table extends a config, adds ignores, or drops files from the lint."""
    config = ruff_config()
    keys = set(config if table == "ruff" else config["lint"])
    assert keys & (WIDER_KEYS | EXCLUDE_KEYS) == set()


def test_no_top_level_ignore() -> None:
    """`ignore` and `per-file-ignores` sit only under `[tool.ruff.lint]`.

    Ruff still applies them directly under `[tool.ruff]`, with only a warning.
    """
    assert set(ruff_config()) & {"ignore", "per-file-ignores"} == set()


def test_no_other_ruff_config_file() -> None:
    """The repo tracks no `ruff.toml` and no `pyproject.toml` but the root one."""
    names = {"ruff.toml", ".ruff.toml", "pyproject.toml"}
    configs = [path for path in tracked() if Path(path).name in names]
    assert configs == ["pyproject.toml"]


def test_no_file_turns_off_ruff() -> None:
    """No tracked Python file has a file-level `noqa` comment."""
    files = [
        path
        for path in tracked("*.py")
        if FILE_NOQA.search((ROOT / path).read_text(encoding="utf-8"))
    ]
    assert files == []


@pytest.mark.parametrize(
    "comment",
    ["# ruff: noqa", "# flake8: noqa", "    # ruff: noqa", "# flake8: NOQA"],
)
def test_file_noqa_pattern_finds_each_form(comment: str) -> None:
    """The pattern finds each form that Ruff reads as a file-level `noqa`.

    Ruff reads it also indented inside a function, and the flake8 form in any case.
    """
    assert FILE_NOQA.search(f"import os\n\n\ndef f() -> None:\n{comment}\n")
