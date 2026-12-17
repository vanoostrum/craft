# Copyright (C) 2026 Theo van Oostrum
"""The guard fails a test that reads skill wording (CRAFT-332).

Each case plants a small repo in `tmp_path`, with the real guard installed for
it, and runs pytest there in a subprocess.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from tests.helpers import ROOT, write_files
from tests.wording_guard import WordingReadError, check_exempt_files

GUARD = ROOT / "tests" / "wording_guard.py"
SKILL = "plugins/craft/skills/build/SKILL.md"
CONFTEST = f"""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("wording_guard", {str(GUARD)!r})
guard = importlib.util.module_from_spec(spec)
sys.modules["wording_guard"] = guard
spec.loader.exec_module(guard)
guard.install(Path(__file__).resolve().parents[1])
"""
# A helper in `tests/` that reads a file, as the `tests/skill_text.py` helpers do.
HELPER = """
def read(path):
    with open(path, encoding="utf-8") as file:
        return file.read()
"""
READ_IN_BODY = f"""
from pathlib import Path

def test_reads():
    (Path(__file__).resolve().parents[1] / {SKILL!r}).read_text()
"""
READ_AT_IMPORT = f"""
from pathlib import Path

TEXT = (Path(__file__).resolve().parents[1] / {SKILL!r}).read_text()

def test_nothing():
    pass
"""
READ_RELATIVE = f"""
def test_reads():
    open({SKILL!r}).read()
"""
READ_THROUGH_HELPER = f"""
from pathlib import Path

from helper import read

def test_reads():
    read(Path(__file__).resolve().parents[1] / {SKILL!r})
"""
READ_THROUGH_VENV = f"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".venv" / "lib"))

from reader import read

def test_reads():
    read(ROOT / {SKILL!r})
"""
READ_IN_FIXTURE = (
    CONFTEST
    + f"""
import pytest

@pytest.fixture
def text():
    return (Path(__file__).resolve().parents[1] / {SKILL!r}).read_text()
"""
)
USE_FIXTURE = """
def test_uses(text):
    pass
"""
READ_THROUGH_SCRIPT = f"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_script_reads():
    path = ROOT / "plugins/craft/skills/build/scripts/reader.py"
    spec = importlib.util.spec_from_file_location("reader", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    script.read(ROOT / {SKILL!r})
"""
READ_IN_TMP_PATH = f"""
def test_reads_a_fake_skill(tmp_path):
    fake = tmp_path / {SKILL!r}
    fake.parent.mkdir(parents=True)
    fake.write_text("fake")
    assert fake.read_text() == "fake"
"""
MODELS_WITH_EXTRA = """
def test_every_step_is_in_the_table():
    pass

def test_step_header_matches_the_table():
    pass

def test_extra():
    pass
"""
CHECK_EXEMPT = """
from pathlib import Path

import wording_guard

def test_check():
    wording_guard.check_exempt_files(Path(__file__).resolve().parents[1])
"""


def run_planted(tmp_path: Path, files: dict[str, str]) -> tuple[int, str]:
    """Run pytest in a planted repo with the guard, and return its code and output."""
    root = tmp_path / "repo"
    planted = {
        "pytest.ini": "[pytest]\n",
        "tests/conftest.py": CONFTEST,
        SKILL: "# Build\n",
        **files,
    }
    write_files(root, planted)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


def charged(file: str) -> str:
    """Return the start of the guard's error for a read that `file` makes."""
    return f"WordingReadError: {file} reads skill wording from {SKILL}"


@pytest.mark.parametrize(
    "text", [READ_IN_BODY, READ_AT_IMPORT], ids=["in its body", "at import time"]
)
def test_a_test_that_reads_skill_wording_fails(tmp_path: Path, text: str) -> None:
    """A test that reads a skill fails, and the output names it and the path."""
    code, output = run_planted(tmp_path, {"tests/test_reads.py": text})
    assert code != 0
    assert charged("tests/test_reads.py") in output


def test_a_relative_read_fails(tmp_path: Path) -> None:
    """A read by a path relative to the current folder fails."""
    code, output = run_planted(tmp_path, {"tests/test_reads.py": READ_RELATIVE})
    assert code != 0
    assert charged("tests/test_reads.py") in output


def test_a_read_through_a_helper_is_charged_to_the_test(tmp_path: Path) -> None:
    """A read through a `tests/` helper fails and names the test, not the helper."""
    files = {"tests/helper.py": HELPER, "tests/test_reads.py": READ_THROUGH_HELPER}
    code, output = run_planted(tmp_path, files)
    assert code != 0
    assert charged("tests/test_reads.py") in output
    assert "tests/helper.py reads" not in output


def test_a_read_through_the_venv_is_charged_to_the_test(tmp_path: Path) -> None:
    """A frame in `.venv/` never counts as a repo frame."""
    files = {".venv/lib/reader.py": HELPER, "tests/test_reads.py": READ_THROUGH_VENV}
    code, output = run_planted(tmp_path, files)
    assert code != 0
    assert charged("tests/test_reads.py") in output


def test_an_audit_test_may_read_through_a_helper(tmp_path: Path) -> None:
    """An exempt test that reads through the same helper passes."""
    files = {
        "tests/helper.py": HELPER,
        "tests/test_audit_reads.py": READ_THROUGH_HELPER,
    }
    code, output = run_planted(tmp_path, files)
    assert code == 0, output


def test_a_fixture_read_names_the_conftest(tmp_path: Path) -> None:
    """A `conftest.py` fixture that reads a skill fails the run."""
    files = {"tests/conftest.py": READ_IN_FIXTURE, "tests/test_uses.py": USE_FIXTURE}
    code, output = run_planted(tmp_path, files)
    assert code != 0
    assert charged("tests/conftest.py") in output


def test_a_script_under_test_may_read_skill_text(tmp_path: Path) -> None:
    """A script that a test loads in-process may read a skill."""
    files = {
        "plugins/craft/skills/build/scripts/reader.py": HELPER,
        "tests/test_script.py": READ_THROUGH_SCRIPT,
    }
    code, output = run_planted(tmp_path, files)
    assert code == 0, output


def test_a_fake_skill_outside_the_repo_may_be_read(tmp_path: Path) -> None:
    """The guard matches the repo root, not a path that ends like a skill."""
    code, output = run_planted(tmp_path, {"tests/test_tmp.py": READ_IN_TMP_PATH})
    assert code == 0, output


def test_an_extra_test_in_an_exempt_file_fails(tmp_path: Path) -> None:
    """The exempt-file check names a test that the exempt file may not hold."""
    files = {
        "tests/test_models.py": MODELS_WITH_EXTRA,
        "tests/test_check.py": CHECK_EXEMPT,
    }
    code, output = run_planted(tmp_path, files)
    assert code != 0
    assert "tests/test_models.py::test_extra" in output


def test_the_exempt_files_hold_only_their_tests() -> None:
    """The repo's exempt files hold only the public-repo guards and model checks."""
    check_exempt_files(ROOT)


def test_the_guard_is_on_in_this_run() -> None:
    """The repo's `conftest.py` installs the guard, also for a subset run."""
    with pytest.raises(WordingReadError):
        (ROOT / SKILL).read_text(encoding="utf-8")
