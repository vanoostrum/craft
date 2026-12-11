# Copyright (C) 2026 Theo van Oostrum
"""The reviewer set: its folder, the **Reviewer cases** section, and the case format.

`case_problems` is the case-format check. It runs
on every case folder of the set, and on a case folder in a temporary
directory, because the set starts empty.
"""

import re
from pathlib import Path

import pytest

from tests.skill_text import (
    REVIEWER_CASES,
    REVIEWER_EVALS,
    ROOT,
    VERIFY_SKILL,
    after,
    frontmatter,
    limit_problems,
    list_items,
    load_script,
    paragraph,
    section,
    subsection,
)

ALLOWED_TOOLS = ["Read", "Glob", "Grep", "Skill"]
FREE_GRADERS = {"tool_used", "regex"}
LOCAL_COMMAND = (
    "env -u CRAFT_GCS_BUCKET claude plugin eval plugins/craft --eval-dir "
    "reviewer-evals --trust-plugin --no-publish --ablation none --runs 1"
)
TABLE_HEADER = "| Case | Kind | Should catch | Source |"
CASE_ROW = re.compile(r"^\| `([^`]+)` \| (escape|clean) \| .+ \| .+ \|$", re.MULTILINE)


def reviewer_cases(text: str | None = None) -> str:
    """Return the **Reviewer cases** section of the `verify` skill."""
    return section(
        text or (ROOT / VERIFY_SKILL).read_text(encoding="utf-8"), "Reviewer cases"
    )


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


def case_problems(folder: Path, table: str) -> list[str]:
    """Return what breaks the case format in one case folder, or nothing."""
    graders = [frontmatter(path) for path in sorted(folder.glob("graders/*.md"))]
    problems = meta_problems(frontmatter(folder / "prompt.md"))
    problems += grader_problems(graders)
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


def test_the_reviewer_set_folder_has_a_readme_and_no_case() -> None:
    """The set starts empty; its README says what it is and links the section."""
    readme = (ROOT / REVIEWER_EVALS / "README.md").read_text(encoding="utf-8")
    assert "scores the build review, `craft:review`" in readme
    assert "../../../.claude/skills/verify/SKILL.md#reviewer-cases" in readme
    assert case_folders() == []


def test_local_results_are_ignored() -> None:
    """A local run writes `results/`, which git ignores."""
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "plugins/craft/reviewer-evals/results/" in ignored


# The **Reviewer cases** section of the `verify` skill.


def test_the_section_gives_the_case_format() -> None:
    """The case format: its files, its graders, and its front matter."""
    text = subsection(reviewer_cases(), "Case format")
    assert (
        "`runs: 1`, `allowed_tools: [Read, Glob, Grep, Skill]`, a `max_turns`, "
        "and a `timeout_seconds`"
    ) in text
    assert "the form of the smoke case `review-flags-metric-over-threshold`" in text
    assert "Its last message is the posted review: the review after the finding" in (
        text
    )
    assert "A finding that the check drops wrongly is a miss too." in text
    assert "one `tool_used` grader for `craft:review`, and `regex` graders" in text
    assert (
        "the posted verdict line starts with `FAIL`, and a numbered finding line "
        "that does not contain `— dropped:` names the case's place and label"
    ) in text
    assert "the posted verdict line is `PASS — 0 blocking, <m> non-blocking`" in text
    assert "The job passes no `--model`." in text


def test_the_section_names_the_app_evidence_of_a_case_pr() -> None:
    """A cloud build cannot run a case, so the job summary is its evidence."""
    assert (
        "The app evidence of a reviewer case PR is the `reviewer-cases` job summary "
        "on that PR."
    ) in reviewer_cases()


def test_the_section_lists_the_watched_paths_of_the_gate() -> None:
    """The section lists exactly the paths that the gate watches.

    The gate's `WATCHED` is the one list; the gate tests check each path. A
    path added to or dropped from only one of the two lists fails this test.
    """
    watched = list(load_script(REVIEWER_CASES).WATCHED)
    block = paragraph(after(reviewer_cases(), "Watched paths:"), "- ")
    assert [item.strip("`") for item in list_items(block)] == watched


def test_the_section_gives_the_local_command() -> None:
    """The command that runs the set on the owner's login."""
    assert LOCAL_COMMAND in subsection(reviewer_cases(), "Run a case locally")


def test_the_case_table_has_its_columns_and_no_rows() -> None:
    """The table lists one row per case, and the set starts empty."""
    text = subsection(reviewer_cases(), "Cases")
    assert TABLE_HEADER in text
    assert "|---|---|---|---|" in text
    assert table_cases(text) == []


# The case-format check.


def test_every_case_of_the_set_keeps_the_format() -> None:
    """Each case folder keeps the format, and has one row in the case table."""
    table = reviewer_cases()
    for folder in case_folders():
        assert case_problems(folder, table) == [], folder.name


def test_every_table_row_has_a_case_folder() -> None:
    """A row without a folder names a case that the set does not run."""
    folders = {p.name for p in case_folders()}
    assert set(table_cases(reviewer_cases())) <= folders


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
