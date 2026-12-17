# Copyright (C) 2026 Theo van Oostrum
"""The reviewer set: its folder and the case format.

`case_problems` is the case-format check: the front matter, the free graders,
and one row in a case table. It runs on case folders in a temporary directory,
because the set starts empty. Each case folder of the set keeps the front matter
and the graders.
"""

import re
from pathlib import Path

import pytest

from tests.helpers import (
    REVIEWER_CASES,
    REVIEWER_EVALS,
    ROOT,
    frontmatter,
    limit_problems,
    load_script,
)

ALLOWED_TOOLS = ["Read", "Glob", "Grep", "Skill"]
FREE_GRADERS = {"tool_used", "regex"}
CASE_ROW = re.compile(r"^\| `([^`]+)` \| (escape|clean) \| .+ \| .+ \|$", re.MULTILINE)


def table_cases(text: str) -> list[str]:
    """Return the case names of the rows of the case table in `text`."""
    return [name for name, _ in CASE_ROW.findall(text)]


def case_folders() -> list[Path]:
    """Return the case folders of the set, as the job's script finds them."""
    names = load_script(REVIEWER_CASES).case_folders(ROOT)
    return [ROOT / REVIEWER_EVALS / name for name in names]


def meta_problems(meta: dict[str, object]) -> list[str]:
    """Return what breaks the front matter of a case's `prompt.md`."""
    problems = limit_problems(meta)
    if meta.get("allowed_tools") != ALLOWED_TOOLS:
        problems.append("allowed_tools is not [Read, Glob, Grep, Skill]")
    return problems


def grader_problems(graders: list[dict[str, object]]) -> list[str]:
    """Return what breaks the graders of a case: free graders, one for the skill."""
    types = [g.get("type") for g in graders]
    problems = (
        [] if set(types) <= FREE_GRADERS else ["a grader is not tool_used or regex"]
    )
    tools = [g for g in graders if g.get("type") == "tool_used"]
    if [g.get("input_match") for g in tools] != ["craft:review"]:
        problems.append("not exactly one tool_used grader, for craft:review")
    return problems


def folder_problems(folder: Path) -> list[str]:
    """Return what breaks the front matter and graders of one case folder."""
    graders = [frontmatter(path) for path in sorted(folder.glob("graders/*.md"))]
    return meta_problems(frontmatter(folder / "prompt.md")) + grader_problems(graders)


def case_problems(folder: Path, table: str) -> list[str]:
    """Return what breaks the case format in one case folder, or nothing."""
    problems = folder_problems(folder)
    if table_cases(table).count(folder.name) != 1:
        problems.append("not exactly one row in the case table")
    return problems


def write_case(folder: Path, meta: str, graders: dict[str, str]) -> None:
    """Write a case folder with `prompt.md` front matter `meta` and `graders`."""
    (folder / "graders").mkdir(parents=True)
    (folder / "prompt.md").write_text(f"---\n{meta}---\nRun craft:review.\n")
    for name, text in graders.items():
        (folder / "graders" / f"{name}.md").write_text(text, encoding="utf-8")


GOOD_META = (
    "max_turns: 20\ntimeout_seconds: 900\n"
    "allowed_tools: [Read, Glob, Grep, Skill]\nruns: 1\n"
)
LOADS_REVIEW = '---\ntype: tool_used\ntool: Skill\ninput_match: "craft:review"\n---\n'
REGEX = "---\ntype: regex\ntarget: last_message\n---\n(?:^|\\n)FAIL\n"
LLM = "---\ntype: llm\n---\nDid it fail?\n"
ROW = "| `escape-x` | escape | `rule` **Reuse before you write.** | CRAFT-900 |\n"


# The folder of the set.


def test_local_results_are_ignored() -> None:
    """A local run writes `results/`, which git ignores."""
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "plugins/craft/reviewer-evals/results/" in ignored


# The case-format check.


def test_every_case_of_the_set_keeps_the_format() -> None:
    """Each case folder of the set has the front matter and the free graders."""
    for folder in case_folders():
        assert folder_problems(folder) == [], folder.name


def test_the_check_passes_a_case_in_the_format(tmp_path: Path) -> None:
    """A case with the front matter, free graders, and a row passes."""
    folder = tmp_path / "escape-x"
    write_case(folder, GOOD_META, {"loads-review": LOADS_REVIEW, "names": REGEX})
    assert case_problems(folder, ROW) == []


@pytest.mark.parametrize(
    ("meta", "graders", "table", "problem"),
    [
        (
            GOOD_META.replace("runs: 1", "runs: 3"),
            {"loads-review": LOADS_REVIEW},
            ROW,
            "runs is not 1",
        ),
        (
            GOOD_META.replace(", Skill]", ", Skill, Bash]"),
            {"loads-review": LOADS_REVIEW},
            ROW,
            "allowed_tools is not [Read, Glob, Grep, Skill]",
        ),
        (
            GOOD_META.replace("max_turns: 20\n", ""),
            {"loads-review": LOADS_REVIEW},
            ROW,
            "no max_turns",
        ),
        (
            GOOD_META.replace("timeout_seconds: 900\n", ""),
            {"loads-review": LOADS_REVIEW},
            ROW,
            "no timeout_seconds",
        ),
        (
            GOOD_META.replace("max_turns: 20", "max_turns: 0"),
            {"loads-review": LOADS_REVIEW},
            ROW,
            "max_turns is not a positive integer",
        ),
        (
            GOOD_META,
            {"loads-review": LOADS_REVIEW, "judge": LLM},
            ROW,
            "a grader is not tool_used or regex",
        ),
        (
            GOOD_META,
            {"names": REGEX},
            ROW,
            "not exactly one tool_used grader, for craft:review",
        ),
        (
            GOOD_META,
            {
                "loads-review": LOADS_REVIEW,
                "loads-build": LOADS_REVIEW.replace("craft:review", "craft:build"),
            },
            ROW,
            "not exactly one tool_used grader, for craft:review",
        ),
        (
            GOOD_META,
            {"loads-review": LOADS_REVIEW},
            "",
            "not exactly one row in the case table",
        ),
    ],
)
def test_the_check_names_each_break_of_the_format(
    tmp_path: Path, meta: str, graders: dict[str, str], table: str, problem: str
) -> None:
    """Each break of the format gives its own problem."""
    folder = tmp_path / "escape-x"
    write_case(folder, meta, graders)
    assert problem in case_problems(folder, table)
