#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Print the modules of a repo for the codebase review.

Usage: codebase_modules.py [--files]

Run it at the root of the project repo. It reads `Stacks` from
`.claude/craft.md`, and lists the tracked files with `git ls-files`. It skips
binary files and the lock files in LOCK_FILES.

Each file belongs to one module. Its path P is the longest `Stacks` path that
holds it, or `/`. Its module is the folder directly in P that holds it, such as
`src/`, or `P (files)` for a file directly in P, such as `/ (files)`. A module
over LIMIT lines splits the same way one level down, until each part is at or
under LIMIT lines or is one file. A part of own files over LIMIT lines packs
its files, in name order, into parts of at most LIMIT lines: a part of one
file is named by the file's path, and another part is named
`F (files <first> to <last>)`.

It prints one line per module, in path order, with tabs between the fields:
the module, its profile or `none`, its file count, and its line count. With
`--files`, the files of each module follow its line, indented by two spaces.
"""

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

LIMIT = 8000
ROOT = "/"
FILES = " (files)"
CONFIG = Path(".claude") / "craft.md"
STACKS_ROW = re.compile(r"^\|[ \t]*Stacks[ \t]*\|(.*)\|[ \t]*$", re.MULTILINE)
STACKS_PAIR = re.compile(r"`([^`]+)`\s*→\s*`([^`]+)`")
# Lock files that tools write: no reviewer reads them.
LOCK_FILES = frozenset(
    {
        "uv.lock",
        "poetry.lock",
        "Pipfile.lock",
        "pdm.lock",
        "package-lock.json",
        "npm-shrinkwrap.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lockb",
        "bun.lock",
        "Cargo.lock",
        "Gemfile.lock",
        "composer.lock",
        "Podfile.lock",
        "Package.resolved",
        "go.sum",
        "gradle.lockfile",
        "flake.lock",
    }
)


@dataclass(frozen=True)
class Module:
    """One module: its name, its profile, and its files with their line counts."""

    name: str
    profile: str
    files: tuple[tuple[str, int], ...]

    @property
    def lines(self) -> int:
        """Return the line count of the module."""
        return sum(count for _, count in self.files)


def read_stacks() -> dict[str, str]:
    """Return each `Stacks` path with its profile; empty for `none` or no key."""
    if not CONFIG.is_file():
        return {}
    row = STACKS_ROW.search(CONFIG.read_text(encoding="utf-8"))
    return dict(STACKS_PAIR.findall(row.group(1))) if row else {}


def text_files() -> list[tuple[str, int]]:
    """Return each tracked text file that is not a lock file, with its line count."""
    listed = subprocess.run(
        ["git", "ls-files", "-z"],  # noqa: S607 - git is on PATH in every session.
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    found = []
    for name in sorted(filter(None, listed.split("\0"))):
        path = Path(name)
        if path.name in LOCK_FILES or not path.is_file():
            continue
        data = path.read_bytes()
        if b"\0" not in data:
            found.append((name, line_count(data)))
    return found


def line_count(data: bytes) -> int:
    """Return the number of lines, with a last line without a newline."""
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def stack_path(name: str, stacks: dict[str, str]) -> str:
    """Return the longest `Stacks` path that holds file `name`, or `/`."""
    holding = [path for path in stacks if path != ROOT and name.startswith(path)]
    return max(holding, key=len, default=ROOT)


def part(name: str, folder: str) -> str:
    """Return the part of `folder` that holds file `name`: a subfolder or own files."""
    rest = name[len(folder) :]
    if "/" in rest:
        return folder + rest.split("/", 1)[0] + "/"
    return (folder or ROOT) + FILES


def group(
    files: list[tuple[str, int]], folder: str
) -> dict[str, list[tuple[str, int]]]:
    """Group files under `folder` into its parts."""
    parts: dict[str, list[tuple[str, int]]] = {}
    for name, count in files:
        parts.setdefault(part(name, folder), []).append((name, count))
    return parts


def split(module: Module) -> list[Module]:
    """Split a module over LIMIT lines one level down, until each part fits."""
    if module.lines <= LIMIT or len(module.files) == 1:
        return [module]
    if module.name.endswith(FILES):
        return pack(module)
    parts = group(list(module.files), module.name)
    return [
        piece
        for name, files in parts.items()
        for piece in split(Module(name, module.profile, tuple(files)))
    ]


def pack(module: Module) -> list[Module]:
    """Pack the own files of a folder, in name order, into parts of at most LIMIT lines.

    A part of one file is named by the file's path. Another part is named
    `F (files <first> to <last>)`: it holds the files directly in folder F
    whose names sort from <first> to <last>.
    """
    runs: list[list[tuple[str, int]]] = []
    for file in module.files:
        if not runs or sum(count for _, count in runs[-1]) + file[1] > LIMIT:
            runs.append([])
        runs[-1].append(file)
    return [
        Module(part_name(module.name, run), module.profile, tuple(run)) for run in runs
    ]


def part_name(name: str, files: list[tuple[str, int]]) -> str:
    """Return the name of a packed part of own files: its file, or its name range."""
    if len(files) == 1:
        return files[0][0]
    first, last = (Path(file).name for file, _ in (files[0], files[-1]))
    return f"{name[: -len(FILES)]} (files {first} to {last})"


def modules(stacks: dict[str, str]) -> list[Module]:
    """Return the modules of the repo, in path order."""
    by_path: dict[str, list[tuple[str, int]]] = {}
    for name, count in text_files():
        by_path.setdefault(stack_path(name, stacks), []).append((name, count))
    found = []
    for path, files in by_path.items():
        profile = stacks.get(path, "none")
        folder = "" if path == ROOT else path
        for name, members in group(files, folder).items():
            found.extend(split(Module(name, profile, tuple(members))))
    return sorted(found, key=lambda module: module.files[0][0])


def main(args: list[str]) -> None:
    """Print the modules, and with `--files` the files of each."""
    out = []
    for module in modules(read_stacks()):
        count = f"{len(module.files)} files\t{module.lines} lines"
        out.append(f"{module.name}\t{module.profile}\t{count}")
        if "--files" in args:
            out.extend(f"  {name}" for name, _ in module.files)
    sys.stdout.write("".join(f"{line}\n" for line in out))


if __name__ == "__main__":
    main(sys.argv[1:])
