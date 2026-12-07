#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Copy the project rules of the base branch for the build review.

Usage: base_rules.py BASE OUT

Run it at the root of the project repo. It fetches BASE from `origin`, and
writes `docs/engineering.md` and `CLAUDE.md` of the latest commit of BASE to
`OUT/docs/engineering.md` and `OUT/CLAUDE.md`, whatever the checkout holds.

It prints `Base: BASE <commit sha>`, then one line per file: the absolute path
of its copy, or `Skip: no <file>` when BASE has no such file. A skip deletes an
older copy at that path, so a file that BASE lost is not read from an earlier
run. When the fetch or a read fails, it prints the git error on stderr, writes
no copy, and exits 1.
"""

import subprocess
import sys
from pathlib import Path

FILES = (Path("docs") / "engineering.md", Path("CLAUDE.md"))


class GitError(Exception):
    """A git command failed; the message is its error output."""


def git(*args: str) -> str:
    """Run git in the current folder and return its output."""
    result = subprocess.run(  # noqa: S603 - runs git with fixed commands.
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def base_files(base: str) -> tuple[str, dict[Path, str | None]]:
    """Fetch `base`, and return its commit and the text of each file, or None."""
    git("fetch", "--quiet", "origin", f"refs/heads/{base}")
    sha = git("rev-parse", "--verify", "FETCH_HEAD^{commit}").strip()
    texts: dict[Path, str | None] = {}
    for path in FILES:
        found = git("ls-tree", "--name-only", sha, "--", path.as_posix()).strip()
        texts[path] = git("show", f"{sha}:{path.as_posix()}") if found else None
    return sha, texts


def write_copies(out: Path, texts: dict[Path, str | None]) -> list[str]:
    """Write each copy under `out`, delete each skipped one, and return the lines."""
    lines = []
    for path, text in texts.items():
        copy = (out / path).resolve()
        if text is None:
            copy.unlink(missing_ok=True)
            lines.append(f"Skip: no {path.as_posix()}")
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(text, encoding="utf-8")
        lines.append(str(copy))
    return lines


def main(argv: list[str]) -> int:
    """Copy the rule files of the base branch and print where they are."""
    if len(argv) != 2:
        print("Usage: base_rules.py BASE OUT", file=sys.stderr)
        return 2
    base, out = argv
    try:
        sha, texts = base_files(base)
    except GitError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Base: {base} {sha}")
    print("\n".join(write_copies(Path(out), texts)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
