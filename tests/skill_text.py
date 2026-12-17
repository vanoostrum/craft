# Copyright (C) 2026 Theo van Oostrum
"""Helpers that read skill text, for the tests that `tests/wording_guard.py` exempts.

Only the audit's tests, the public-repo guards, and the `model:` header checks
use them.
"""

import re
from pathlib import Path

from tests.helpers import (
    AUDIT,
    AUDIT_SCRIPTS,
    GLOSSARY,
    RULES,
    SKILLS,
    load_script,
    table_row,
)

SHARED = RULES / "engineering.md"
PROFILES = RULES / "profiles"
# The stack profiles; a file whose name starts with `_` is a template.
PROFILE_FILES = sorted(p for p in PROFILES.glob("*.md") if not p.name.startswith("_"))
SWIFT_IOS = PROFILES / "swift-ios.md"
MODELS = RULES / "models.md"
# An email address, which no rule file holds: the repo is public.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def review_rubric() -> str:
    """Return the text of the audit's Review rubric."""
    return (AUDIT / "rubrics" / "review.md").read_text(encoding="utf-8")


def unjudged() -> tuple[str, ...]:
    """Return `UNJUDGED` of the audit's `patterns.py`: the values with no trend."""
    script = load_script(AUDIT_SCRIPTS / "patterns.py")
    return tuple(str(name) for name in script.UNJUDGED)


def skill(name: str) -> str:
    """Return the text of a skill's `SKILL.md`."""
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def models() -> str:
    """Return the text of `rules/models.md`."""
    return MODELS.read_text(encoding="utf-8")


def audit_step(name: str) -> str:
    """Return the numbered step of `craft:audit` whose bold name is `name`.

    Pass the name without its dot. The step ends at the next numbered step.
    """
    return numbered_step(skill("audit"), f"{name}.")


def glossary_row(term: str) -> str:
    """Return the row of `term` in `GLOSSARY.md`."""
    return table_row(GLOSSARY.read_text(encoding="utf-8"), term)


def text_of(path: Path) -> str:
    """Return the text of a profile file."""
    return path.read_text(encoding="utf-8")


def item(text: str, name: str) -> str:
    """Return the numbered item or bullet whose bold name is `name`.

    It ends at the next numbered item or bullet that starts with a bold name, at
    any indent, or at the next `## ` section. Use it for an indented item, or for
    a part with no bold sub-items.
    """
    rest = text.split(f"**{name}**", 1)[1].split("\n## ", 1)[0]
    end = re.search(r"\n\s*(?:\d+\.|-) \*\*", rest)
    return rest[: end.start()] if end else rest


def subsection(text: str, heading: str) -> str:
    """Return the body of the `### <heading>` subsection of `text`."""
    rest = text.split(f"### {heading}\n", 1)[1]
    end = re.search(r"\n#{2,3} ", rest)
    return rest[: end.start()] if end else rest


def numbered_step(text: str, name: str) -> str:
    """Return the top-level numbered step whose bold name is `name`.

    It ends at the next numbered line that is not indented, or at the next `## `
    section, so it holds the step's bold sub-items.
    """
    rest = text.split(f"**{name}**", 1)[1].split("\n## ", 1)[0]
    end = re.search(r"\n\d+\. ", rest)
    return rest[: end.start()] if end else rest


def in_order(text: str, parts: tuple[str, ...] | list[str]) -> bool:
    """Return whether each part is in `text`, in this order."""
    positions = [text.find(part) for part in parts]
    return -1 not in positions and positions == sorted(positions)
