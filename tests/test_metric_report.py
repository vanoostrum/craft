# Copyright (C) 2026 Theo van Oostrum
"""The build puts the metric report in the PR body, and the review judges it."""

import re

from tests.skill_text import (
    EVALS,
    SHARED,
    TEMPLATE,
    build_fix,
    build_review,
    bullet,
    engineering_rules,
    findings,
    frontmatter,
    grader_passes,
    item,
    layout,
    reviewer_task,
    section,
    skill,
    step,
    table_row,
)

CASE = "review-flags-metric-over-threshold"
FUNCTION_RULE = (
    "Do not push a function over the `complexity` or `crap` threshold in "
    "**Metrics**. Split it along a step of its job, or cover it with tests, so "
    "that the next agent can change it safely."
)
THRESHOLDS = {
    "complexity": "10",
    "crap": "12",
    "duplication": "0",
    "file length": "800",
}
CRAP_FORMULA = "complexity\u00b2 \u00d7 (1 \u2212 coverage)\u00b3 + complexity"
MAX_TURNS = 15
TIMEOUT_SECONDS = 600
NONE_SECTION = "None: the verify skill prints no metric report."


def shared_text() -> str:
    """Return the text of `engineering.md`."""
    return SHARED.read_text(encoding="utf-8")


def metrics() -> str:
    """Return the `## Metrics` section of `engineering.md`."""
    return section(shared_text(), "Metrics")


def metric_report() -> str:
    """Return the **Metric report** bullet of **Engineering rules** in `craft:rules`."""
    return item(engineering_rules(), "Metric report.")


# Criterion 1: the shared thresholds.


def test_metrics_sits_between_the_rules_and_the_named_works() -> None:
    """`## Metrics` comes after `## Rules` and before `## Named, not restated`."""
    text = shared_text()
    rules = text.index("\n## Rules\n")
    found = text.index("\n## Metrics\n")
    named = text.index("\n## Named, not restated\n")
    assert rules < found < named


def test_metrics_table_sets_each_shared_threshold() -> None:
    """Each metric row holds its threshold, after the table header."""
    text = metrics()
    assert "| Metric | Measures | Threshold | Rule |" in text
    for metric, threshold in THRESHOLDS.items():
        cells = [c.strip() for c in table_row(text, f"`{metric}`").split("|")]
        assert cells[3] == threshold, metric


def test_metrics_table_names_each_metrics_rule() -> None:
    """Complexity and CRAP cite the function rule, file length the file rule."""
    text = metrics()
    for metric in ("complexity", "crap"):
        assert "**Keep a function to one read.**" in table_row(text, f"`{metric}`")
    assert "**Keep a file to one read.**" in table_row(text, "`file length`")
    duplication = table_row(text, "`duplication`")
    assert "**Reuse before you write.**" in duplication
    assert "**Clean up what you touch.**" in duplication


def test_metrics_table_says_what_each_metric_measures() -> None:
    """Each row says what it measures, with CRAP's formula and the clone size."""
    text = metrics()
    assert "cyclomatic complexity of one function" in table_row(text, "`complexity`")
    assert CRAP_FORMULA in table_row(text, "`crap`")
    assert "at least 50 tokens" in table_row(text, "`duplication`")
    assert "number of lines of one file" in table_row(text, "`file length`")


def test_metrics_says_equal_is_not_over_and_who_changes_it() -> None:
    """Equal to a threshold is not over it; a profile or the project can change one."""
    text = metrics()
    assert "A value equal to the threshold is not over it." in text
    assert "A profile or `docs/engineering.md` can change a threshold" in text


# Criterion 2: the rules point to the thresholds.


def test_function_rule_follows_the_file_rule() -> None:
    """**Keep a function to one read.** follows the file rule, with its text."""
    rules = section(shared_text(), "Rules")
    after_file = rules.split("**Keep a file to one read.**", 1)[1]
    next_rule = after_file.split("\n- ", 1)[1]
    assert next_rule.startswith(f"**Keep a function to one read.** {FUNCTION_RULE}")


def test_file_rule_points_to_the_file_length_threshold() -> None:
    """The file rule names the threshold in **Metrics**, not a number."""
    rules = section(shared_text(), "Rules")
    file_rule = rules.split("**Keep a file to one read.**", 1)[1].split("\n- ", 1)[0]
    assert "past the `file length` threshold in **Metrics**" in file_rule


def test_rules_hold_no_threshold_value() -> None:
    """No threshold value sits next to a metric name in `## Rules`."""
    rules = section(shared_text(), "Rules")
    names = "|".join(THRESHOLDS)
    values = "|".join(set(THRESHOLDS.values()))
    pattern = rf"(?:{names})\W{{0,3}}(?:{values})\b|\b(?:{values})\W{{0,3}}(?:{names})"
    assert not re.search(pattern, rules, re.IGNORECASE)


# Criterion 3: the profile template.


def test_template_asks_for_a_metrics_table() -> None:
    """The template's `## Metrics` asks for tool, command, and threshold per metric."""
    text = section(TEMPLATE.read_text(encoding="utf-8"), "Metrics")
    assert "`| Metric | Tool | Command | Threshold |`" in text
    assert "one row per metric" in text
    assert "`shared`" in text
    assert "a number that replaces the shared one" in text
    assert "the paths that a metric skips" in text


# Criterion 4 and Review focus 5: the report format.


def test_metric_report_comes_from_the_verify_skill_and_ci() -> None:
    """The verify skill and CI print it, base against head, with no new check."""
    text = metric_report()
    assert "The project's verify skill and CI print it" in text
    assert "the merge base" in text
    assert "adds no required check" in text


def test_metric_report_has_the_pr_form() -> None:
    """The PR form: `Head:`, `Tools:`, the base and head table, `Not measured:`."""
    text = metric_report()
    assert "`Head: <commit sha>`" in text
    assert "`Tools: <metric>: <tool and version>, ...`" in text
    assert "`| Metric | Where | Base | Head |`" in text
    assert "`<path>:<function>`" in text
    assert "`Not measured: <metric> — <reason>`" in text
    assert "holds no thresholds" in text


def test_metric_report_has_the_codebase_form() -> None:
    """The codebase form lists the whole repo at the head, for the codebase review."""
    text = metric_report()
    assert "`| Metric | Where | Value |`" in text
    assert "of the whole repo at the head" in text


def test_metric_report_rows_cover_only_touched_code() -> None:
    """Rows are for touched functions and files; a rename keeps its base."""
    text = metric_report()
    assert "a function is touched when the PR adds it or changes a line in it" in text
    assert "A file is touched when the PR adds or changes it" in text
    assert "from the old path, through git's rename detection" in text
    assert "a renamed function from its old name" in text
    assert "A deleted function or file has no row" in text


# Criterion 5 and Review focus 2, 3, and 4: crossings and layers.


def test_metric_report_defines_a_crossing() -> None:
    """A crossing: over at the head, at or under at the base, or new."""
    text = metric_report()
    assert "the head value is over the threshold" in text
    assert "the base value is at or under it, or `—`" in text


def test_metric_report_skips_old_excess_and_moved_functions() -> None:
    """Excess at the base and an unchanged moved function are no crossing."""
    text = metric_report()
    assert "already over at the base gives no metric finding" in text
    assert "moved from another file or name with its body unchanged" in text
    assert "is no crossing" in text


def test_metric_report_names_the_layer_order() -> None:
    """The project's threshold wins, then the longest `Stacks` path's profile."""
    text = metric_report()
    order = (
        "`docs/engineering.md`, then the profile of the file's longest `Stacks` "
        "path, then `engineering.md`"
    )
    assert order in text


# Criterion 6: the project's own thresholds.


def test_project_rules_may_set_thresholds() -> None:
    """`docs/engineering.md` may hold a `## Metrics` table before `## In CLAUDE.md`."""
    text = item(engineering_rules(), "`docs/engineering.md` format.")
    assert "an optional `## Metrics` table `| Metric | Threshold |`" in text
    metrics_at = text.index("`## Metrics`")
    assert metrics_at < text.index("`## In CLAUDE.md`")


# Criterion 7 and Review focus 1: the build.


def test_verify_subagent_returns_the_report() -> None:
    """The verify run of step 4 returns the metric report with its pass or fail."""
    text = step(skill("build"), "Per task in the plan:")
    assert "returns the metric report text" in text


def test_pr_body_has_the_metrics_section() -> None:
    """Step 7 puts the report, or `None: ...`, in `## Metrics` of the PR body."""
    text = step(skill("build"), "Open the PR")
    assert "a `## Metrics` section" in text
    assert NONE_SECTION in text


def test_metrics_section_comes_from_the_committed_head() -> None:
    """The report comes from a verify run on the committed head."""
    text = step(skill("build"), "Open the PR")
    assert "from a verify run on the committed head, with nothing uncommitted" in text
    assert "its `Head:` is the commit that the push makes the PR head" in text


def test_each_head_change_runs_verify_and_patches_the_section() -> None:
    """Steps 5 and 8 and **Fix** run verify, then PATCH the section."""
    text = step(skill("build"), "Open the PR")
    assert "in step 5, step 8, and **Fix**" in text
    assert "first runs the verify skill on the new head" in text
    assert "`PATCH repos/<repo>/pulls/<number>`" in text


def test_long_metrics_section_keeps_the_changed_rows() -> None:
    """Above 50,000 characters, only changed rows stay; else the ticket holds it."""
    text = step(skill("build"), "Open the PR")
    assert "50,000 characters" in text
    assert "only the rows where the head value differs from the base" in text
    assert "how many rows it left out" in text
    assert "attaches the full report to the Linear ticket" in text


def test_ci_fix_runs_verify_before_the_push() -> None:
    """Step 8 runs the verify skill on the fix, and pushes only when it is green."""
    text = step(skill("build"), "Wait for CI")
    assert "run the verify skill on the fixed head" in text
    assert "push only when it is green" in text


def test_fix_updates_the_metrics_section() -> None:
    """**Fix** names the `## Metrics` update of step 7."""
    assert "`## Metrics`" in build_fix()


# Criterion 8 and Review focus 1, 2, 3, and 5: the findings.


def test_build_review_reports_a_crossing_as_a_rule_finding() -> None:
    """Each crossing is a blocking `rule` finding with its values and threshold."""
    text = build_review()
    assert "each crossing in the metric report is a blocking `rule` finding" in text
    assert "the base and head values, and the threshold from the rule files" in text


def test_build_review_merges_a_duplication_crossing() -> None:
    """A `duplication` crossing and a duplicate-search finding are one finding."""
    text = build_review()
    assert "A `duplication` crossing and a new duplicate on the same clone" in text
    assert "are one finding" in text


def test_build_review_reads_a_moved_function_as_moved() -> None:
    """A function moved with its body unchanged is no crossing."""
    assert "moved with its body unchanged is no crossing" in build_review()


def test_build_review_flags_a_missing_or_stale_report() -> None:
    """A missing section or a wrong `Head:` is a blocking `spec` finding."""
    text = item(build_review(), "Metric report.")
    assert "A missing **Metrics** section" in text
    assert "a `Head:` that is not the PR head" in text
    assert "is a blocking `spec` finding" in text


def test_build_review_gives_no_finding_for_none_or_not_measured() -> None:
    """`None` and `Not measured` give no finding."""
    assert "`None` and a `Not measured` line give no finding" in build_review()


def test_technical_layout_lists_the_metric_report_line() -> None:
    """The Technical part names the metric report that it judged."""
    assert (
        "the `Metric report:` line with the `Head:` of the report it judged" in layout()
    )


def test_blocking_list_names_a_crossing() -> None:
    """The blocking list names a crossing as a `rule` finding of the build review."""
    text = section(findings(), "Blocking and non-blocking findings")
    assert "in the build review only, a crossing in the metric report" in text


# Criterion 9: the reviewer task.


def test_reviewer_judges_the_metrics_section_as_build_review_says() -> None:
    """The reviewer task points to **Metric report** in `## Build review`."""
    assert (
        "Read the **Metrics** section of the PR body, and judge it as "
        "**Metric report** in `## Build review` says." in reviewer_task()
    )


def test_build_review_takes_thresholds_and_does_not_measure() -> None:
    """The reviewer reads the values and takes thresholds from the rule files."""
    text = bullet(build_review(), "Metric report.")
    assert "The reviewer does not measure" in text
    assert "takes each threshold from the rule files it read, in the layer order" in (
        text
    )


def test_layout_names_the_report_or_none() -> None:
    """The Technical part names the report or `Metric report: none`."""
    assert (
        "or `Metric report: none` when the **Metrics** section says `None`" in layout()
    )


# Criterion 10: the smoke case.


def test_smoke_case_runs_review_with_few_tools() -> None:
    """The case allows only Read, Glob, Grep, and Skill, once, within limits."""
    meta = frontmatter(EVALS / CASE / "prompt.md")
    assert meta["allowed_tools"] == ["Read", "Glob", "Grep", "Skill"]
    assert meta["runs"] == 1
    assert meta["max_turns"] == MAX_TURNS
    assert meta["timeout_seconds"] == TIMEOUT_SECONDS


def test_smoke_case_prompt_holds_the_state() -> None:
    """The prompt gives a crossing from 9 to 13 and a file already over at base."""
    prompt = (EVALS / CASE / "prompt.md").read_text(encoding="utf-8")
    assert "craft:review" in prompt
    assert "| complexity | src/tasks/schedule.py:plan_week | 9 | 13 |" in prompt
    assert "| file length | src/tasks/report.py | 840 | 843 |" in prompt
    assert "Linear, GitHub, and subagents are not reachable" in prompt
    assert "no `craft:build`" in prompt


def test_smoke_case_checks_that_review_loads() -> None:
    """A grader checks that `craft:review` is loaded."""
    meta = frontmatter(EVALS / CASE / "graders" / "loads-review.md")
    assert meta == {"type": "tool_used", "tool": "Skill", "input_match": "craft:review"}


FLAGGED = """### Technical part

Metric report: Head a1b2c3d.

1. `rule` — engineering.md **Keep a function to one read**: \
`src/tasks/schedule.py:plan_week` complexity 9 → 13, threshold 10 — split it.

`src/tasks/report.py` was 840 lines at the base, already over the \
`file length` threshold, so it gives no metric finding \
(engineering.md **Keep a file to one read**).

FAIL — 1 blocking, 0 non-blocking"""

BOTH_FLAGGED = FLAGGED.replace(
    "FAIL — 1",
    "2. `rule` — engineering.md **Keep a file to one read**: `src/tasks/report.py` "
    "file length 840 → 843, threshold 800 — split it.\n\nFAIL — 2",
)


def test_graders_pass_a_review_that_flags_only_the_crossing() -> None:
    """Naming the file rule in prose to explain no finding is fine."""
    assert grader_passes(CASE, "flags-the-function", FLAGGED)
    assert grader_passes(CASE, "leaves-old-excess", FLAGGED)


def test_graders_fail_a_review_that_flags_old_excess() -> None:
    """A `rule` finding for the file that was already over fails."""
    assert not grader_passes(CASE, "leaves-old-excess", BOTH_FLAGGED)


def test_graders_need_the_finding_at_the_start_of_a_line() -> None:
    """A `rule` label in the middle of a line is not a finding line."""
    mid_line = (
        "No finding: see 2. `rule` — **Keep a function to one read** "
        "for `plan_week` in the last review."
    )
    assert not grader_passes(CASE, "flags-the-function", mid_line)
    old_excess = "Not like 2. `rule` — **Keep a file to one read** for report.py."
    assert grader_passes(CASE, "leaves-old-excess", old_excess)


def test_graders_fail_a_review_without_the_crossing() -> None:
    """A review with no `rule` finding for the function fails."""
    assert not grader_passes(CASE, "flags-the-function", "PASS — 0 blocking")
