# Copyright (C) 2026 Theo van Oostrum
"""The public-repo guards on the rule files: no email address and no project name."""

import re
from pathlib import Path

import pytest

from tests.skill_text import EMAIL, PROFILE_FILES, PROFILES, SHARED, SWIFT_IOS, text_of

PROJECT_NAMES = [
    "LibRag",
    "Craft Console",
    "craft-console",
    "NapTime",
    "Nap Time",
    "nap-time",
]


# Public repo guards.


def test_rule_files_hold_no_email_address() -> None:
    """The repo is public: no rule file holds an email address."""
    for path in (SHARED, *sorted(PROFILES.glob("*.md"))):
        assert not EMAIL.search(path.read_text(encoding="utf-8")), path


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_profile_names_no_project(path: Path) -> None:
    """The repo is public, and a profile holds for every project of its stack."""
    text = text_of(path)
    for name in PROJECT_NAMES:
        assert name not in text, name


def test_swift_ios_profile_names_no_nap() -> None:
    """The profile is generic: the whole words nap and naps do not occur."""
    assert re.search(r"\bnaps?\b", text_of(SWIFT_IOS), re.IGNORECASE) is None
