# Copyright (C) 2026 Theo van Oostrum
"""The walking skeleton: craft's own verify skill, app driver, and config."""

import json
import re
from pathlib import Path

import pytest

from tests.skill_text import (
    CI,
    CLAUDE_MD,
    CRAFT_CONFIG,
    EVALS,
    FRONTMATTER,
    LINEAR_TEAM,
    METRIC_REPORT,
    PLUGIN_JSON,
    README,
    ROOT,
    check_steps,
    frontmatter,
    in_order,
    limit_problems,
    load_script,
    numbered_step,
    readme_section,
    section,
    table_row,
)
from tests.transcripts import HOOKS_JSON

REPO_SKILLS = ROOT / ".claude" / "skills"
CASES = sorted(p.parent.name for p in EVALS.glob("*/prompt.md"))
# The smoke cases of `craft:review`, in PR scope and in codebase scope.
REVIEW_CASES = pytest.mark.parametrize(
    "case", ["review-flags-metric-over-threshold", "codebase-review-flags-excess"]
)
# The limits of a review smoke case: it reads a whole review step.
REVIEW_MAX_TURNS = 15
REVIEW_TIMEOUT_SECONDS = 600


def repo_skill(name: str) -> str:
    """Return the text of a project skill in `.claude/skills/`."""
    return (REPO_SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def test_project_verify_runs_the_checks_in_ci_order() -> None:
    """`project-verify` installs, then runs each `checks` command in the same order."""
    text = repo_skill("project-verify")
    commands = check_steps()
    assert commands[0] == "uv sync --frozen"
    assert in_order(text, [f"\n{command}\n" for command in commands])


def test_project_verify_names_the_step_that_failed() -> None:
    """A failed check is reported by name, not as a pass."""
    assert "name the step that failed" in repo_skill("project-verify")


def test_verify_runs_the_suite_without_uploads() -> None:
    """`verify` runs the agreed command with the upload hook off, and passes --case."""
    text = repo_skill("verify")
    assert "env -u CRAFT_GCS_BUCKET \\\n  claude plugin eval" in text
    assert (
        "claude plugin eval plugins/craft --trust-plugin --no-publish "
        "--ablation none --runs 1"
    ) in text
    assert "--case <glob>" in text
    assert "plugins/craft/evals/results/" in text


def test_verify_reads_the_scores_with_the_eval_scores_script() -> None:
    """**Evidence** runs `eval_scores.py`, with no inline program and no exit claim."""
    evidence = section(repo_skill("verify"), "Evidence")
    assert (
        "python3 .github/scripts/eval_scores.py "
        "plugins/craft/evals/results/<timestamp>/aggregate-result.json"
    ) in evidence
    assert "python3 -c" not in evidence
    assert "exits non-zero" not in evidence


def test_verify_maps_every_case_and_every_uncovered_hook() -> None:
    """The feature map names each smoke case, and lists the hooks no case covers."""
    feature_map = section(repo_skill("verify"), "Feature map")
    assert CASES
    for case in CASES:
        assert f"`{case}`" in feature_map
    hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]
    scripts = {
        Path(hook["command"].split('"')[-2]).name
        for entries in hooks.values()
        for entry in entries
        for hook in entry["hooks"]
    }
    uncovered = feature_map.split("Not covered", 1)[1]
    for script in scripts:
        assert f"`{script}`" in uncovered


def test_verify_says_how_to_try_a_step_by_hand() -> None:
    """A step can be tried by hand on the branch's plugin."""
    assert "claude --plugin-dir plugins/craft" in repo_skill("verify")


def test_verify_names_the_cli_version_of_ci() -> None:
    """The skill names the Claude Code version that CI pins."""
    ci = CI.read_text(encoding="utf-8")
    version = re.search(r"@anthropic-ai/claude-code@([\d.]+)", ci)
    assert version
    assert f"`{version.group(1)}`" in repo_skill("verify")


def test_each_smoke_case_has_a_prompt_and_a_grader_and_no_bash() -> None:
    """Each case has a prompt and a grader, and cannot reach Bash, Linear, or GitHub."""
    for case in CASES:
        prompt = EVALS / case / "prompt.md"
        meta = frontmatter(prompt)
        assert FRONTMATTER.sub("", prompt.read_text(encoding="utf-8")).strip()
        assert set(meta["allowed_tools"]) <= {"Read", "Glob", "Grep", "Skill"}
        graders = list((EVALS / case / "graders").glob("*.md"))
        assert graders, f"{case} has no grader"
        assert sum(frontmatter(g)["type"] == "llm" for g in graders) <= 1


def test_each_smoke_case_sets_its_budget() -> None:
    """Each smoke case runs once, with a limit on its turns and its time."""
    assert CASES
    for case in CASES:
        assert limit_problems(frontmatter(EVALS / case / "prompt.md")) == [], case


@REVIEW_CASES
def test_review_smoke_case_runs_with_few_tools(case: str) -> None:
    """A review case allows only Read, Glob, Grep, and Skill, within its limits."""
    meta = frontmatter(EVALS / case / "prompt.md")
    assert meta["allowed_tools"] == ["Read", "Glob", "Grep", "Skill"]
    assert meta["max_turns"] == REVIEW_MAX_TURNS
    assert meta["timeout_seconds"] == REVIEW_TIMEOUT_SECONDS


@REVIEW_CASES
def test_review_smoke_case_checks_that_review_loads(case: str) -> None:
    """A grader of a review case checks that `craft:review` is loaded."""
    meta = frontmatter(EVALS / case / "graders" / "loads-review.md")
    assert meta == {"type": "tool_used", "tool": "Skill", "input_match": "craft:review"}


def test_verify_states_the_cost_of_a_case() -> None:
    """**Run the suite** gives the cost of a case and says local runs have no cap."""
    run = section(repo_skill("verify"), "Run the suite")
    assert "Each case costs about $0.20." in run
    assert "Local runs have no cost cap." in run
    assert "The cap comes back with the job (`docs/adr/0014`)." in run
    assert "$0.10" not in run


def test_the_results_folder_is_ignored() -> None:
    """Eval results never show in `git status`."""
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "plugins/craft/evals/results/" in ignored


def test_the_plugin_version_is_semver() -> None:
    """`version` is `X.Y.Z`, so a release bump changes only `plugin.json`."""
    manifest = ROOT / PLUGIN_JSON
    version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version


def test_craft_config_has_the_final_values() -> None:
    """Craft's own config names its checks and skills."""
    config = CRAFT_CONFIG.read_text(encoding="utf-8")
    assert "| Required CI checks | `checks` |" in config
    assert "| Verify skill | `project-verify` |" in config
    assert "| App driver skill | `verify` |" in config


def test_claude_md_and_readme_point_to_the_skills() -> None:
    """`CLAUDE.md` and the README Development section name the two skills."""
    claude = CLAUDE_MD.read_text(encoding="utf-8")
    development = readme_section("Development")
    for name in ("project-verify", "verify"):
        assert f"`{name}`" in claude
        assert f"`{name}`" in development
    assert "uv run ruff" not in development


# CRAFT-108 criterion 10: the `Metric report` step of `project-verify`.


def test_project_verify_runs_the_metric_report_after_pytest() -> None:
    """The report is the last command, after `uv run pytest`."""
    text = repo_skill("project-verify")
    assert text.index("\nuv run pytest\n") < text.index(f"\n{METRIC_REPORT}\n")


def test_project_verify_names_the_report_scope() -> None:
    """The skill says what the report measures, and what it skips."""
    report = section(repo_skill("project-verify"), "Metric report")
    assert "tracked `*.py` files" in report
    assert "`crap` and `duplication` skip `tests/`" in report
    assert "Skill text" in report


def test_project_verify_never_fails_on_a_metric_value() -> None:
    """A value never fails the verify; only a crash of the script does."""
    report = section(repo_skill("project-verify"), "Metric report")
    assert "A value never fails the verify" in report


def test_project_verify_returns_the_report_text() -> None:
    """The **Report** section returns the report with the pass or fail."""
    report = section(repo_skill("project-verify"), "Report")
    assert "metric report" in report
    assert "with the pass or fail" in report


# CRAFT-306 finding 2: the README points to the facts instead of copying them.


def test_readme_terms_point_to_the_rules() -> None:
    """The `## Terms` section has no table, and names the rules skill."""
    terms = readme_section("Terms")
    assert [line for line in terms.splitlines() if line.startswith("|")] == []
    assert "`plugins/craft/skills/rules/SKILL.md`" in terms


def test_readme_leaves_the_states_to_the_script() -> None:
    """Item 6 names `STATES` in `linear_team.py`, and no state of its own."""
    item = numbered_step(
        README.read_text(encoding="utf-8"), "A Linear team and a Linear project."
    )
    assert "`STATES` in `plugins/craft/skills/setup/scripts/linear_team.py`" in item
    states = [name for name, _, _ in load_script(LINEAR_TEAM).STATES]
    assert [name for name in states if re.search(rf"\b{name}\b", item)] == []


# CRAFT-306 finding 3: the `CLAUDE.md` project map names the scripts and skills.


def test_claude_md_maps_the_scripts_and_skills() -> None:
    """The rows name each CI script, each repo skill, and jscpd."""
    claude = CLAUDE_MD.read_text(encoding="utf-8")
    scripts = ROOT / ".github" / "scripts"
    files = sorted(p.name for p in scripts.glob("*.py") if p.name != "__init__.py")
    named = re.findall(r"`(\w+\.py)`", table_row(claude, "`.github/scripts/`"))
    assert sorted(set(named)) == files
    what = table_row(claude, "`.claude/skills/`").split(" | ", 1)[1]
    folders = sorted(p.name for p in REPO_SKILLS.iterdir() if p.is_dir())
    assert sorted(re.findall(r"`([\w-]+)`", what)) == folders
    assert "jscpd" in table_row(claude, "`package.json`")
