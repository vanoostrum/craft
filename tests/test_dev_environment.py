# Copyright (C) 2026 Theo van Oostrum
"""The walking skeleton: the smoke cases, craft's config, and the project map."""

import json
import re

import pytest

from tests.helpers import (
    CLAUDE_MD,
    CRAFT_CONFIG,
    EVALS,
    FRONTMATTER,
    PLUGIN_JSON,
    ROOT,
    frontmatter,
    limit_problems,
    table_row,
)

REPO_SKILLS = ROOT / ".claude" / "skills"
CASES = sorted(p.parent.name for p in EVALS.glob("*/prompt.md"))
# The smoke cases of `craft:review`, in PR scope and in codebase scope.
REVIEW_CASES = pytest.mark.parametrize(
    "case", ["review-flags-metric-over-threshold", "codebase-review-flags-excess"]
)
# The limits of a review smoke case: it reads a whole review step.
REVIEW_MAX_TURNS = 15
REVIEW_TIMEOUT_SECONDS = 600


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
