# Copyright (C) 2026 Theo van Oostrum
"""Fail a test that reads skill wording.

`install` adds an audit hook that watches each `open` of a `.md` file under the
repo's skill folders. When a test reads one, the hook raises `WordingReadError`
at the read. A script under test may read skill text, and so may the tests that
the guard exempts. `tests/conftest.py` installs the guard for every run.
"""

import ast
import os
import sys
from collections.abc import Callable
from fnmatch import fnmatch
from pathlib import Path
from types import FrameType
from typing import Any

# The folders whose `.md` files no test reads, relative to the repo root.
SKILL_FOLDERS = ("plugins/craft/skills/", ".claude/skills/")
# The folders of the code under test: a read from one of them is a script read.
SCRIPT_FOLDERS = ("plugins/", ".github/scripts/", ".claude/skills/*/scripts/")
# The readers that may read skill text: the audit's tests, and the tests below.
EXEMPT = (
    "tests/test_audit*.py",
    "tests/audit_fixtures.py",
    "tests/test_engineering_rules.py",
    "tests/test_models.py",
)
# The only tests of the exempt files that do not test the audit.
EXEMPT_TESTS = {
    "tests/test_engineering_rules.py": {
        "test_rule_files_hold_no_email_address",
        "test_profile_names_no_project",
        "test_swift_ios_profile_names_no_nap",
    },
    "tests/test_models.py": {
        "test_every_step_is_in_the_table",
        "test_step_header_matches_the_table",
    },
}
GUARD = "tests/wording_guard.py"


class WordingReadError(Exception):
    """A test read a `.md` file in a skill folder."""


def install(root: Path) -> None:
    """Fail each test that reads skill wording in the repo at `root`."""
    top = os.path.realpath(root)

    def relative(path: str) -> str | None:
        """Return `path` relative to the repo, or None when it is outside."""
        full = os.path.realpath(path)
        if not full.startswith(top + os.sep):
            return None
        return Path(os.path.relpath(full, top)).as_posix()

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event != "open" or not isinstance(args[0], str | bytes | os.PathLike):
            return
        path = os.fsdecode(args[0])
        if not path.endswith(".md"):
            return
        name = relative(path)
        if name is None or not name.startswith(SKILL_FOLDERS):
            return
        reader = _reader(sys._getframe(1), relative)  # noqa: SLF001 - the stack of the read.
        if reader is not None and not any(fnmatch(reader, e) for e in EXEMPT):
            message = f"{reader} reads skill wording from {name}"
            raise WordingReadError(message)

    sys.addaudithook(hook)


def _reader(
    frame: FrameType | None, relative: Callable[[str], str | None]
) -> str | None:
    """Return the test file that reads, or None when a script reads.

    The innermost repo frame outside `.venv/` and the guard decides who reads.
    The reader is the innermost `tests/test_*.py` frame, or the innermost
    `tests/` file when there is none.
    """
    first: str | None = None
    while frame is not None:
        name = relative(frame.f_code.co_filename)
        frame = frame.f_back
        if name is None or name.startswith(".venv/") or name == GUARD:
            continue
        if first is None:
            if any(fnmatch(name, f"{folder}*") for folder in SCRIPT_FOLDERS):
                return None
            if not name.startswith("tests/"):
                continue
            first = name
        if fnmatch(name, "tests/test_*.py"):
            return name
    return first


def check_exempt_files(root: Path) -> None:
    """Fail when an exempt file holds a test other than those it may hold."""
    extra = []
    for file, allowed in EXEMPT_TESTS.items():
        path = root / file
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        tests = (
            node.name
            for node in tree.body
            if isinstance(node, ast.FunctionDef | ast.ClassDef)
            and node.name.startswith(("test", "Test"))
        )
        extra += [f"{file}::{name}" for name in tests if name not in allowed]
    assert not extra, f"exempt files hold other tests: {', '.join(extra)}"
