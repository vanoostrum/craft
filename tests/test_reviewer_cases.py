# Copyright (C) 2026 Theo van Oostrum
"""`reviewer_cases.py` decides, scores, and compares runs of the reviewer set.

CRAFT-126 criteria 3, 5, and 6. Each test runs the script as the
`reviewer-cases` job and the release thread do: in a folder that stands for
the repo root, with result files in the form that `claude plugin eval --json`
writes.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.skill_text import PLUGIN_JSON, commit_all, git, origin_clone, write_file
from tests.skill_text import REVIEWER_CASES as SCRIPT
from tests.skill_text import REVIEWER_EVALS as CASES
from tests.skill_text import VERIFY_SKILL as VERIFY

KEY = "ANTHROPIC_API_KEY"
# A watched path of Decision 1 that is not a case folder.
REVIEW_SKILL = "plugins/craft/skills/review/SKILL.md"


def run(
    cwd: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the script in `cwd` with `args`, and return the process."""
    return subprocess.run(  # noqa: S603 - runs the script under test.
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        check=False,
    )


# Criterion 3: `gate`.


def new_repo(tmp_path: Path, name: str) -> Path:
    """Return a clone of a bare `origin`, with one base commit on `dev`."""
    _, root = origin_clone(tmp_path, "dev", name)
    write_file(root, "README.md")
    commit_all(root, "base")
    return root


def tag(repo: Path, name: str) -> None:
    """Tag the head as `name`, here and on `origin`, as a release does."""
    git(repo, "tag", name)
    git(repo, "push", "-q", "origin", name)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a repo whose base commit is tagged `v2.9.0` and `v2.10.0`."""
    root = new_repo(tmp_path, "repo")
    tag(root, "v2.9.0")
    tag(root, "v2.10.0")
    return root


def gate(
    repo: Path, base: str, base_ref: str, key: str = "sk-test"
) -> tuple[subprocess.CompletedProcess[str], str, str]:
    """Run `gate` as the job does; return the process, the output, and the summary."""
    output = repo.parent / "github_output"
    summary = repo.parent / "step_summary"
    output.write_text("", encoding="utf-8")
    summary.write_text("", encoding="utf-8")
    env = {
        KEY: key,
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
        "GITHUB_BASE_REF": base_ref,
    }
    result = run(repo, "gate", base, env=env)
    return (
        result,
        output.read_text(encoding="utf-8"),
        summary.read_text(encoding="utf-8"),
    )


def outputs(text: str) -> dict[str, str]:
    """Return the `key=value` lines of `$GITHUB_OUTPUT` as a dict."""
    return dict(line.split("=", 1) for line in text.splitlines() if line)


def test_a_release_without_a_reviewer_change_does_not_run(repo: Path) -> None:
    """On `main`, no watched path changed since the highest tag: no run."""
    write_file(repo, "docs/a.md")
    commit_all(repo, "docs")
    result, output, summary = gate(repo, "unused", "main")
    assert result.returncode == 0, result.stderr
    reason = "no reviewer change since v2.10.0"
    assert outputs(output) == {"run": "false", "reason": reason, "cases": ""}
    assert f"run=false — {reason}" in result.stdout
    assert f"run=false — {reason}" in summary


def test_a_release_with_an_empty_set_does_not_run(repo: Path) -> None:
    """Review focus 1: a reviewer change, but the set has no cases: no run."""
    write_file(repo, REVIEW_SKILL)
    write_file(repo, CASES / "README.md")
    write_file(repo, CASES / "results" / "x" / "aggregate-result.json")
    commit_all(repo, "review")
    result, output, summary = gate(repo, "unused", "main")
    assert result.returncode == 0, result.stderr
    reason = "the reviewer set has no cases"
    assert outputs(output)["run"] == "false"
    assert outputs(output)["reason"] == reason
    assert f"run=false — {reason}" in summary


def test_a_release_with_a_reviewer_change_runs_every_case(repo: Path) -> None:
    """On `main`, a watched path changed and the set has cases: all cases run."""
    write_file(repo, CASES / "b-case" / "prompt.md")
    write_file(repo, CASES / "a-case" / "prompt.md")
    commit_all(repo, "cases")
    tag(repo, "v2.11.0")
    write_file(repo, "plugins/craft/skills/rules/findings.md")
    commit_all(repo, "findings")
    result, output, summary = gate(repo, "unused", "main")
    assert result.returncode == 0, result.stderr
    assert outputs(output) == {
        "run": "true",
        "reason": "a watched path changed since v2.11.0",
        "cases": "a-case,b-case",
    }
    assert "run=true — a watched path changed since v2.11.0" in summary


@pytest.mark.parametrize(
    "watched",
    [
        "plugins/craft/skills/review/SKILL.md",
        "plugins/craft/skills/rules/SKILL.md",
        "plugins/craft/skills/rules/findings.md",
        "plugins/craft/skills/rules/engineering.md",
        "plugins/craft/skills/rules/profiles/nextjs.md",
        "plugins/craft/skills/rules/models.md",
        "plugins/craft/reviewer-evals/README.md",
    ],
)
def test_each_watched_path_starts_a_release_run(repo: Path, watched: str) -> None:
    """Decision 1: a change to any watched path runs the set before a release."""
    write_file(repo, CASES / "a-case" / "prompt.md")
    commit_all(repo, "case")
    tag(repo, "v2.11.0")
    write_file(repo, watched, "changed\n")
    commit_all(repo, "watched")
    result, output, _ = gate(repo, "unused", "main")
    assert result.returncode == 0, result.stderr
    assert outputs(output)["run"] == "true"


@pytest.mark.parametrize(
    "other",
    ["plugins/craft/skills/rules/spec-review.md", "plugins/craft/skills/build/x.md"],
)
def test_other_plugin_paths_do_not_start_a_release_run(repo: Path, other: str) -> None:
    """A path next to the watched ones, such as the spec review, starts no run."""
    write_file(repo, CASES / "a-case" / "prompt.md")
    commit_all(repo, "case")
    tag(repo, "v2.11.0")
    write_file(repo, other)
    commit_all(repo, "other")
    _, output, _ = gate(repo, "unused", "main")
    assert outputs(output)["run"] == "false"


def test_the_highest_tag_is_found_by_version_order(repo: Path) -> None:
    """`v2.10.0` is after `v2.9.0`, also when a later commit has `v2.9.1`."""
    write_file(repo, REVIEW_SKILL)
    commit_all(repo, "review")
    tag(repo, "v2.9.1")
    _, output, _ = gate(repo, "unused", "main")
    assert outputs(output)["reason"] == "the reviewer set has no cases"
    write_file(repo, "docs/b.md")
    commit_all(repo, "docs")
    tag(repo, "v2.10.1")
    _, output, _ = gate(repo, "unused", "main")
    assert outputs(output)["reason"] == "no reviewer change since v2.10.1"


def test_a_release_before_the_first_tag_runs_every_case(tmp_path: Path) -> None:
    """With no `vX.Y.Z` tag on `origin`, there is nothing to compare: all cases run."""
    root = new_repo(tmp_path, "untagged")
    write_file(root, CASES / "a-case" / "prompt.md")
    commit_all(root, "case")
    _, output, _ = gate(root, "unused", "main")
    assert outputs(output) == {
        "run": "true",
        "reason": "no release tag yet",
        "cases": "a-case",
    }


def test_a_pr_to_dev_runs_only_the_changed_cases(repo: Path) -> None:
    """Decision 7: on a PR to `dev`, only the case folders that the PR changes run."""
    write_file(repo, CASES / "old-case" / "prompt.md")
    base = commit_all(repo, "old case")
    write_file(repo, CASES / "new-case" / "prompt.md")
    write_file(repo, CASES / "new-case" / "graders" / "loads-review.md")
    write_file(repo, REVIEW_SKILL)
    commit_all(repo, "new case")
    result, output, summary = gate(repo, base, "dev")
    assert result.returncode == 0, result.stderr
    assert outputs(output) == {
        "run": "true",
        "reason": "the PR changes the cases new-case",
        "cases": "new-case",
    }
    assert "run=true — the PR changes the cases new-case" in summary


def test_a_pr_to_dev_without_a_case_change_does_not_run(repo: Path) -> None:
    """A PR to `dev` that changes the reviewer but no case folder starts no run."""
    write_file(repo, CASES / "old-case" / "prompt.md")
    base = commit_all(repo, "old case")
    write_file(repo, REVIEW_SKILL)
    write_file(repo, CASES / "README.md", "new\n")
    write_file(repo, CASES / "results" / "r" / "aggregate-result.json")
    commit_all(repo, "review")
    result, output, _ = gate(repo, base, "dev")
    assert result.returncode == 0, result.stderr
    assert outputs(output) == {
        "run": "false",
        "reason": "the PR changes no case folder",
        "cases": "",
    }


def test_a_pr_that_only_deletes_a_case_does_not_run(repo: Path) -> None:
    """A deleted case folder is not a case to run: `cases=` lists only live cases."""
    write_file(repo, CASES / "old-case" / "prompt.md")
    write_file(repo, CASES / "kept-case" / "prompt.md")
    base = commit_all(repo, "cases")
    git(repo, "rm", "-q", "-r", str(CASES / "old-case"))
    commit_all(repo, "delete")
    _, output, _ = gate(repo, base, "dev")
    assert outputs(output)["run"] == "false"
    assert outputs(output)["cases"] == ""


def test_an_empty_secret_fails_when_a_run_is_due(repo: Path) -> None:
    """Without the secret, a due run fails the job and names the secret."""
    write_file(repo, CASES / "old-case" / "prompt.md")
    base = commit_all(repo, "case")
    write_file(repo, CASES / "old-case" / "prompt.md", "changed\n")
    commit_all(repo, "change")
    result, output, _ = gate(repo, base, "dev", key=" ")
    assert result.returncode != 0
    assert KEY in result.stdout + result.stderr
    assert "run=" not in output


def test_an_empty_secret_is_fine_when_no_run_is_due(repo: Path) -> None:
    """A PR without a case change needs no secret, so it does not fail."""
    write_file(repo, "docs/a.md")
    base = git(repo, "rev-parse", "HEAD~0")
    commit_all(repo, "docs")
    result, output, _ = gate(repo, base, "dev", key="")
    assert result.returncode == 0, result.stderr
    assert outputs(output)["run"] == "false"


# Criterion 5: `score`.

KINDS = """\
# verify

## Reviewer cases

| Case | Kind | Should catch | Source |
|---|---|---|---|
| `escape-one` | escape | `rule` **Reuse before you write.** | CRAFT-900 |
| `escape-two` | escape | `criterion` 2 | CRAFT-901 |
| `clean-one` | clean | nothing | CRAFT-131 |
| `escape-three` | escape | `criterion` 3 | CRAFT-902 |
| `clean-two` | clean | nothing | CRAFT-903 |

## Try a step by hand
"""


def eval_run(*, score: float, error: str | None = None) -> dict[str, object]:
    """Return one run of a case, as `claude plugin eval --json` writes it."""
    return {"score": score, "error": error, "graders": []}


def result_file(
    tmp_path: Path, name: str, cases: dict[str, list[dict[str, object]]]
) -> str:
    """Write an eval result with `cases` to `name`, and return its path."""
    result = {
        "costUsd": 0.4,
        "cases": [{"name": n, "arms": {"with": runs}} for n, runs in cases.items()],
    }
    path = tmp_path / name
    path.write_text(json.dumps(result), encoding="utf-8")
    return str(path)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Return a repo root whose `verify` skill lists three reviewer cases."""
    folder = tmp_path / "root"
    write_file(folder, VERIFY, KINDS)
    return folder


def score(root: Path, expected: str, *files: str) -> subprocess.CompletedProcess[str]:
    """Run `score --expected <expected> <files>` in `root`."""
    return run(root, "score", "--expected", expected, *files)


def test_score_prints_each_case_and_the_counts(root: Path, tmp_path: Path) -> None:
    """An escape case is caught or missed, a clean case passed or blocked."""
    first = result_file(
        tmp_path,
        "first.json",
        {
            "escape-one": [eval_run(score=1)],
            "escape-two": [eval_run(score=0.5)],
            "clean-one": [eval_run(score=0)],
        },
    )
    result = score(root, "escape-one,escape-two,clean-one", first)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "## Reviewer cases\n\n"
        "- clean-one: blocked\n"
        "- escape-one: caught\n"
        "- escape-two: missed\n\n"
        "Escape cases caught: 1 of 2\n"
        "Clean cases passed: 0 of 1\n"
    )


def test_a_second_run_that_passes_counts(root: Path, tmp_path: Path) -> None:
    """Review focus 3: a case that misses once and passes on its second run passes."""
    first = result_file(
        tmp_path,
        "first.json",
        {"escape-one": [eval_run(score=0)], "clean-one": [eval_run(score=0.5)]},
    )
    second = result_file(tmp_path, "second.json", {"escape-one": [eval_run(score=1)]})
    result = score(root, "escape-one,clean-one", first, second)
    assert "- escape-one: caught\n" in result.stdout
    assert "- clean-one: blocked\n" in result.stdout
    assert "Escape cases caught: 1 of 1\n" in result.stdout


def test_a_case_whose_runs_all_end_in_an_error_is_error(
    root: Path, tmp_path: Path
) -> None:
    """Both runs time out: the case is `error`, and counts as not passed."""
    first = result_file(
        tmp_path, "first.json", {"escape-one": [eval_run(score=0, error="timeout")]}
    )
    second = result_file(
        tmp_path, "second.json", {"escape-one": [eval_run(score=0, error="timeout")]}
    )
    result = score(root, "escape-one", first, second)
    assert "- escape-one: error\n" in result.stdout
    assert "Escape cases caught: 0 of 1\n" in result.stdout


def test_one_error_and_one_miss_is_a_miss(root: Path, tmp_path: Path) -> None:
    """Only a case whose every run ended in an error is `error`."""
    first = result_file(
        tmp_path, "first.json", {"escape-one": [eval_run(score=0, error="timeout")]}
    )
    second = result_file(tmp_path, "second.json", {"escape-one": [eval_run(score=0)]})
    result = score(root, "escape-one", first, second)
    assert "- escape-one: missed\n" in result.stdout


def test_an_expected_case_without_a_result_is_error(root: Path, tmp_path: Path) -> None:
    """Review focus 6: a case that the cost cap left out is `error`, not missing."""
    first = result_file(tmp_path, "first.json", {"escape-one": [eval_run(score=1)]})
    result = score(root, "escape-one,clean-one", first)
    assert "- clean-one: error\n" in result.stdout
    assert "Clean cases passed: 0 of 1\n" in result.stdout


def test_a_missing_result_file_leaves_its_cases_as_error(
    root: Path, tmp_path: Path
) -> None:
    """A run that crashed before it wrote its file gives `error` for its cases."""
    result = score(root, "escape-one", str(tmp_path / "gone.json"))
    assert result.returncode == 0, result.stderr
    assert "- escape-one: error\n" in result.stdout


def test_score_needs_a_table_row_for_each_case(root: Path, tmp_path: Path) -> None:
    """A case without a row in the `verify` table has no kind: the script fails."""
    first = result_file(tmp_path, "first.json", {"stray": [eval_run(score=1)]})
    result = score(root, "stray", first)
    assert result.returncode != 0
    assert "stray" in result.stderr


# `score` exits with this code on a case without a row in the `verify` table.
UNKNOWN_CASE = 2


def rerun(root: Path, expected: str, *files: str) -> subprocess.CompletedProcess[str]:
    """Run `score --expected <expected> --rerun <files>` in `root`."""
    return run(root, "score", "--expected", expected, "--rerun", *files)


def test_rerun_lists_each_case_that_did_not_pass(root: Path, tmp_path: Path) -> None:
    """CRAFT-305 review focus 1: missed, blocked, all-error, and missing cases."""
    first = result_file(
        tmp_path,
        "first.json",
        {
            "escape-one": [eval_run(score=1)],
            "escape-two": [eval_run(score=0)],
            "clean-one": [eval_run(score=0.5)],
            "escape-three": [eval_run(score=0, error="timeout")],
        },
    )
    expected = "escape-one,escape-two,clean-one,escape-three,clean-two"
    result = rerun(root, expected, first)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "clean-one\nclean-two\nescape-three\nescape-two\n"


def test_rerun_lists_a_case_with_an_error_and_a_miss_once(
    root: Path, tmp_path: Path
) -> None:
    """CRAFT-305 review focus 2: one error run and one miss give one line."""
    first = result_file(
        tmp_path,
        "first.json",
        {
            "escape-one": [eval_run(score=0, error="timeout")],
            "clean-one": [eval_run(score=1)],
        },
    )
    second = result_file(tmp_path, "second.json", {"escape-one": [eval_run(score=0)]})
    result = rerun(root, "escape-one,clean-one", first, second)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "escape-one\n"


def test_rerun_needs_a_table_row_for_each_case(root: Path, tmp_path: Path) -> None:
    """CRAFT-305 review focus 3: a case without a kind fails, so no pass is skipped."""
    first = result_file(tmp_path, "first.json", {"stray": [eval_run(score=0)]})
    result = rerun(root, "stray", first)
    assert result.returncode == UNKNOWN_CASE
    assert "stray" in result.stderr
    assert result.stdout == ""


# Criterion 4: `budget`, the job's $3 cap over every run (Decision 2).


def budget(
    tmp_path: Path, costs: list[float | None]
) -> subprocess.CompletedProcess[str]:
    """Write one result file per cost into `results/`, and run `budget` on it."""
    folder = tmp_path / "results"
    folder.mkdir()
    for number, cost in enumerate(costs):
        result: dict[str, object] = {"cases": []}
        if cost is not None:
            result["costUsd"] = cost
        (folder / f"r{number}.json").write_text(json.dumps(result), encoding="utf-8")
    return run(tmp_path, "budget", str(folder))


def test_budget_gives_the_whole_cap_before_the_first_run(tmp_path: Path) -> None:
    """No result file yet: the first run gets $3."""
    result = budget(tmp_path, [])
    assert (result.returncode, result.stdout) == (0, "3.00\n")


def test_budget_gives_what_every_earlier_run_left(tmp_path: Path) -> None:
    """Each run, first or second, gets $3 minus what all earlier runs spent."""
    result = budget(tmp_path, [1.2, 0.5, None])
    assert (result.returncode, result.stdout) == (0, "1.30\n")


def test_budget_stops_when_the_cap_is_spent(tmp_path: Path) -> None:
    """At $3 spent no run starts, and the reason goes to the log."""
    result = budget(tmp_path, [2.0, 1.0])
    assert result.returncode == 1
    assert result.stdout == "No budget left: the runs spent $3.00 of $3.\n"


def test_budget_without_a_results_folder_gives_the_whole_cap(tmp_path: Path) -> None:
    """A job whose first run wrote nothing still gets its whole cap."""
    result = run(tmp_path, "budget", str(tmp_path / "missing"))
    assert (result.returncode, result.stdout) == (0, "3.00\n")


# Criterion 6: `compare`.

PREVIOUS = """\
# Craft 2.11.0

## Reviewer cases

- clean-one: passed
- escape-one: caught
- escape-two: missed (new)
- gone-case: caught

Escape cases caught: 2 of 3 (last: —)
Clean cases passed: 1 of 1 (last: —)

## Release steps
"""


def section(*lines: str, escape: str, clean: str) -> str:
    """Return a `score` section with case `lines` and the two count lines."""
    body = "".join(f"{line}\n" for line in lines)
    return (
        f"## Reviewer cases\n\n{body}\n"
        f"Escape cases caught: {escape}\nClean cases passed: {clean}\n"
    )


# The version in `plugin.json` while `compare` runs, and the release before it.
CURRENT_VERSION = "2.12.0"
PREVIOUS_VERSION = "2.11.0"
NOTES = "notes"


def write_note(root: Path, version: str, text: str) -> None:
    """Write the release note of `version` into the notes folder of `root`."""
    write_file(root, Path(NOTES) / f"craft-v{version}.md", text)


def compare(
    root: Path, current: str, previous: str | None
) -> subprocess.CompletedProcess[str]:
    """Write the current section and the previous note, and run `compare` in `root`.

    `plugin.json` is at `CURRENT_VERSION`, and `previous` is the release note of
    `PREVIOUS_VERSION`. Without `previous`, the notes folder holds only the
    notes that the test wrote.
    """
    write_file(root, PLUGIN_JSON, json.dumps({"version": CURRENT_VERSION}))
    write_file(root, "current.md", current)
    if previous is not None:
        write_note(root, PREVIOUS_VERSION, previous)
    return run(root, "compare", "current.md", "--notes", NOTES)


@pytest.fixture
def cases_root(root: Path) -> Path:
    """Return a repo root with the case folders of the current set."""
    for name in ("clean-one", "escape-one", "escape-two", "escape-three"):
        write_file(root, CASES / name / "prompt.md")
    return root


def test_compare_without_a_change_exits_0(cases_root: Path) -> None:
    """No regression and no error: the section and the last counts, exit 0."""
    current = section(
        "- clean-one: passed",
        "- escape-one: caught",
        "- escape-two: caught",
        escape="2 of 2",
        clean="1 of 1",
    )
    result = compare(cases_root, current, PREVIOUS)
    assert result.returncode == 0, result.stdout
    assert result.stdout == (
        "- clean-one: passed\n"
        "- escape-one: caught\n"
        "- escape-two: caught\n\n"
        "Removed: gone-case\n\n"
        "Escape cases caught: 2 of 2 (last: 2 of 3)\n"
        "Clean cases passed: 1 of 1 (last: 1 of 1)\n"
    )


def test_compare_names_each_regression_and_exits_1(cases_root: Path) -> None:
    """A case that passed last time and misses now is a regression."""
    current = section(
        "- clean-one: blocked",
        "- escape-one: missed",
        "- escape-two: missed",
        escape="0 of 2",
        clean="0 of 1",
    )
    result = compare(cases_root, current, PREVIOUS)
    assert result.returncode == 1
    assert "Regression: clean-one\n" in result.stdout
    assert "Regression: escape-one\n" in result.stdout
    # It missed last time too, so it is no regression.
    assert "Regression: escape-two" not in result.stdout


def test_compare_names_each_error_and_exits_1(cases_root: Path) -> None:
    """An `error` stops the release like a regression."""
    current = section(
        "- clean-one: passed",
        "- escape-one: error",
        escape="0 of 1",
        clean="1 of 1",
    )
    result = compare(cases_root, current, PREVIOUS)
    assert result.returncode == 1
    assert "Error: escape-one\n" in result.stdout
    assert "Regression: escape-one" not in result.stdout


def test_compare_marks_a_new_case_that_does_not_pass(cases_root: Path) -> None:
    """A new case that misses is `<status> (new)`, and no regression."""
    current = section(
        "- clean-one: passed",
        "- escape-one: caught",
        "- escape-three: missed",
        escape="1 of 2",
        clean="1 of 1",
    )
    result = compare(cases_root, current, PREVIOUS)
    assert result.returncode == 0, result.stdout
    assert "- escape-three: missed (new)\n" in result.stdout
    assert "Regression" not in result.stdout


def test_compare_lists_only_cases_without_a_folder_as_removed(
    cases_root: Path,
) -> None:
    """A previous case with a folder but no result now is not `Removed:`."""
    current = section("- clean-one: passed", escape="0 of 0", clean="1 of 1")
    result = compare(cases_root, current, PREVIOUS)
    assert "Removed: gone-case\n" in result.stdout
    assert "escape-one" not in result.stdout.split("Removed:", 1)[1]


@pytest.mark.parametrize("previous", [None, "# Craft 2.10.0\n\nNo reviewer cases.\n"])
def test_compare_without_previous_case_lines_has_no_last(
    cases_root: Path, previous: str | None
) -> None:
    """Review focus 2: at the first scored release, no regression and `last: —`."""
    current = section(
        "- clean-one: blocked", "- escape-one: missed", escape="0 of 1", clean="0 of 1"
    )
    result = compare(cases_root, current, previous)
    assert result.returncode == 0, result.stdout
    assert "Regression" not in result.stdout
    assert "Escape cases caught: 0 of 1 (last: —)\n" in result.stdout
    assert "Clean cases passed: 0 of 1 (last: —)\n" in result.stdout


def test_compare_still_stops_on_an_error_at_the_first_release(
    cases_root: Path,
) -> None:
    """Decision 15: an `error` stops the release also without a previous note."""
    current = section("- escape-one: error", escape="0 of 1", clean="0 of 0")
    result = compare(cases_root, current, None)
    assert result.returncode == 1
    assert "Error: escape-one\n" in result.stdout


def scored_note(version: str, escape_one: str) -> str:
    """Return a release note whose section scores `escape-one` as `escape_one`."""
    return (
        f"# Craft {version}\n\n## Reviewer cases\n\n- escape-one: {escape_one}\n\n"
        "Escape cases caught: 0 of 1 (last: —)\n"
    )


MISSED_NOW = section("- escape-one: missed", escape="0 of 1", clean="0 of 0")


def test_compare_takes_the_highest_scored_version_not_the_name_order(
    cases_root: Path,
) -> None:
    """Review focus 1: 2.11.0 is the last scored release, not 2.9.0."""
    write_note(cases_root, "2.9.0", scored_note("2.9.0", "missed"))
    write_note(cases_root, "2.11.0", scored_note("2.11.0", "caught"))
    result = compare(cases_root, MISSED_NOW, None)
    assert result.returncode == 1
    assert "Regression: escape-one\n" in result.stdout


def test_compare_skips_the_note_of_the_current_release(cases_root: Path) -> None:
    """Review focus 2: the note at the `plugin.json` version is not the last one."""
    write_note(cases_root, CURRENT_VERSION, scored_note(CURRENT_VERSION, "caught"))
    write_note(cases_root, "2.11.0", scored_note("2.11.0", "missed"))
    result = compare(cases_root, MISSED_NOW, None)
    assert result.returncode == 0, result.stdout
    assert "Regression" not in result.stdout


def test_compare_skips_a_newer_note_without_case_lines(cases_root: Path) -> None:
    """Review focus 3: a `not run` note is passed over for the older scored one."""
    write_note(cases_root, "2.9.0", scored_note("2.9.0", "caught"))
    not_run = "# Craft 2.11.0\n\nReviewer cases: not run — no reviewer change\n"
    write_note(cases_root, "2.11.0", not_run)
    result = compare(cases_root, MISSED_NOW, None)
    assert result.returncode == 1
    assert "Regression: escape-one\n" in result.stdout


def test_compare_without_a_notes_folder_has_no_last(cases_root: Path) -> None:
    """Review focus 4: a missing notes folder counts as empty."""
    current = section("- escape-one: error", escape="0 of 1", clean="0 of 0")
    result = compare(cases_root, current, None)
    assert not (cases_root / NOTES).exists()
    assert result.returncode == 1
    assert "Error: escape-one\n" in result.stdout
    assert "Escape cases caught: 0 of 1 (last: —)\n" in result.stdout


def test_compare_output_reads_back_as_a_previous_section(cases_root: Path) -> None:
    """The release note holds the `compare` output, which the next release reads."""
    current = section(
        "- clean-one: passed",
        "- escape-one: caught",
        "- escape-three: missed",
        escape="1 of 2",
        clean="1 of 1",
    )
    note = "## Reviewer cases\n\n" + compare(cases_root, current, PREVIOUS).stdout
    again = section(
        "- clean-one: passed",
        "- escape-one: missed",
        "- escape-three: missed",
        escape="0 of 2",
        clean="1 of 1",
    )
    result = compare(cases_root, again, note)
    assert result.returncode == 1
    assert result.stdout.count("Regression:") == 1
    assert "Regression: escape-one\n" in result.stdout
    assert "(last: 1 of 2)" in result.stdout
