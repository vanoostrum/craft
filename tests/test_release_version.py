# Copyright (C) 2026 Theo van Oostrum
"""A craft release version has one type: `Version` in the plugin's hooks.

The release scripts, `release_tag.py`, and the reprocess hook import it. The
audit keeps its own version helpers. The check reads the syntax tree of each
tracked script, so a name in a comment or a docstring does not count.
"""

import ast
from pathlib import Path

from tests.helpers import ROOT, git

HOME = "plugins/craft/hooks/versions.py"
# The audit counts releases its own way (Decision log #21 of CRAFT-313).
AUDIT = "plugins/craft/skills/audit/"
# The digits of a release version in a regex, as a tag pattern spells them.
VERSION_DIGITS = r"\d+\.\d+\.\d+"


def scripts() -> list[str]:
    """Return the tracked Python files of the plugin and the repo scripts."""
    found = git(ROOT, "ls-files", "--", "plugins/*.py", ".github/*.py", ".claude/*.py")
    return [path for path in found.splitlines() if not path.startswith(AUDIT)]


def tree(path: str) -> ast.Module:
    """Return the syntax tree of the file at `path` in the repo."""
    return ast.parse(Path(ROOT, path).read_text(encoding="utf-8"))


def test_the_check_reads_the_release_scripts() -> None:
    """The file list holds the scripts that the check is about."""
    assert {
        HOME,
        "plugins/craft/hooks/reprocess_transcripts.py",
        ".claude/skills/release/scripts/release_prep.py",
        ".github/scripts/release_tag.py",
    } <= set(scripts())


def test_one_version_class() -> None:
    """Only the plugin's `versions.py` defines a class `Version`."""
    homes = [
        path
        for path in scripts()
        for node in ast.walk(tree(path))
        if isinstance(node, ast.ClassDef) and node.name == "Version"
    ]
    assert homes == [HOME]


def test_no_release_tag_regex() -> None:
    """No script spells the digits of a release version in a regex."""
    spelled = [
        path
        for path in scripts()
        for node in ast.walk(tree(path))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and VERSION_DIGITS in node.value
    ]
    assert spelled == []
