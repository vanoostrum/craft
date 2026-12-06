#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Print the modules of a repo for the codebase review.

Usage: codebase_modules.py [--files] [--compare LIST]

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

With `--compare LIST`, LIST is a file with a module name on each line: the
modules of a codebase review document. A listed module holds each file that
this script would put in it: a file whose longest `Stacks` path is the
module's path, and that is in the module's folder, directly in F for a part
`F (files)`, directly in F with a name in the range for a part
`F (files <first> to <last>)`, or that is the module's file. When more than
one listed module holds a file, the most specific one holds it. Each line then
starts with a status field: `kept` for a listed module that holds files, then
its fields as above; `gone` and the name for a listed module that holds none;
and `new` for each module of the files that no listed module holds, then its
fields. A new module is named by the shallowest folder, own-files part, or
file of its file that has no listed module in it, and splits as above.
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
PACKED = re.compile(r"^(.*) \(files (.+) to (.+)\)$")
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
    """Return each `Stacks` path of the repo's config with its profile."""
    return parse_stacks(CONFIG.read_text(encoding="utf-8")) if CONFIG.is_file() else {}


def parse_stacks(config: str) -> dict[str, str]:
    """Return each `Stacks` path with its profile; empty for `none` or no key."""
    row = STACKS_ROW.search(config)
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


def modules(stacks: dict[str, str], files: list[tuple[str, int]]) -> list[Module]:
    """Return the modules of `files`, in path order."""
    by_path: dict[str, list[tuple[str, int]]] = {}
    for name, count in files:
        by_path.setdefault(stack_path(name, stacks), []).append((name, count))
    found = []
    for path, held in by_path.items():
        profile = stacks.get(path, "none")
        folder = "" if path == ROOT else path
        for name, members in group(held, folder).items():
            found.extend(split(Module(name, profile, tuple(members))))
    return sorted(found, key=lambda module: module.files[0][0])


def parent(name: str) -> str:
    """Return the folder that directly holds `name`, or `` for the root."""
    head = name.rstrip("/").rpartition("/")[0]
    return f"{head}/" if head else ""


def folders(name: str, path: str) -> list[str]:
    """Return the folders of file `name` under its `Stacks` path, deepest first."""
    start = "" if path == ROOT else path
    found = []
    folder = parent(name)
    while len(folder) > len(start):
        found.append(folder)
        folder = parent(folder)
    return found


def holder(name: str, path: str, listed: list[str]) -> str | None:
    """Return the most specific listed module that holds file `name`, or None."""
    own = part(name, parent(name))
    base = Path(name).name
    for module in listed:
        packed = PACKED.match(module)
        if module == name or (
            packed
            and packed.group(1) == own[: -len(FILES)]
            and packed.group(2) <= base <= packed.group(3)
        ):
            return module
    return next((m for m in [own, *folders(name, path)] if m in listed), None)


def new_name(name: str, path: str, listed: list[str]) -> str:
    """Return the shallowest part of file `name` with no listed module in it."""
    own = part(name, parent(name))
    shallow = [*reversed(folders(name, path)), own]
    return next(
        (piece for piece in shallow if not any(inside(m, piece) for m in listed)),
        name,
    )


def inside(module: str, piece: str) -> bool:
    """Return whether listed `module` lies in part `piece`: a folder or own files."""
    if not piece.endswith(FILES):
        return module.startswith(piece)
    folder = piece[: -len(FILES)]
    packed = PACKED.match(module)
    if packed:
        return folder == packed.group(1)
    return not module.endswith("/") and (parent(module) or ROOT) == folder


def compare(stacks: dict[str, str], listed: list[str]) -> list[tuple[str, Module]]:
    """Return each listed module as `kept` or `gone`, then the `new` modules."""
    held: dict[str, list[tuple[str, int]]] = {module: [] for module in listed}
    unheld: dict[str, list[tuple[str, int]]] = {}
    for name, count in text_files():
        path = stack_path(name, stacks)
        module = holder(name, path, listed)
        if module is None:
            unheld.setdefault(new_name(name, path, listed), []).append((name, count))
        else:
            held[module].append((name, count))
    found = [
        (
            "kept" if files else "gone",
            Module(module, profile_of(files, stacks), tuple(files)),
        )
        for module, files in held.items()
    ]
    for module, files in sorted(unheld.items()):
        whole = Module(module, profile_of(files, stacks), tuple(files))
        found.extend(("new", piece) for piece in split(whole))
    return found


def profile_of(files: list[tuple[str, int]], stacks: dict[str, str]) -> str:
    """Return the profile of the first of `files`, or `none`."""
    return file_profile(files[0][0], stacks) if files else "none"


def file_profile(name: str, stacks: dict[str, str]) -> str:
    """Return the profile of the longest `Stacks` path that holds file `name`."""
    return stacks.get(stack_path(name, stacks), "none")


def lines_of(module: Module, *, show_files: bool, status: str = "") -> list[str]:
    """Return the line of a module, and with `show_files` the lines of its files."""
    prefix = f"{status}\t" if status else ""
    if status == "gone":
        return [f"{prefix}{module.name}"]
    count = f"{len(module.files)} files\t{module.lines} lines"
    out = [f"{prefix}{module.name}\t{module.profile}\t{count}"]
    if show_files:
        out.extend(f"  {name}" for name, _ in module.files)
    return out


def main(args: list[str]) -> None:
    """Print the modules, and with `--files` the files of each."""
    show_files = "--files" in args
    stacks = read_stacks()
    if "--compare" in args:
        text = Path(args[args.index("--compare") + 1]).read_text(encoding="utf-8")
        listed = [line.strip() for line in text.splitlines() if line.strip()]
        found = compare(stacks, listed)
    else:
        found = [("", module) for module in modules(stacks, text_files())]
    out = [
        line
        for status, module in found
        for line in lines_of(module, show_files=show_files, status=status)
    ]
    sys.stdout.write("".join(f"{line}\n" for line in out))


if __name__ == "__main__":
    main(sys.argv[1:])
