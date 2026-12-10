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
from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

LIMIT = 8000
ROOT = "/"
FILES = " (files)"
CONFIG = Path(".claude") / "craft.md"
STACKS_ROW = re.compile(r"^\|[ \t]*Stacks[ \t]*\|(.*)\|[ \t]*$", re.MULTILINE)
STACKS_PAIR = re.compile(r"`([^`]+)`\s*→\s*`([^`]+)`")
PACKED_NAME = re.compile(r"^(.*) \(files (.+) to (.+)\)$")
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


class Kind(Enum):
    """The kind of a part: a folder, own files, a range of own files, or a file."""

    FOLDER = auto()
    OWN = auto()
    PACKED = auto()
    FILE = auto()


FOLDER, OWN, PACKED, FILE = Kind.FOLDER, Kind.OWN, Kind.PACKED, Kind.FILE


class File(NamedTuple):
    """A tracked text file and its line count."""

    path: str
    lines: int


@dataclass(frozen=True)
class Part:
    """Where a module lies: a folder, the own files of a folder, or one file.

    `folder` is the folder path, such as `src/`, or "" for the root. A `packed`
    part holds the own files of `folder` whose names sort from `first` to
    `last`. A `file` part holds the file `first`.
    """

    folder: str
    kind: Kind
    first: str = ""
    last: str = ""

    @property
    def name(self) -> str:
        """Return the module name that the script prints."""
        shown = self.folder or ROOT
        if self.kind == FOLDER:
            return self.folder
        if self.kind == OWN:
            return shown + FILES
        if self.kind == PACKED:
            return f"{shown} (files {self.first} to {self.last})"
        return self.first

    @classmethod
    def parse(cls, name: str) -> "Part":
        """Return the part that a printed module name names."""
        packed = PACKED_NAME.match(name)
        if packed:
            return cls(unshown(packed.group(1)), PACKED, packed[2], packed[3])
        if name.endswith(FILES):
            return cls(unshown(name.removesuffix(FILES)), OWN)
        if name.endswith("/"):
            return cls(name, FOLDER)
        return cls(parent(name), FILE, name, name)


def unshown(folder: str) -> str:
    """Return the folder of a printed name: "" for the root `/`."""
    return "" if folder == ROOT else folder


@dataclass(frozen=True)
class Module:
    """One module: its part, its profile, and its files."""

    part: Part
    profile: str
    files: tuple[File, ...]

    @property
    def name(self) -> str:
        """Return the module's printed name."""
        return self.part.name

    @property
    def lines(self) -> int:
        """Return the line count of the module."""
        return sum(file.lines for file in self.files)


def read_stacks() -> dict[str, str]:
    """Return each `Stacks` path of the repo's config with its profile."""
    return parse_stacks(CONFIG.read_text(encoding="utf-8")) if CONFIG.is_file() else {}


def parse_stacks(config: str) -> dict[str, str]:
    """Return each `Stacks` path with its profile; empty for `none` or no key."""
    row = STACKS_ROW.search(config)
    return dict(STACKS_PAIR.findall(row.group(1))) if row else {}


def text_files() -> list[File]:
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
            found.append(File(name, line_count(data)))
    return found


def line_count(data: bytes) -> int:
    """Return the number of lines, with a last line without a newline."""
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def stack_path(name: str, stacks: dict[str, str]) -> str:
    """Return the longest `Stacks` path that holds file `name`, or `/`."""
    holding = [path for path in stacks if path != ROOT and name.startswith(path)]
    return max(holding, key=len, default=ROOT)


def part(name: str, folder: str) -> Part:
    """Return the part of `folder` that holds file `name`: a subfolder or own files."""
    rest = name[len(folder) :]
    if "/" in rest:
        return Part(folder + rest.split("/", 1)[0] + "/", FOLDER)
    return Part(folder, OWN)


def group(files: list[File], folder: str) -> dict[Part, list[File]]:
    """Group files under `folder` into its parts."""
    parts: dict[Part, list[File]] = {}
    for file in files:
        parts.setdefault(part(file.path, folder), []).append(file)
    return parts


def split(module: Module) -> list[Module]:
    """Split a module over LIMIT lines one level down, until each part fits."""
    if module.lines <= LIMIT or len(module.files) == 1:
        return [module]
    if module.part.kind != FOLDER:
        return pack(module)
    parts = group(list(module.files), module.part.folder)
    return [
        piece
        for each, files in parts.items()
        for piece in split(Module(each, module.profile, tuple(files)))
    ]


def pack(module: Module) -> list[Module]:
    """Pack the own files of a folder, in name order, into parts of at most LIMIT lines.

    A part of one file is named by the file's path. Another part is named
    `F (files <first> to <last>)`: it holds the files directly in folder F
    whose names sort from <first> to <last>.
    """
    runs: list[list[File]] = []
    for file in module.files:
        if not runs or sum(f.lines for f in runs[-1]) + file.lines > LIMIT:
            runs.append([])
        runs[-1].append(file)
    return [
        Module(packed_part(module.part.folder, run), module.profile, tuple(run))
        for run in runs
    ]


def packed_part(folder: str, files: list[File]) -> Part:
    """Return the part of a run of own files: its one file, or its name range."""
    if len(files) == 1:
        return Part(folder, FILE, files[0].path, files[0].path)
    first, last = (Path(file.path).name for file in (files[0], files[-1]))
    return Part(folder, PACKED, first, last)


def modules(stacks: dict[str, str], files: list[File]) -> list[Module]:
    """Return the modules of `files`, in path order."""
    by_path: dict[str, list[File]] = {}
    for file in files:
        by_path.setdefault(stack_path(file.path, stacks), []).append(file)
    found = []
    for path, held in by_path.items():
        profile = stacks.get(path, "none")
        for each, members in group(held, unshown(path)).items():
            found.extend(split(Module(each, profile, tuple(members))))
    return sorted(found, key=lambda module: module.files[0].path)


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
        listed_part = Part.parse(module)
        if module == name or (
            listed_part.kind == PACKED
            and listed_part.folder == own.folder
            and listed_part.first <= base <= listed_part.last
        ):
            return module
    return next((m for m in [own.name, *folders(name, path)] if m in listed), None)


def new_part(name: str, path: str, listed: list[str]) -> Part:
    """Return the shallowest part of file `name` with no listed module in it."""
    shallow = [
        *(Part(folder, FOLDER) for folder in reversed(folders(name, path))),
        part(name, parent(name)),
    ]
    return next(
        (piece for piece in shallow if not any(inside(m, piece) for m in listed)),
        Part.parse(name),
    )


def inside(module: str, piece: Part) -> bool:
    """Return whether listed `module` lies in part `piece`: a folder or own files."""
    if piece.kind != OWN:
        return module.startswith(piece.name)
    listed_part = Part.parse(module)
    return listed_part.kind != FOLDER and listed_part.folder == piece.folder


def compare(stacks: dict[str, str], listed: list[str]) -> list[tuple[str, Module]]:
    """Return each listed module as `kept` or `gone`, then the `new` modules."""
    held: dict[str, list[File]] = {module: [] for module in listed}
    unheld: dict[Part, list[File]] = {}
    for file in text_files():
        path = stack_path(file.path, stacks)
        module = holder(file.path, path, listed)
        if module is None:
            unheld.setdefault(new_part(file.path, path, listed), []).append(file)
        else:
            held[module].append(file)
    found = [
        (
            "kept" if files else "gone",
            Module(Part.parse(module), profile_of(files, stacks), tuple(files)),
        )
        for module, files in held.items()
    ]
    for each, files in sorted(unheld.items(), key=lambda item: item[0].name):
        whole = Module(each, profile_of(files, stacks), tuple(files))
        found.extend(("new", piece) for piece in split(whole))
    return found


def profile_of(files: list[File], stacks: dict[str, str]) -> str:
    """Return the profile of the first of `files`, or `none`."""
    return file_profile(files[0].path, stacks) if files else "none"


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
        out.extend(f"  {file.path}" for file in module.files)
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
