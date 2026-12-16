# Copyright (C) 2026 Theo van Oostrum
"""CRAFT-127: a build review files a pre-existing bug as a cleanup ticket.

The label `pre-existing` in `findings.md`, the filing step in `craft:review`,
the copy forward, the merge gate, the fix, the merge, the done report, the
audit, the glossary, ADR 0012, and the reviewer case format.
"""

from tests.skill_text import (
    AUDIT_SCRIPTS,
    adr,
    audit_step,
    build_review,
    findings,
    glossary_row,
    item,
    load_script,
    numbered_step,
    review_rubric,
    reviewer_task,
    section,
    skill,
    subsection,
    table_row,
    unjudged,
)


def pre_existing_bullet() -> str:
    """Return the `pre-existing` bullet of `## Build review` in `findings.md`."""
    return item(build_review(), "`pre-existing`.")


# Criterion 1: the label in `findings.md`.


def test_the_labels_table_has_a_pre_existing_row() -> None:
    """Decision 4: always non-blocking."""
    row = table_row(subsection(build_review(), "Labels"), "`pre-existing`")
    assert (
        "A bug or security issue in code that the PR does not change or reach, and "
        "that is at the merge base too. One finding per bug."
    ) in row
    assert "| Always non-blocking. |" in row


def test_the_functional_part_gives_the_label() -> None:
    """Decision 5: it belongs to the Functional part."""
    assert (
        "Its findings have the label `spec`, or `pre-existing` for a bug in code "
        "that the PR did not introduce."
    ) in build_review()


def test_the_bullet_defines_a_pre_existing_finding() -> None:
    """Decision 2: not changed, not reached, at the merge base too."""
    assert (
        "A bug or a security issue that a user or a later step hits on a normal "
        "path, whose every place is in code that the PR does not change, that the "
        "PR's change does not call or reach, and that is in the code at the merge "
        "base too."
    ) in pre_existing_bullet()


def test_a_bug_that_the_pr_reaches_is_a_spec_finding() -> None:
    """Review focus 3: old code that the new code calls blocks the PR."""
    assert (
        "A bug that the PR makes worse, or that the PR's change calls or reaches, is "
        "a `spec` finding against the PR, blocking as **Blocking** says."
    ) in pre_existing_bullet()


def test_only_bugs_and_security_issues_are_pre_existing() -> None:
    """Decision 3: a rule break or a lens problem in old code gives no finding."""
    assert (
        "Only bugs and security issues: a rule break or a `lens` problem in code "
        "that the PR did not change gives no finding."
    ) in pre_existing_bullet()


def test_a_named_security_issue_in_old_code_is_pre_existing() -> None:
    """Decision 6: the PR did not break the rule."""
    assert (
        "A security issue in such code is a `pre-existing` finding also when a "
        "written rule names it, such as **No secrets in the code**: the PR did not "
        "break the rule."
    ) in pre_existing_bullet()


def test_one_finding_per_bug() -> None:
    """Decision 5: one finding names every place of the bug."""
    assert (
        "It is one finding per bug, and names every place of that bug."
        in pre_existing_bullet()
    )


def test_a_pre_existing_finding_never_changes_the_verdict() -> None:
    """Decision 4: in **Non-blocking**, counted in `<m>`."""
    assert (
        "It is always non-blocking: it is in **Non-blocking** and counts in the "
        "verdict line, so it never changes PASS or FAIL."
    ) in pre_existing_bullet()


def test_an_unasked_fix_is_outside_the_scope() -> None:
    """Decision 18: **Blocking** keeps "a change outside the scope"."""
    assert (
        "A fix of it that the owner did not ask for is a change outside the scope."
        in pre_existing_bullet()
    )
    assert "- a change outside the scope;" in findings()


def test_blocking_bugs_are_in_code_that_the_pr_changes_or_reaches() -> None:
    """The **Blocking** list: a bug the PR did not introduce does not block."""
    text = section(findings(), "Blocking and non-blocking findings")
    for part in (
        (
            "- a bug that a user or a later step hits on a normal path, in code that "
            "the PR adds or changes, or that its change reaches;"
        ),
        (
            "- a security issue in code that the PR adds or changes, or that its "
            "change reaches;"
        ),
    ):
        assert part in text, part


def test_a_finding_that_fits_two_labels_takes_the_first() -> None:
    """The two-label order, and old code is never `rule` or `spec`."""
    text = subsection(build_review(), "Labels")
    assert (
        "A finding that fits two labels takes the first of `rule`, `spec`, `lens`, "
        "`pre-existing`: it is one finding, not two. A bug in code that the PR did "
        "not change or reach is `pre-existing`, never `rule` or `spec`."
    ) in text


def test_the_rule_bullet_sends_old_security_issues_to_pre_existing() -> None:
    """The `rule` bullet on security issues."""
    assert (
        "A security issue in code that the PR adds or changes, or that its change "
        "reaches, is a `rule` finding when a written rule names it, such as **No "
        "secrets in the code**, and a blocking `spec` finding otherwise. In other "
        "code it is a `pre-existing` finding."
    ) in build_review()


# Criterion 2: the reviewer task.


def test_the_reviewer_task_defines_pre_existing() -> None:
    """Decision 2: the task points to the bullet, which shows the merge base."""
    assert (
        "Write each `pre-existing` finding as the `pre-existing` bullet of "
        "`## Build review` says." in reviewer_task()
    )
    assert "The finding shows the bug at the merge base." in pre_existing_bullet()


def test_the_reviewer_task_blocks_only_on_bugs_the_pr_adds_or_reaches() -> None:
    """The blocking sentence of the task points to `findings.md`."""
    assert (
        "Report every finding at once, blocking or non-blocking, as `findings.md` says."
        in reviewer_task()
    )


# Criteria 4 to 7: the filing step.


# Criterion 8: the follow-up review.


# Criterion 9: the merge gate.


# Criterion 10: the fix and the merge.


# Criterion 11: the done report.


def test_the_done_report_lists_pre_existing_findings() -> None:
    """Decision 14."""
    assert (
        "- each `pre-existing` finding of each ticket's latest build review, one "
        "line each with its ticket and a link to the review, without the `gone` "
        "findings and the findings in **Dropped**;"
    ) in numbered_step(skill("next"), "Done report.")


# Criterion 12: the rubric and the audit step.


def finding_labels_item() -> str:
    """Return the **Finding labels** item of the Review rubric."""
    return subsection(review_rubric(), "Finding labels")


def test_the_unjudged_value_does_not_read_higher_as_worse() -> None:
    """The rubric names each value of `patterns.py` `UNJUDGED` as not worse."""
    for name in unjudged():
        value = name.removeprefix("Finding labels: ")
        assert (
            f"Each value but {value} reads higher as worse: every finding is a "
            "problem that the build let through, and every lesson is a missing "
            "rule. Pre-existing counts bugs that were in the code before the PR, "
            "and does not judge the build."
        ) in finding_labels_item()


def test_the_audit_gives_no_data_for_pre_existing_before_version_4() -> None:
    """Audit step 8 **Measures**."""
    assert (
        "For a ticket whose earliest review ran on a craft version with a "
        "`Rubric version:` below 4, found the same way, set the `pre-existing` "
        "value of `labels` to `null`: its reviews had no such label."
    ) in audit_step("Measures")


# Criterion 13: the glossary, ADR 0012, and the reviewer case format.


def test_the_glossary_functional_part_names_pre_existing() -> None:
    """Domain docs: **Functional part**."""
    assert (
        "Its findings have the label `spec`, or `pre-existing` for a bug in code "
        "that the PR did not introduce."
    ) in glossary_row("Functional part")


def test_adr_0012_has_a_pre_existing_bullet() -> None:
    """Domain docs: the fifth label bullet."""
    assert (
        "- `pre-existing`: a bug or security issue in code that the PR did not "
        "change or reach. Non-blocking. The build review files it as a cleanup "
        "ticket, so it is not the PR's fault and is not lost."
    ) in adr("0012")


# One source for the labels: `labels.py` and the Review rubric.


def script_labels() -> tuple[str, ...]:
    """Return `LABELS` of `labels.py`."""
    labels = load_script(AUDIT_SCRIPTS / "labels.py").LABELS
    return tuple(str(label) for label in labels)


def test_the_score_line_names_each_label_of_labels_py() -> None:
    """The `Score:` line lists `LABELS` in order, and nothing else."""
    names = ", ".join(script_labels()[:-1])
    last = script_labels()[-1]
    assert (
        "prints seven values, each the number of the PR's build review findings "
        f"with that label: {names}, and {last}."
    ) in finding_labels_item()


def test_the_aggregate_line_names_each_label_of_labels_py() -> None:
    """The `Aggregate:` line has one mean per label of `LABELS`, in order."""
    means = ", ".join(f"{label} mean" for label in script_labels())
    assert f"\nAggregate: {means}\n" in finding_labels_item()
