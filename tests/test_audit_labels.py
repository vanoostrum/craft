# Copyright (C) 2026 Theo van Oostrum
"""`labels.py` scores the Finding labels and Blocking outcomes measures.

The script runs as a command, as the audit runs it. The reviews are made up,
in the layout of `## Build review` in `findings.md`, and so is the Findings
log, in the entry format of `docs/adr/0020`.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.audit_fixtures import comments_file, findings_log_file
from tests.helpers import AUDIT_SCRIPTS, FOOTER, load_script, run_python
from tests.skill_text import audit_step, review_rubric, subsection, unjudged

SCRIPT = AUDIT_SCRIPTS / "labels.py"
LABELS = (
    "spec",
    "rule",
    "lens",
    "rule candidate (project)",
    "rule candidate (stack)",
    "rule candidate (shared)",
    "pre-existing",
)
OUTCOMES = ("Fixed", "Dropped", "Kept", "Still open")
LENS = "`lens` — Shotgun Surgery: `a.py` and `b.py` change together — why"
SPEC = "`spec` — the usage text names no example — why"
LESSON = "`lesson` (stack) — **One router per file**: one sentence — from 1"
PRE_EXISTING = "`pre-existing` — `old.py:9` crashes on an empty list — why — CRAFT-1"
RULE = "`rule` — `engineering.md` **Reuse before you write**: `a.py:3` — why"
CANDIDATE = (
    "`rule candidate` (stack python-fastapi) — **One router per file**: "
    "one sentence — from 1"
)
PR = "https://github.com/vanoostrum/craft/pull/7"
OTHER_PR = "https://github.com/vanoostrum/craft/pull/8"
# The one-line **Non-blocking** of a posted review since CRAFT-323.
LOGGED = "**Non-blocking:** Findings log #1, #2"
NONE_LOGGED = "**Non-blocking:** none"


def entry(n: int, label: str, what: str, source: str = PR) -> str:
    """Return a Findings log entry line, in the format of `docs/adr/0020`."""
    return f"- #{n} · 2026-12-18 · {source} · open · {label} · {what} — why · fix none"


def review(  # noqa: PLR0913 - each list is one part of the review layout.
    verdict: str,
    *,
    earlier: list[str] | None = None,
    blocking: list[str] | None = None,
    non_blocking: list[str] | None = None,
    gone: list[str] | None = None,
    heading: str = "**X**",
    logged: str | None = None,
    not_logged: list[str] | None = None,
) -> str:
    """Return a build review comment in the layout of `findings.md`.

    With `logged`, the review is posted as since CRAFT-323: that one line
    replaces the **Non-blocking** list, and a **Not logged** list follows it
    when `not_logged` is given.
    """

    def head(name: str) -> str:
        return f"### {name}" if heading == "#" else heading.replace("X", name)

    def numbered(found: list[str] | None, start: int = 1) -> str:
        if found is None or len(found) == 0:
            return "None."
        return "\n".join(f"{start + i}. {line}" for i, line in enumerate(found))

    parts = ["### Functional part\n\nAll criteria met.", "### Technical part\n\nOk."]
    if earlier is not None:
        parts.append(f"{head('Earlier blocking findings')}\n\n{numbered(earlier)}")
    parts.append(f"{head('Blocking')}\n\n{numbered(blocking)}")
    start = len(blocking or []) + 1
    if logged is None:
        parts.append(f"{head('Non-blocking')}\n\n{numbered(non_blocking, start)}")
    else:
        parts.append(logged)
    if not_logged is not None:
        parts.append(f"**Not logged**\n\n{numbered(not_logged, start)}")
    if gone is not None:
        lines = "\n".join(f"- {line}" for line in gone)
        parts.append(f"{head('Gone')}\n\n{lines}")
    parts += [f"{head('Files read')}\n\n- `a.py`, in full", verdict]
    return "\n\n".join(parts) + FOOTER


def run(
    tmp_path: Path, command: str, *bodies: str, log: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Run `labels.py <command>` on comments with these bodies; return its JSON.

    `labels` also gets a Findings log with the lines `log`, and the PR's URL.
    """
    args = [command, str(comments_file(tmp_path, *bodies))]
    if command == "labels":
        args += [str(findings_log_file(tmp_path, *log)), PR]
    done = run_python(SCRIPT, *args, check=True)
    return json.loads(done.stdout)


def labels(tmp_path: Path, *bodies: str, log: tuple[str, ...] = ()) -> dict[str, Any]:
    """Return the Finding labels values of a PR."""
    return run(tmp_path, "labels", *bodies, log=log)["values"]


def outcomes(tmp_path: Path, *bodies: str) -> dict[str, Any]:
    """Return the Blocking outcomes values of a PR."""
    return run(tmp_path, "outcomes", *bodies)["values"]


def counts(names: tuple[str, ...], **found: int) -> dict[str, int]:
    """Return a value per name: 0, or the count given by its key."""
    keys = {
        name.replace(" ", "_").replace("-", "_").replace("(", "").replace(")", ""): name
        for name in names
    }
    values = dict.fromkeys(names, 0)
    for key, count in found.items():
        values[keys[key]] = count
    return values


def label_counts(**found: int) -> dict[str, int]:
    """Return the seven Finding labels values, 0 unless given."""
    return counts(LABELS, **found)


def outcome_counts(**found: int) -> dict[str, int]:
    """Return the four Blocking outcomes values, 0 unless given."""
    return counts(OUTCOMES, **found)


PASSED = "PASS — 0 blocking, {} non-blocking"
FOLLOW_UP_PASSED = "PASS — 0 blocking, {} non-blocking (follow-up review)"
FAIL = "FAIL — {} blocking, {} non-blocking"
FOLLOW_UP_FAIL = "FAIL — {} blocking, {} non-blocking (follow-up review)"


# Criterion 7, Review focus 1: a copied finding counts once.


def test_a_finding_copied_over_three_reviews_counts_once(tmp_path: Path) -> None:
    """A `lens` and a `spec` finding copied forward count from the latest review."""
    found = [LENS, SPEC]
    bodies = (
        review(FAIL.format(1, 2), blocking=[RULE], non_blocking=found),
        review(
            FOLLOW_UP_FAIL.format(1, 2),
            earlier=[RULE.replace("`rule`", "`rule` `still open`")],
            blocking=[RULE],
            non_blocking=found,
        ),
        review(
            FOLLOW_UP_PASSED.format(2),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
            non_blocking=found,
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(spec=1, rule=1, lens=1)


def test_a_full_review_pass_counts_its_non_blocking_findings(tmp_path: Path) -> None:
    """A PR that passed at once: each label of the latest review, once."""
    body = review(PASSED.format(3), non_blocking=[LENS, SPEC, LESSON])
    out = labels(tmp_path, body)
    assert out == label_counts(spec=1, lens=1, rule_candidate_stack=1)


def test_each_lesson_kind_counts_as_its_rule_candidate_kind(tmp_path: Path) -> None:
    """CRAFT-345 criterion 2: a craft 2 `lesson` is a `rule candidate`."""
    lessons = [
        LESSON.replace("(stack)", "(project)"),
        LESSON,
        LESSON.replace("(stack)", "(shared)"),
        LESSON.replace("(stack)", "(shared)"),
    ]
    out = labels(tmp_path, review(PASSED.format(4), non_blocking=lessons))
    assert out == label_counts(
        rule_candidate_project=1, rule_candidate_stack=1, rule_candidate_shared=2
    )


# CRAFT-127: the label `pre-existing`.


def test_a_pre_existing_finding_counts_as_pre_existing(tmp_path: Path) -> None:
    """A `pre-existing` line of the latest review, with its ticket at the end."""
    body = review(PASSED.format(2), non_blocking=[PRE_EXISTING, LENS])
    assert labels(tmp_path, body) == label_counts(pre_existing=1, lens=1)


def test_a_copied_pre_existing_finding_counts_once(tmp_path: Path) -> None:
    """A follow-up review copies it forward; only the latest review counts."""
    bodies = (
        review(FAIL.format(1, 1), blocking=[RULE], non_blocking=[PRE_EXISTING]),
        review(
            FOLLOW_UP_PASSED.format(1),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
            non_blocking=[PRE_EXISTING],
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(rule=1, pre_existing=1)


# CRAFT-345: the non-blocking findings and rule candidates in the Findings log.


def test_the_findings_log_entries_of_the_pr_count(tmp_path: Path) -> None:
    """Criterion 1: each entry whose source is the PR, by its label and kind."""
    log = (
        entry(1, "lens", "**Duplicated Code**: `a.py` copies `b.py`"),
        entry(2, "spec", "the usage text names no example"),
        entry(3, "pre-existing", "`old.py:9` crashes on an empty list"),
        entry(4, "rule candidate", "(stack python-fastapi) **One router**: a sentence"),
        entry(5, "rule candidate", "(project) **One home**: a sentence — from 2"),
        entry(6, "rule candidate", "(shared) **Name the reason**: a sentence"),
    )
    body = review(PASSED.format(6), logged=LOGGED)
    assert labels(tmp_path, body, log=log) == label_counts(
        spec=1,
        lens=1,
        pre_existing=1,
        rule_candidate_project=1,
        rule_candidate_stack=1,
        rule_candidate_shared=1,
    )


def test_entries_of_another_source_do_not_count(tmp_path: Path) -> None:
    """Criterion 1: an entry of another PR, or of a codebase review."""
    log = (
        entry(1, "lens", "**Long Method**: `a.py`", source=OTHER_PR),
        entry(
            2, "lens", "**Long Method**: `b.py`", source="Codebase review: 2026-12-08"
        ),
        "Not an entry line.",
        entry(3, "lens", "**Long Method**: `c.py`"),
    )
    body = review(PASSED.format(1), logged=LOGGED)
    assert labels(tmp_path, body, log=log) == label_counts(lens=1)


def test_an_entry_with_the_link_that_linear_adds_counts(tmp_path: Path) -> None:
    """Linear stores a URL as a link to itself, and `* ` bullets."""
    linked = entry(1, "lens", "**Long Method**: `a.py`").replace(
        f"· {PR} ·", f"· [{PR}]({PR}) ·"
    )
    body = review(PASSED.format(1), logged=LOGGED)
    out = labels(tmp_path, body, log=("* " + linked.removeprefix("- "),))
    assert out == label_counts(lens=1)


def test_an_entry_of_any_status_counts(tmp_path: Path) -> None:
    """A later sweep marks an entry fixed or dropped: the build still let it through."""
    log = (
        entry(1, "lens", "**Long Method**: `a.py`").replace("· open ·", "· fixed ·"),
        entry(2, "spec", "no example").replace("· open ·", "· dropped ·"),
    )
    body = review(PASSED.format(0), logged=NONE_LOGGED)
    assert labels(tmp_path, body, log=log) == label_counts(spec=1, lens=1)


def test_the_not_logged_list_of_the_latest_review_counts(tmp_path: Path) -> None:
    """Criterion 1: findings that the review could not log, with their kind."""
    not_logged = [
        f"{LENS} — not logged: Linear refused",
        f"{CANDIDATE} — not logged: Linear refused",
    ]
    body = review(PASSED.format(3), logged=LOGGED, not_logged=not_logged)
    log = (entry(1, "spec", "no example"),)
    out = labels(tmp_path, body, log=log)
    assert out == label_counts(spec=1, lens=1, rule_candidate_stack=1)


def test_a_not_logged_list_of_an_earlier_review_does_not_count(tmp_path: Path) -> None:
    """The next review logs it first, so it is in the log by then."""
    bodies = (
        review(
            FAIL.format(1, 1), blocking=[RULE], logged=NONE_LOGGED, not_logged=[LENS]
        ),
        review(
            FOLLOW_UP_PASSED.format(1),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
            logged=LOGGED,
        ),
    )
    log = (entry(1, "lens", "**Shotgun Surgery**: `a.py` and `b.py`"),)
    assert labels(tmp_path, *bodies, log=log) == label_counts(rule=1, lens=1)


def test_blocking_findings_still_count_from_the_posted_review(tmp_path: Path) -> None:
    """Criterion 1: a review since CRAFT-323 still lists its blocking findings."""
    bodies = (
        review(FAIL.format(1, 1), blocking=[RULE], logged=LOGGED),
        review(
            FOLLOW_UP_FAIL.format(1, 1),
            earlier=[RULE.replace("`rule`", "`rule` `still open`")],
            blocking=[RULE],
            logged=LOGGED,
        ),
    )
    log = (entry(1, "lens", "**Long Method**: `a.py`"),)
    assert labels(tmp_path, *bodies, log=log) == label_counts(rule=1, lens=1)


def test_a_review_before_craft_323_ignores_the_log(tmp_path: Path) -> None:
    """Criterion 4: its own **Non-blocking** list counts, not a backfilled entry."""
    body = review(PASSED.format(2), non_blocking=[LENS, LESSON])
    log = (
        entry(1, "lens", "**Shotgun Surgery**: `a.py` and `b.py`"),
        entry(2, "rule candidate", "(stack) **One router per file**: one sentence"),
    )
    out = labels(tmp_path, body, log=log)
    assert out == label_counts(lens=1, rule_candidate_stack=1)


# Criterion 7, Review focus 2: a `gone` finding counts nowhere.


def test_a_gone_finding_counts_nowhere(tmp_path: Path) -> None:
    """A `lens` finding marked `gone`, and a lesson dropped by the owner."""
    bodies = (
        review(PASSED.format(2), non_blocking=[LENS, LESSON]),
        review(
            FOLLOW_UP_PASSED.format(0),
            gone=[
                "`lens` 1, <link> — the fix removed `b.py`",
                "`lesson` (stack) 2, <link> — dropped by the owner",
            ],
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts()
    assert outcomes(tmp_path, *bodies) == outcome_counts()


# Criterion 7, the Paths rows.


def test_still_open_then_fixed_counts_once(tmp_path: Path) -> None:
    """A blocking `rule` finding: still open in review 2, fixed in review 3."""
    bodies = (
        review(FAIL.format(1, 0), blocking=[RULE]),
        review(
            FOLLOW_UP_FAIL.format(1, 0),
            earlier=[RULE.replace("`rule`", "`rule` `still open`")],
            blocking=[RULE],
        ),
        review(
            FOLLOW_UP_PASSED.format(0),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(rule=1)
    assert outcomes(tmp_path, *bodies) == outcome_counts(Fixed=1, Still_open=1)


@pytest.mark.parametrize(
    ("outcome", "value"), [("fixed", "Fixed"), ("dropped", "Dropped")]
)
def test_a_fixed_or_dropped_line_counts_its_label(
    tmp_path: Path, outcome: str, value: str
) -> None:
    """Paths rows 1 and 2: one label count, at the outcome line."""
    bodies = (
        review(FAIL.format(1, 0), blocking=[SPEC]),
        review(
            FOLLOW_UP_PASSED.format(0),
            earlier=[SPEC.replace("`spec`", f"`spec` `{outcome}`")],
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(spec=1)
    assert outcomes(tmp_path, *bodies) == outcome_counts(**{value: 1})


def test_a_kept_line_counts_no_label_until_it_is_fixed(tmp_path: Path) -> None:
    """Paths row 3: kept, listed again in **Blocking**, then fixed."""
    bodies = (
        review(FAIL.format(1, 0), blocking=[RULE]),
        review(
            FOLLOW_UP_FAIL.format(1, 0),
            earlier=[RULE.replace("`rule`", "`rule` `kept`")],
            blocking=[RULE],
        ),
        review(
            FOLLOW_UP_PASSED.format(0),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
        ),
    )
    assert labels(tmp_path, *bodies[:2]) == label_counts(rule=1)
    assert labels(tmp_path, *bodies) == label_counts(rule=1)
    assert outcomes(tmp_path, *bodies) == outcome_counts(Fixed=1, Kept=1)


def test_still_open_twice_counts_twice(tmp_path: Path) -> None:
    """Decision 8: each outcome line is one failed fix."""
    still = RULE.replace("`rule`", "`rule` `still open`")
    bodies = (
        review(FAIL.format(1, 0), blocking=[RULE]),
        review(FOLLOW_UP_FAIL.format(1, 0), earlier=[still], blocking=[RULE]),
        review(FOLLOW_UP_FAIL.format(1, 0), earlier=[still], blocking=[RULE]),
    )
    assert outcomes(tmp_path, *bodies) == outcome_counts(Still_open=2)


def test_a_pr_without_a_pass_counts_the_latest_blocking_list(
    tmp_path: Path,
) -> None:
    """Paths row 5: the PR merged without a PASS; one count from **Blocking**."""
    still = RULE.replace("`rule`", "`rule` `still open`")
    bodies = (
        review(FAIL.format(1, 1), blocking=[RULE], non_blocking=[LENS]),
        review(
            FOLLOW_UP_FAIL.format(1, 1),
            earlier=[still],
            blocking=[RULE],
            non_blocking=[LENS],
        ),
    )
    out = run(tmp_path, "labels", *bodies)
    assert out["status"] == "no PASS"
    assert out["values"] == label_counts(rule=1, lens=1)


def test_a_full_review_pass_has_no_outcomes(tmp_path: Path) -> None:
    """A PR that passed in its full review gets 0 for each outcome."""
    out = run(tmp_path, "outcomes", review(PASSED.format(1), non_blocking=[LENS]))
    assert out == {"status": "PASS", "values": outcome_counts()}


# Criterion 7, Decision 19: both heading forms, and "None.".


def test_heading_lines_with_hashes_count_too(tmp_path: Path) -> None:
    """`### Blocking` reads as `**Blocking**`, for every list."""
    bodies = (
        review(FAIL.format(1, 1), blocking=[RULE], non_blocking=[LENS], heading="#"),
        review(
            FOLLOW_UP_PASSED.format(1),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
            non_blocking=[LENS],
            heading="#",
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(rule=1, lens=1)
    assert outcomes(tmp_path, *bodies) == outcome_counts(Fixed=1)


@pytest.mark.parametrize("heading", ["**X:**", "**X.**", "**X**:", "### X:"])
def test_bold_headings_with_a_colon_or_a_full_stop_count_too(
    tmp_path: Path, heading: str
) -> None:
    """`**Blocking:**` and `**Earlier blocking findings.**` name their lists."""
    bodies = (
        review(FAIL.format(1, 1), blocking=[RULE], heading=heading),
        review(
            FOLLOW_UP_PASSED.format(1),
            earlier=[RULE.replace("`rule`", "`rule` `fixed`")],
            non_blocking=[LENS],
            heading=heading,
        ),
    )
    assert labels(tmp_path, *bodies) == label_counts(rule=1, lens=1)
    assert outcomes(tmp_path, *bodies) == outcome_counts(Fixed=1)


def test_a_list_that_says_none_is_empty(tmp_path: Path) -> None:
    """**Blocking** and **Non-blocking** with "None."."""
    out = run(tmp_path, "labels", review(PASSED.format(0)))
    assert out == {"status": "PASS", "values": label_counts()}


def test_findings_outside_the_lists_do_not_count(tmp_path: Path) -> None:
    """A numbered line in the Functional part is not a finding of a list."""
    body = review(PASSED.format(0)).replace(
        "All criteria met.", f"1. {LENS}\n2. {SPEC}"
    )
    assert labels(tmp_path, body) == label_counts()


# Criterion 7: no verdict line.


@pytest.mark.parametrize(
    ("command", "names"), [("labels", LABELS), ("outcomes", OUTCOMES)]
)
def test_no_verdict_line_is_no_data(
    tmp_path: Path, command: str, names: tuple[str, ...]
) -> None:
    """Such as a review from before craft 2.9.0, with a bare PASS."""
    body = review("PASS", non_blocking=[LENS])
    out = run(tmp_path, command, body, "Looks good.")
    assert out == {"status": "no data", "values": dict.fromkeys(names)}


@pytest.mark.parametrize(
    "args",
    [("counts",), ("labels",), ("labels", "log.md"), ("outcomes", "log.md", PR)],
)
def test_a_wrong_command_prints_the_usage(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    """`labels` takes the comments, the Findings log, and the PR's URL.

    `outcomes` takes only the comments.
    """
    comments = str(comments_file(tmp_path))
    done = run_python(SCRIPT, args[0], comments, *args[1:])
    assert done.returncode == 2  # noqa: PLR2004 - the usage exit code.
    assert "Usage:" in done.stderr


def finding_labels_item() -> str:
    """Return the **Finding labels** item of the Review rubric."""
    return subsection(review_rubric(), "Finding labels")


def test_the_unjudged_value_does_not_read_higher_as_worse() -> None:
    """The rubric names each value of `patterns.py` `UNJUDGED` as not worse."""
    for name in unjudged():
        value = name.removeprefix("Finding labels: ")
        assert (
            f"Each value but {value} reads higher as worse: every finding is a "
            "problem that the build let through, and every rule candidate is a "
            "missing rule. Pre-existing counts bugs that were in the code before "
            "the PR, and does not judge the build."
        ) in finding_labels_item()


def test_the_audit_gives_no_data_for_pre_existing_before_version_4() -> None:
    """Audit step 8 **Measures**."""
    assert (
        "For a ticket whose earliest review ran on a craft version with a "
        "`Rubric version:` below 4, found the same way, set the `pre-existing` "
        "value of `labels` to `null`: its reviews had no such label."
    ) in audit_step("Measures")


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
