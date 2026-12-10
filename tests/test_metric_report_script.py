# Copyright (C) 2026 Theo van Oostrum
"""`metric_report.py` prints the metric report, as the verify skill runs it.

Each test runs the script as a subprocess in a small git repo in `tmp_path`,
with the real radon, coverage, and jscpd. The repo has a `dev` branch and a
`feature` branch, as a craft PR has.
"""

import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.skill_text import ROOT, commit_files, git, write_files

SCRIPT = ROOT / ".claude" / "skills" / "project-verify" / "scripts" / "metric_report.py"
PYTEST_SETTINGS = """\
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
"""
COVERAGE_SETTINGS = """
[tool.coverage.run]
patch = ["subprocess"]
"""
APP = '''\
"""A small app."""


def grow(n: int) -> int:
    """Grow."""
    return n + 1


def keep(n: int) -> int:
    """Keep."""
    return n


def drop(n: int) -> int:
    """Drop."""
    return n
'''
APP_CHANGED = '''\
"""A small app."""


def grow(n: int) -> int:
    """Grow, but never below zero."""
    if n < 0:
        return 0
    return n + 1


def keep(n: int) -> int:
    """Keep."""
    return n


def shrink(n: int) -> int:
    """Shrink."""
    return n - 1
'''
# Only a subprocess runs `main`, as the tests run craft's hooks.
HOOK = '''\
"""A hook that a test runs as a subprocess."""

import sys


def main(args: list[str]) -> None:
    """Print the arguments."""
    print(" ".join(args))


main(sys.argv[1:])
'''
HOOK_CHANGED = HOOK.replace('" ".join(args)', '"+".join(args)')
TESTS = '''\
"""Tests of the small app."""

import subprocess
import sys
from pathlib import Path

import app


def test_grow() -> None:
    assert app.grow(1) == 2


def test_keep() -> None:
    assert app.keep(1) == 1


def test_hook() -> None:
    hook = Path(__file__).parents[1] / "hook.py"
    out = subprocess.run(
        [sys.executable, str(hook), "a", "b"], capture_output=True, text=True
    )
    assert out.stdout.strip() in ("a b", "a+b")
'''
TESTS_CHANGED = TESTS.replace(
    "def test_keep() -> None:", "def test_keep_keeps() -> None:"
)
# Two copies of one block of more than 50 tokens.
BLOCK = """\
    total = 0
    for item in items:
        if item.get("kind") == "a":
            total += item.get("size", 0) * 2
        elif item.get("kind") == "b":
            total += item.get("size", 0) * 3
        else:
            total += item.get("size", 0)
    return total
"""
DUPLICATE = (
    f'"""Copies."""\n\n\ndef first(items: list) -> int:\n    """One."""\n{BLOCK}'
    f'\n\ndef second(items: list) -> int:\n    """Two."""\n{BLOCK}'
)
NESTED = '''\
"""A class in a class, and a function in a function."""


class Outer:
    """The outer class."""

    class Inner:
        """The inner class."""

        def method(self) -> int:
            """Return one."""
            return 1


def outer() -> int:
    """Return one, from a closure."""

    def inner() -> int:
        return 1

    return inner()
'''
UNTESTED = '''\
"""No test imports this file."""


def pick(n: int) -> int:
    """Return the sign of `n`."""
    if n > 0:
        return 1
    return 0
'''
# A test that needs the checkout's `node_modules`, as the script's own tests do.
NODE_TEST = '''\
"""A test that needs `node_modules` next to the repo root."""

from pathlib import Path


def test_node_modules() -> None:
    assert (Path(__file__).parents[1] / "node_modules").is_dir()
'''
MOVED = "\n".join(f"VALUE_{n} = {n}" for n in range(7)) + "\n"
OTHER = '"""Another file."""\n\nNAME = "other"\n'
NO_ROWS = "| Metric | Where | Base | Head |\n|---|---|---|---|\n"


def lines(text: str) -> int:
    """Return the line count of `text`, as `file length` counts it."""
    return len(text.splitlines())


def base_repo(repo: Path, files: dict[str, str]) -> Path:
    """Return a repo with `files` committed on `dev`, checked out on `feature`."""
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "dev")
    commit_files(repo, files, "Base")
    git(repo, "checkout", "-q", "-b", "feature")
    return repo


def small_repo(repo: Path) -> Path:
    """Return a repo with the app, its tests, and coverage settings, on `feature`."""
    return base_repo(
        repo,
        {
            "pyproject.toml": PYTEST_SETTINGS + COVERAGE_SETTINGS,
            "app.py": APP,
            "hook.py": HOOK,
            "tests/test_app.py": TESTS,
        },
    )


def run(
    repo: Path, *args: str, script: Path = SCRIPT, env: dict[str, str] | None = None
) -> str:
    """Run the script in `repo`, with `env` added, and return its output.

    It checks that the script exits 0.
    """
    result = subprocess.run(  # noqa: S603 - runs the script under test.
        [sys.executable, str(script), *args],
        cwd=repo,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def row(*cells: object) -> str:
    """Return a report table row of `cells`."""
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def jscpd_version() -> str:
    """Return the jscpd version that `package.json` locks."""
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    return str(package["devDependencies"]["jscpd"])


@pytest.fixture(scope="module")
def pr_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a repo whose `feature` branch changes, adds, moves, and deletes code.

    The base has no coverage settings, as `dev` had before CRAFT-108.
    """
    repo = base_repo(
        tmp_path_factory.mktemp("pr") / "repo",
        {
            "pyproject.toml": PYTEST_SETTINGS,
            "app.py": APP,
            "hook.py": HOOK,
            "big.py": MOVED,
            "other.py": OTHER,
            "nested.py": NESTED,
            "README.md": "A repo.\n",
            "tests/test_app.py": TESTS,
        },
    )
    git(repo, "mv", "big.py", "moved.py")
    git(repo, "rm", "-q", "other.py")
    commit_files(
        repo,
        {
            "pyproject.toml": PYTEST_SETTINGS + COVERAGE_SETTINGS,
            "app.py": APP_CHANGED,
            "hook.py": HOOK_CHANGED,
            "dup.py": DUPLICATE,
            "untested.py": UNTESTED,
            "tests/test_app.py": TESTS_CHANGED,
        },
        "Feature",
    )
    return repo


@pytest.fixture(scope="module")
def pr_report(pr_repo: Path) -> str:
    """Return the PR form of the report for the `feature` branch."""
    return run(pr_repo, "--base", "dev")


@pytest.fixture(scope="module")
def codebase_report(pr_repo: Path) -> str:
    """Return the codebase form of the report for the `feature` branch."""
    return run(pr_repo, "--codebase")


# Criterion 5: the PR form.


def test_pr_form_names_the_head_commit(pr_repo: Path, pr_report: str) -> None:
    """The first line names the commit that the report measured."""
    head = git(pr_repo, "rev-parse", "HEAD")
    assert pr_report.splitlines()[0] == f"Head: {head}"


def test_pr_form_names_each_tool_with_its_version(pr_report: str) -> None:
    """The `Tools:` line names radon, coverage, jscpd, and the line count."""
    radon = importlib.metadata.version("radon")
    coverage = importlib.metadata.version("coverage")
    assert pr_report.splitlines()[1] == (
        f"Tools: complexity: radon {radon}, "
        f"crap: radon {radon} and coverage {coverage}, "
        f"duplication: jscpd {jscpd_version()}, file length: line count"
    )


def test_pr_form_has_the_table_without_thresholds(pr_report: str) -> None:
    """The table has the four columns, and no threshold column."""
    assert "\n| Metric | Where | Base | Head |\n|---|---|---|---|\n" in pr_report
    assert "Threshold" not in pr_report


def test_pr_form_measures_a_changed_function(pr_report: str) -> None:
    """A changed function has rows with its base and head values."""
    assert row("complexity", "app.py:grow", 1, 2) in pr_report
    # Head: 2 of the 3 body lines run, so 2^2 * (1 - 2/3)^3 + 2 = 2.15.
    assert row("crap", "app.py:grow", "1.0", "2.1") in pr_report


def test_pr_form_measures_a_touched_file(pr_report: str) -> None:
    """A changed file has its `file length` and `duplication` rows."""
    assert row("file length", "app.py", lines(APP), lines(APP_CHANGED)) in pr_report
    assert row("duplication", "app.py", 0, 0) in pr_report


def test_pr_form_counts_the_lines_in_a_clone(pr_report: str) -> None:
    """A new file with two copies of a block has duplicated lines."""
    assert re.search(
        r"^\| duplication \| dup\.py \| — \| [1-9]\d* \|$", pr_report, re.MULTILINE
    )


def test_pr_form_skips_crap_and_duplication_of_tests(pr_report: str) -> None:
    """A test file has `file length` and `complexity` rows only."""
    assert row("complexity", "tests/test_app.py:test_keep_keeps", "—", 2) in pr_report
    assert "| file length | tests/test_app.py |" in pr_report
    assert "| crap | tests/" not in pr_report
    assert "| duplication | tests/" not in pr_report


def test_pr_form_measures_only_python_files(pr_report: str) -> None:
    """A changed file that is not Python has no row."""
    assert "pyproject.toml" not in pr_report


# Criterion 6: base values, new code, renames, deletes, and untouched code.


def test_pr_form_marks_a_new_function(pr_report: str) -> None:
    """A new function has `—` as its base."""
    assert row("complexity", "app.py:shrink", "—", 1) in pr_report
    assert row("crap", "app.py:shrink", "—", "2.0") in pr_report


def test_pr_form_marks_a_new_file(pr_report: str) -> None:
    """A new file has `—` as its base."""
    assert row("file length", "dup.py", "—", lines(DUPLICATE)) in pr_report


def test_pr_form_keeps_the_base_of_a_renamed_file(pr_report: str) -> None:
    """A renamed file takes its base from its old path."""
    assert row("file length", "moved.py", lines(MOVED), lines(MOVED)) in pr_report
    assert "big.py" not in pr_report


def test_pr_form_has_no_row_for_deleted_code(pr_report: str) -> None:
    """A deleted function and a deleted file have no rows."""
    assert "app.py:drop" not in pr_report
    assert "other.py" not in pr_report


def test_pr_form_has_no_row_for_untouched_code(pr_report: str) -> None:
    """A function that the diff does not change has no row."""
    assert "app.py:keep" not in pr_report


# Criterion 7: crap with subprocess coverage, and a failing pytest.


def test_crap_counts_the_lines_that_a_subprocess_runs(pr_report: str) -> None:
    """Only a subprocess runs `main`, and both base and head count its lines.

    The base has no coverage settings, so the base run uses the checkout's.
    Without the subprocess lines, `crap` would be 1^2 * 1^3 + 1 = 2.0.
    """
    assert row("crap", "hook.py:main", "1.0", "1.0") in pr_report


def test_crap_counts_an_unimported_file_as_uncovered(pr_report: str) -> None:
    """Coverage never sees a file that no test runs: none of its lines ran.

    `pick` has complexity 2, so its `crap` is 2^2 * 1^3 + 2 = 6.0.
    """
    assert row("crap", "untested.py:pick", "—", "6.0") in pr_report


def test_the_base_run_has_the_checkouts_node_modules(tmp_path: Path) -> None:
    """The base worktree links the checkout's `node_modules`, so its tests pass."""
    repo = base_repo(
        tmp_path / "repo",
        {
            ".gitignore": "node_modules/\n",
            "pyproject.toml": PYTEST_SETTINGS + COVERAGE_SETTINGS,
            "app.py": APP,
            "hook.py": HOOK,
            "tests/test_app.py": TESTS,
            "tests/test_node.py": NODE_TEST,
        },
    )
    (repo / "node_modules").mkdir()
    commit_files(repo, {"app.py": APP_CHANGED}, "Change")
    report = run(repo, "--base", "dev")
    assert "Not measured: crap" not in report
    assert row("crap", "app.py:grow", "1.0", "2.1") in report


def test_an_outer_coverage_setting_does_not_reach_the_runs(tmp_path: Path) -> None:
    """A `COVERAGE_*` variable of an outer run does not break the `crap` runs.

    `COVERAGE_RCFILE` names a file that does not exist, so coverage would fail
    if the script passed it on.
    """
    repo = small_repo(tmp_path / "repo")
    commit_files(repo, {"app.py": APP_CHANGED}, "Change")
    missing = str(tmp_path / "missing.toml")
    report = run(repo, "--base", "dev", env={"COVERAGE_RCFILE": missing})
    assert "Not measured: crap" not in report
    assert row("crap", "app.py:grow", "1.0", "2.1") in report


def test_a_failing_base_test_leaves_crap_unmeasured(tmp_path: Path) -> None:
    """A base whose tests fail gives no `crap` rows, and keeps the other metrics."""
    failing = TESTS.replace("app.grow(1) == 2", "app.grow(1) == 3")
    repo = base_repo(
        tmp_path / "repo",
        {
            "pyproject.toml": PYTEST_SETTINGS + COVERAGE_SETTINGS,
            "app.py": APP,
            "hook.py": HOOK,
            "tests/test_app.py": failing,
        },
    )
    commit_files(repo, {"app.py": APP_CHANGED, "tests/test_app.py": TESTS}, "Fix")
    report = run(repo, "--base", "dev")
    assert "Not measured: crap — pytest failed at base" in report
    assert "| crap |" not in report
    assert row("complexity", "app.py:grow", 1, 2) in report


# Criterion 8: the codebase form.


def test_codebase_form_has_its_table(pr_repo: Path, codebase_report: str) -> None:
    """The codebase form has `Head:`, `Tools:`, and the three-column table."""
    report = codebase_report.splitlines()
    assert report[0] == f"Head: {git(pr_repo, 'rev-parse', 'HEAD')}"
    assert report[1].startswith("Tools: complexity: radon ")
    assert "\n| Metric | Where | Value |\n|---|---|---|\n" in codebase_report


def test_codebase_form_measures_the_whole_repo(codebase_report: str) -> None:
    """Untouched code has rows too, each with its head value."""
    assert row("complexity", "app.py:keep", 1) in codebase_report
    assert row("crap", "app.py:keep", "1.0") in codebase_report
    assert row("file length", "moved.py", lines(MOVED)) in codebase_report
    assert row("duplication", "app.py", 0) in codebase_report


def test_codebase_form_names_nested_functions(codebase_report: str) -> None:
    """A method of a class in a class, and a closure, have qualified names."""
    assert row("complexity", "nested.py:Outer.Inner.method", 1) in codebase_report
    assert row("complexity", "nested.py:outer.inner", 1) in codebase_report


def test_codebase_form_skips_crap_and_duplication_of_tests(
    codebase_report: str,
) -> None:
    """A test file has `file length` and `complexity` rows only."""
    assert row("complexity", "tests/test_app.py:test_grow", 2) in codebase_report
    assert "| crap | tests/" not in codebase_report
    assert "| duplication | tests/" not in codebase_report


# Criterion 9 and Review focus 2: a tool that cannot run.


def test_missing_jscpd_leaves_duplication_unmeasured(tmp_path: Path) -> None:
    """A copy of the script with no `node_modules` next to it still prints."""
    copy = tmp_path / "copy" / ".claude" / "skills" / "project-verify" / "scripts"
    copy.mkdir(parents=True)
    shutil.copy(SCRIPT, copy)
    repo = small_repo(tmp_path / "repo")
    commit_files(repo, {"app.py": APP_CHANGED}, "Change")
    report = run(repo, "--base", "dev", script=copy / SCRIPT.name)
    assert "Not measured: duplication — jscpd not installed" in report
    assert "| duplication |" not in report
    assert "duplication: jscpd" not in report
    assert row("complexity", "app.py:grow", 1, 2) in report


# Review focus 3: uncommitted changes.


def test_uncommitted_changes_mark_the_head_dirty(tmp_path: Path) -> None:
    """The report measures uncommitted changes, and says so in `Head:`."""
    repo = small_repo(tmp_path / "repo")
    write_files(repo, {"app.py": APP_CHANGED})
    report = run(repo, "--base", "dev")
    assert report.splitlines()[0] == f"Head: {git(repo, 'rev-parse', 'HEAD')}-dirty"
    assert row("complexity", "app.py:grow", 1, 2) in report


# Review focus 5: a PR with no Python change.


def test_a_pr_without_python_changes_has_no_rows(tmp_path: Path) -> None:
    """Most craft PRs change only skill text: the table has no rows."""
    repo = small_repo(tmp_path / "repo")
    commit_files(repo, {"README.md": "Skill text.\n"}, "Docs")
    report = run(repo, "--base", "dev")
    assert report.splitlines()[0].startswith("Head: ")
    assert report.splitlines()[1].startswith("Tools: ")
    assert report.endswith(NO_ROWS)
