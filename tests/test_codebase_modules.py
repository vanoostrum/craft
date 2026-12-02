# Copyright (C) 2026 Theo van Oostrum
"""`codebase_modules.py` prints the modules of a repo for the codebase review.

Each test runs the script as a subprocess in a small git repo in `tmp_path`,
as `## Codebase scope` in `craft:review` runs it.
"""

import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from tests.skill_text import SKILLS, git

SCRIPT = SKILLS / "review" / "scripts" / "codebase_modules.py"
# The line limit of one module, from Decision 5 of CRAFT-119.
LIMIT = 8000
# The lines of the `.claude/craft.md` that `repo` writes.
CONFIG_LINES = 3


def repo(tmp_path: Path, files: Mapping[str, str | bytes], stacks: str | None) -> Path:
    """Return a git repo with `files` tracked, and `Stacks` in `.claude/craft.md`."""
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    if stacks is not None:
        files = {
            **files,
            ".claude/craft.md": f"| Key | Value |\n|---|---|\n| Stacks | {stacks} |\n",
        }
    for name, content in files.items():
        file = path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            file.write_bytes(content)
        else:
            file.write_text(content, encoding="utf-8")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "files")
    return path


def lines(n: int) -> str:
    """Return a text of `n` lines."""
    return "x\n" * n


def run(path: Path, *args: str) -> str:
    """Run the script in `path` and return what it prints."""
    done = subprocess.run(  # noqa: S603 - runs the script under test.
        [sys.executable, str(SCRIPT), *args],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout


def modules(path: Path) -> dict[str, tuple[str, int, int]]:
    """Return each printed module with its profile, file count, and line count."""
    found = {}
    for line in run(path).splitlines():
        name, profile, files, count = line.split("\t")
        assert name not in found, f"{name} printed twice"
        found[name] = (profile, int(files.split()[0]), int(count.split()[0]))
    return found


def module_files(path: Path) -> dict[str, list[str]]:
    """Return the files of each module, as `--files` prints them."""
    found: dict[str, list[str]] = {}
    current = ""
    for line in run(path, "--files").splitlines():
        if line.startswith("  "):
            found[current].append(line.strip())
        else:
            current = line.split("\t")[0]
            found[current] = []
    return found


def test_root_files_are_a_module_without_a_profile(tmp_path: Path) -> None:
    """Review focus 1: with `Stacks` `none`, root files are `/ (files)`, no profile."""
    path = repo(
        tmp_path,
        {
            "pyproject.toml": lines(3),
            "src/app.py": lines(5),
            "tests/test_app.py": lines(2),
        },
        "none",
    )
    assert modules(path) == {
        "/ (files)": ("none", 1, 3),
        ".claude/": ("none", 1, CONFIG_LINES),
        "src/": ("none", 1, 5),
        "tests/": ("none", 1, 2),
    }


def test_missing_stacks_key_reads_as_none(tmp_path: Path) -> None:
    """Criterion 5: no `.claude/craft.md` gives every module the profile `none`."""
    path = repo(tmp_path, {"README.md": lines(1), "src/app.py": lines(4)}, None)
    assert modules(path) == {
        "/ (files)": ("none", 1, 1),
        "src/": ("none", 1, 4),
    }


def test_root_stack_gives_root_modules_its_profile(tmp_path: Path) -> None:
    """Criterion 5: when `Stacks` names `/`, a module under `/` has its profile."""
    path = repo(
        tmp_path,
        {"pyproject.toml": lines(2), "src/app.py": lines(4)},
        "`/` → `python-fastapi`",
    )
    assert modules(path) == {
        "/ (files)": ("python-fastapi", 1, 2),
        ".claude/": ("python-fastapi", 1, CONFIG_LINES),
        "src/": ("python-fastapi", 1, 4),
    }


def test_a_padded_stacks_row_is_read(tmp_path: Path) -> None:
    """Criterion 5: a `Stacks` row with padded cells, as Prettier writes it, counts."""
    path = repo(tmp_path, {"src/app.ts": lines(2)}, None)
    (path / ".claude").mkdir()
    (path / ".claude" / "craft.md").write_text(
        "| Key                | Value                      |\n"
        "| ------------------ | -------------------------- |\n"
        "| Stacks             | `/` → `nextjs`             |\n",
        encoding="utf-8",
    )
    assert modules(path)["src/"] == ("nextjs", 1, 2)


def test_folder_stack_leaves_the_rest_without_a_profile(tmp_path: Path) -> None:
    """Review focus 2: `web/` follows `nextjs`; `api/` and root files have none."""
    path = repo(
        tmp_path,
        {
            "README.md": lines(1),
            "api/main.py": lines(6),
            "web/package.json": lines(2),
            "web/app/page.tsx": lines(7),
            "web/lib/data.ts": lines(3),
        },
        "`web/` → `nextjs`",
    )
    assert modules(path) == {
        "/ (files)": ("none", 1, 1),
        ".claude/": ("none", 1, CONFIG_LINES),
        "api/": ("none", 1, 6),
        "web/ (files)": ("nextjs", 1, 2),
        "web/app/": ("nextjs", 1, 7),
        "web/lib/": ("nextjs", 1, 3),
    }


def test_a_file_follows_its_longest_stacks_path(tmp_path: Path) -> None:
    """Criterion 4: with nested `Stacks` paths, a file follows its longest path."""
    path = repo(
        tmp_path,
        {
            "apps/api/main.py": lines(2),
            "apps/web/app/page.tsx": lines(3),
            "apps/web/next.config.ts": lines(1),
            "apps/tools/run.py": lines(4),
        },
        "`/` → `python-fastapi`, `apps/web/` → `nextjs`",
    )
    assert module_files(path) == {
        ".claude/": [".claude/craft.md"],
        "apps/": ["apps/api/main.py", "apps/tools/run.py"],
        "apps/web/ (files)": ["apps/web/next.config.ts"],
        "apps/web/app/": ["apps/web/app/page.tsx"],
    }
    assert modules(path)["apps/"] == ("python-fastapi", 2, 6)
    assert modules(path)["apps/web/app/"] == ("nextjs", 1, 3)


def test_a_large_module_splits_one_level_down(tmp_path: Path) -> None:
    """Criterion 6: a module over the limit splits into its folders and own files."""
    path = repo(
        tmp_path,
        {
            "src/cli.py": lines(LIMIT // 2),
            "src/core/model.py": lines(LIMIT // 2),
            "src/web/routes.py": lines(10),
            "docs/guide.md": lines(LIMIT),
        },
        "none",
    )
    found = modules(path)
    assert "src/" not in found
    assert found["src/ (files)"] == ("none", 1, LIMIT // 2)
    assert found["src/core/"] == ("none", 1, LIMIT // 2)
    assert found["src/web/"] == ("none", 1, 10)
    assert found["docs/"] == ("none", 1, LIMIT), "a module at the limit stays whole"


def test_a_split_repeats_until_each_part_fits(tmp_path: Path) -> None:
    """Criterion 6: a part over the limit splits again, one level down."""
    path = repo(
        tmp_path,
        {
            "src/a/one.py": lines(LIMIT),
            "src/a/b/two.py": lines(LIMIT),
            "src/c.py": lines(5),
        },
        "none",
    )
    assert module_files(path) == {
        ".claude/": [".claude/craft.md"],
        "src/ (files)": ["src/c.py"],
        "src/a/ (files)": ["src/a/one.py"],
        "src/a/b/": ["src/a/b/two.py"],
    }


def test_a_large_part_of_own_files_packs_into_parts(tmp_path: Path) -> None:
    """Criterion 6: own files over the limit pack, in name order, into parts."""
    path = repo(
        tmp_path,
        {
            "src/a.py": lines(LIMIT // 2),
            "src/b.py": lines(LIMIT // 2),
            "src/c.py": lines(10),
            "src/d.py": lines(LIMIT + 1),
            "src/e.py": lines(3),
            "src/f.py": lines(4),
            "src/pkg/mod.py": lines(LIMIT),
        },
        "none",
    )
    assert module_files(path) == {
        ".claude/": [".claude/craft.md"],
        "src/ (files a.py to b.py)": ["src/a.py", "src/b.py"],
        "src/c.py": ["src/c.py"],
        "src/d.py": ["src/d.py"],
        "src/ (files e.py to f.py)": ["src/e.py", "src/f.py"],
        "src/pkg/": ["src/pkg/mod.py"],
    }
    assert modules(path)["src/d.py"] == ("none", 1, LIMIT + 1), "one file may pass"


def test_binary_and_lock_files_are_skipped(tmp_path: Path) -> None:
    """Criterion 7: no binary file and no lock file in any module."""
    path = repo(
        tmp_path,
        {
            "uv.lock": lines(500),
            "web/pnpm-lock.yaml": lines(900),
            "web/package-lock.json": lines(900),
            "docs/logo.png": b"\x89PNG\r\n\x1a\n\x00\x00\x00",
            "docs/guide.md": lines(4),
            "web/app.ts": lines(2),
        },
        "none",
    )
    assert module_files(path) == {
        ".claude/": [".claude/craft.md"],
        "docs/": ["docs/guide.md"],
        "web/": ["web/app.ts"],
    }


def test_each_file_is_listed_once(tmp_path: Path) -> None:
    """Criterion 7: every tracked text file is in exactly one module."""
    files = {
        "a.py": lines(1),
        "src/x.py": lines(LIMIT),
        "src/y/z.py": lines(LIMIT),
        "web/app/page.tsx": lines(2),
    }
    path = repo(tmp_path, files, "`web/` → `nextjs`")
    listed = [file for found in module_files(path).values() for file in found]
    assert sorted(listed) == sorted([*files, ".claude/craft.md"])


def test_line_count_counts_a_last_line_without_newline(tmp_path: Path) -> None:
    """Criterion 4: a last line without a newline still counts as a line."""
    path = repo(tmp_path, {"src/a.py": "one\ntwo"}, None)
    assert modules(path)["src/"] == ("none", 1, 2)


def test_an_untracked_file_is_not_in_a_module(tmp_path: Path) -> None:
    """Criterion 4: only tracked files belong to a module."""
    path = repo(tmp_path, {"src/a.py": lines(1)}, None)
    (path / "src" / "scratch.py").write_text(lines(3), encoding="utf-8")
    assert module_files(path) == {"src/": ["src/a.py"]}
