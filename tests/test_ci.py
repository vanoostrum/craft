# Copyright (C) 2026 Theo van Oostrum
"""The CI workflow runs the checks, and skips the eval smoke suite, as agreed."""

import re
from pathlib import Path
from typing import Any

import yaml

from tests.skill_text import CLAUDE_MD, METRIC_REPORT, table_row

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "ci.yml"
EVAL_COMMAND = (
    "claude plugin eval plugins/craft --trust-plugin --no-publish "
    "--ablation none --runs 1 --max-cost-usd 1"
)


def workflow() -> dict[Any, Any]:
    """Return the parsed CI workflow."""
    return yaml.safe_load(CI.read_text(encoding="utf-8"))


def job(name: str) -> dict[str, Any]:
    """Return one job of the CI workflow."""
    return workflow()["jobs"][name]


def step_named(job_steps: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """Return the step called `name`."""
    return next(s for s in job_steps if s.get("name") == name)


def check_steps() -> list[str]:
    """Return the `run` commands of the `checks` job, in order."""
    return [s["run"] for s in job("checks")["steps"] if "run" in s]


def test_checks_uses_shellcheck_from_uv() -> None:
    """`checks` runs shellcheck from the `shellcheck-py` dev dependency."""
    assert "uv run shellcheck plugins/craft/skills/rules/scripts/gallery-shot" in (
        check_steps()
    )


def test_evals_job_is_skipped() -> None:
    """The `evals` job is off, so CI runs no smoke suite (docs/adr/0014)."""
    assert job("evals")["if"] is False


def test_evals_checks_out_the_full_history() -> None:
    """The gate diffs against the PR base, so the checkout fetches every commit."""
    checkout = job("evals")["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["fetch-depth"] == 0


def test_evals_runs_the_suite_only_after_the_gate_says_so() -> None:
    """The gate runs first, with the secret and the base SHA; then the suite."""
    steps = job("evals")["steps"]
    gate = step_named(steps, "Gate")
    suite = step_named(steps, "Smoke suite")
    assert steps.index(gate) < steps.index(suite)
    assert "python3 .github/scripts/evals_gate.py" in gate["run"]
    assert "github.event.pull_request.base.sha" in gate["run"]
    assert gate["env"]["ANTHROPIC_API_KEY"] == "${{ secrets.ANTHROPIC_API_KEY }}"
    assert suite["if"] == f"steps.{gate['id']}.outputs.run == 'true'"


def test_evals_runs_the_agreed_command() -> None:
    """The suite runs word for word as agreed, without a tool grant."""
    suite = step_named(job("evals")["steps"], "Smoke suite")
    assert EVAL_COMMAND in suite["run"]
    assert "--allow-tools" not in suite["run"]
    assert suite["env"]["ANTHROPIC_API_KEY"] == "${{ secrets.ANTHROPIC_API_KEY }}"


def test_evals_keeps_the_traces() -> None:
    """The suite keeps each run's trace, so `Show scores` can print its Skill calls."""
    suite = step_named(job("evals")["steps"], "Smoke suite")
    assert "--keep-temp" in suite["run"]


def test_evals_uploads_no_transcripts() -> None:
    """The upload hook is off in CI."""
    suite = step_named(job("evals")["steps"], "Smoke suite")
    assert "env -u CRAFT_GCS_BUCKET claude plugin eval" in suite["run"]


def test_evals_installs_a_pinned_cli() -> None:
    """A new Claude Code release cannot turn `evals` red on its own."""
    install = step_named(job("evals")["steps"], "Install Claude Code")
    assert "npm install -g @anthropic-ai/claude-code@2." in install["run"]


def test_evals_prints_the_scores_also_on_failure() -> None:
    """The job log names each case and each failed grader, so a red run is readable."""
    show = step_named(job("evals")["steps"], "Show scores")
    assert show["if"] == "always() && steps.suite.outcome != 'skipped'"
    assert (
        "python3 .github/scripts/eval_scores.py eval-results/result.json"
        in (show["run"])
    )


def test_evals_uploads_the_results_also_on_failure() -> None:
    """The JSON result and the report are uploaded, also when the suite fails."""
    steps = job("evals")["steps"]
    suite = step_named(steps, "Smoke suite")
    upload = step_named(steps, "Upload results")
    assert upload["uses"].startswith("actions/upload-artifact@")
    assert upload["if"] == "always()"
    assert upload["with"]["name"] == "eval-results"
    folder = upload["with"]["path"]
    assert f"--json {folder}/" in suite["run"]
    assert f"--report {folder}/" in suite["run"]


# CRAFT-108 criteria 10 and 11: `npm ci` and the `metrics` job.


def test_checks_installs_jscpd_after_uv() -> None:
    """`checks` runs `npm ci` right after `uv sync --frozen`, for the jscpd tests."""
    commands = check_steps()
    assert commands[:2] == ["uv sync --frozen", "npm ci"]


def test_metrics_runs_only_on_pull_requests() -> None:
    """The report compares a PR with its base, so `metrics` runs on PRs only."""
    assert job("metrics")["if"] == "github.event_name == 'pull_request'"


def test_metrics_checks_out_the_pr_head_with_full_history() -> None:
    """The report measures the PR head commit, not the merge commit, and its base."""
    checkout = job("metrics")["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha }}"
    assert checkout["with"]["fetch-depth"] == 0


def test_metrics_installs_like_checks() -> None:
    """`metrics` installs the locked Python and Node tools, as `checks` does."""
    steps = job("metrics")["steps"]
    commands = [s["run"] for s in steps if "run" in s]
    assert commands[:2] == ["uv sync --frozen", "npm ci"]


def test_metrics_writes_the_report_to_the_job_summary() -> None:
    """The report runs against the PR base commit, into the log and the summary."""
    report = step_named(job("metrics")["steps"], "Metric report")
    assert METRIC_REPORT in report["run"]
    assert '--base "${{ github.event.pull_request.base.sha }}"' in report["run"]
    assert 'tee -a "$GITHUB_STEP_SUMMARY"' in report["run"]
    # bash with pipefail, so a crash of the script still fails the step.
    assert report["shell"] == "bash"


# CRAFT-126 criterion 4: the `reviewer-cases` job.

REVIEWER_STEPS = ("Gate", "Install Claude Code", "Reviewer set", "Score")
REVIEWER_COMMAND = (
    "claude plugin eval plugins/craft --eval-dir reviewer-evals --trust-plugin "
    "--no-publish --ablation none --runs 1"
)
# Decision 2: each run gets what is left of the job's $3, so the job spends at
# most $3 over all its runs, on a PR to `main` and on a PR to `dev`.
BUDGET = (
    "left=$(python3 .github/scripts/reviewer_cases.py budget reviewer-results) || "
    '{ echo "$left";'
)
# The version whose `claude plugin eval --help` lists `--eval-dir`.
CLAUDE_CODE = "@anthropic-ai/claude-code@2.1.337"
# Decision 2: a stuck run ends after this many minutes.
JOB_MINUTES = 30


def reviewer_step(name: str) -> dict[str, Any]:
    """Return the step `name` of the `reviewer-cases` job."""
    return step_named(job("reviewer-cases")["steps"], name)


def test_reviewer_cases_runs_on_pull_requests_for_at_most_30_minutes() -> None:
    """The job runs on each PR, and a stuck run ends after 30 minutes."""
    reviewer = job("reviewer-cases")
    assert reviewer["name"] == "reviewer-cases"
    assert reviewer["if"] == "github.event_name == 'pull_request'"
    assert reviewer["timeout-minutes"] == JOB_MINUTES


def test_reviewer_cases_checks_out_the_history_and_the_tags() -> None:
    """The gate compares with the last tag or the PR base, so it needs both."""
    checkout = job("reviewer-cases")["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["fetch-depth"] == 0
    assert checkout["with"]["fetch-tags"] is True


def test_reviewer_cases_runs_its_steps_in_order_after_the_gate() -> None:
    """The gate runs first, with the secret and the PR base; every later step waits."""
    steps = job("reviewer-cases")["steps"]
    names = [s.get("name") for s in steps]
    assert [n for n in names if n in REVIEWER_STEPS] == list(REVIEWER_STEPS)
    gate = reviewer_step("Gate")
    assert (
        'python3 .github/scripts/reviewer_cases.py gate "${{ '
        'github.event.pull_request.base.sha }}"'
    ) in gate["run"]
    assert gate["env"]["ANTHROPIC_API_KEY"] == "${{ secrets.ANTHROPIC_API_KEY }}"
    for name in REVIEWER_STEPS[1:]:
        assert reviewer_step(name)["if"] == "steps.gate.outputs.run == 'true'"


def test_reviewer_cases_installs_the_pinned_cli() -> None:
    """The job pins the Claude Code version that has `--eval-dir`."""
    assert (
        f"npm install -g {CLAUDE_CODE}" in reviewer_step("Install Claude Code")["run"]
    )


def test_reviewer_cases_runs_the_set_with_a_cap_of_3_dollars() -> None:
    """The set runs from its own folder, with the upload hook off and JSON results.

    Each first run gets what is left of the job's $3, also when a PR to `dev`
    runs several cases one by one.
    """
    run = reviewer_step("Reviewer set")
    assert f"env -u CRAFT_GCS_BUCKET {REVIEWER_COMMAND}" in run["run"]
    assert BUDGET in run["run"]
    assert '--max-cost-usd "$left"' in run["run"]
    assert "--max-cost-usd 3" not in run["run"]
    assert "--json reviewer-results/" in run["run"]
    assert "--model" not in run["run"]
    assert run["env"]["ANTHROPIC_API_KEY"] == "${{ secrets.ANTHROPIC_API_KEY }}"
    assert run["env"]["CASES"] == "${{ steps.gate.outputs.cases }}"


def test_reviewer_cases_runs_only_the_changed_cases_on_a_pr_to_dev() -> None:
    """On a PR to `main` the whole set runs; on another PR, each case of `cases=`."""
    run = reviewer_step("Reviewer set")["run"]
    assert '"$GITHUB_BASE_REF" = main' in run
    assert '--case "$case"' in run


def test_reviewer_cases_runs_each_case_that_did_not_pass_once_more() -> None:
    """A case that missed, was blocked, or had an error gets one more run.

    `score --rerun` names those cases, so the step holds no status word and no
    `sed` of its own.
    """
    run = reviewer_step("Reviewer set")["run"]
    assert (
        'again=$(python3 .github/scripts/reviewer_cases.py score --expected "$CASES" '
        "--rerun reviewer-results/*.json)"
    ) in run
    assert (
        'eval_set --case "$case" --json "reviewer-results/second-$case.json" || break'
    ) in run
    assert "sed" not in run
    for word in ("missed", "blocked", "error"):
        assert word not in run


def test_reviewer_cases_second_run_spends_only_what_is_left() -> None:
    """Both passes run the one eval command, and each run gets only what is left.

    `budget` reads the results itself, so a job whose first runs wrote nothing
    still scores.
    """
    runs = "\n".join(s.get("run", "") for s in job("reviewer-cases")["steps"])
    assert runs.count(REVIEWER_COMMAND) == 1
    assert runs.count(BUDGET) == 1
    assert '--max-cost-usd "$left"' in runs
    assert "jq" not in runs


def test_reviewer_cases_prints_the_section_to_the_log_and_the_summary() -> None:
    """`score` prints the section, which the release thread reads from the log."""
    scored = reviewer_step("Score")
    assert (
        'python3 .github/scripts/reviewer_cases.py score --expected "$CASES" '
        "reviewer-results/*.json"
    ) in scored["run"]
    assert 'tee -a "$GITHUB_STEP_SUMMARY"' in scored["run"]
    assert scored["shell"] == "bash"
    assert scored["env"]["CASES"] == "${{ steps.gate.outputs.cases }}"


def test_reviewer_cases_is_not_a_required_check() -> None:
    """`Required CI checks` in `.claude/craft.md` stays `checks` (docs/adr/0015)."""
    config = (ROOT / ".claude" / "craft.md").read_text(encoding="utf-8")
    assert "| Required CI checks | `checks` |" in config


# CRAFT-305 criterion 4: every action and image is pinned.

WORKFLOWS = (CI, ROOT / ".github" / "workflows" / "release.yml")
EXACT_TAG = re.compile(r"@v\d+\.\d+\.\d+$")
IMAGE = "ubuntu-24.04"


def all_jobs() -> list[tuple[str, dict[str, Any]]]:
    """Return each job of both workflows, with its workflow file name."""
    return [
        (path.name, body)
        for path in WORKFLOWS
        for body in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].values()
    ]


def test_each_action_is_pinned_to_an_exact_tag() -> None:
    """A moving tag such as `@v5` can change what a job runs."""
    loose = [
        f"{name}: {step['uses']}"
        for name, body in all_jobs()
        for step in body["steps"]
        if "uses" in step and not EXACT_TAG.search(step["uses"])
    ]
    assert loose == []


def test_each_job_runs_on_a_pinned_image() -> None:
    """`ubuntu-24.04` pins the image, and with it the `python3` of the scripts."""
    images = {f"{name}: {body['runs-on']}" for name, body in all_jobs()}
    assert images == {f"{name}: {IMAGE}" for name, _ in all_jobs()}


# CRAFT-306 finding 3: `CLAUDE.md` names every job of `ci.yml`.


def test_claude_md_names_every_ci_job() -> None:
    """The jobs that the `ci.yml` row names as "the `<job>` job" are its jobs."""
    row = table_row(CLAUDE_MD.read_text(encoding="utf-8"), "`.github/workflows/ci.yml`")
    assert sorted(re.findall(r"the `([\w-]+)` job", row)) == sorted(workflow()["jobs"])
