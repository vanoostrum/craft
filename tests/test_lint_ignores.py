# Copyright (C) 2026 Theo van Oostrum
"""Each `# noqa` in the release and CI scripts gives its reason.

`docs/engineering.md` **Fix the lint, do not ignore it.** says that a needed
ignore covers one line and gives its reason, as `# noqa: <codes> - <reason>`.
"""

import re

import pytest

from tests.skill_text import ROOT

SCRIPTS = [
    ".claude/skills/project-verify/scripts/metric_report.py",
    ".claude/skills/release/scripts/release_prep.py",
    ".claude/skills/release/scripts/release_metrics.py",
    ".github/scripts/ci_helpers.py",
    ".github/scripts/eval_scores.py",
    ".github/scripts/evals_gate.py",
    ".github/scripts/release_tag.py",
    ".github/scripts/reviewer_cases.py",
    ".github/scripts/reviewer_section.py",
]
NOQA = re.compile(r"# noqa\b(?P<rest>.*)$")
WITH_REASON = re.compile(r": [A-Z]+\d+(?:, ?[A-Z]+\d+)* - \S")


@pytest.mark.parametrize("script", SCRIPTS)
def test_each_noqa_gives_its_reason(script: str) -> None:
    """A `# noqa` without ` - <reason>` after its codes fails, with its line."""
    lines = (ROOT / script).read_text(encoding="utf-8").splitlines()
    bare = [
        f"{script}:{number}"
        for number, line in enumerate(lines, start=1)
        if (match := NOQA.search(line)) and not WITH_REASON.match(match["rest"])
    ]
    assert bare == []
