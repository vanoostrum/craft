#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Copy the project rules and the ADRs of the base branch for the build review.

Usage: base_rules.py BASE OUT

Run it at the root of the project repo. It fetches BASE from `origin`, and
writes `docs/engineering.md`, `CLAUDE.md`, and each file of `docs/adr/` of the
latest commit of BASE to the same paths under `OUT`, whatever the checkout
holds.

It prints `Base: BASE <commit sha>`, then one line per file and one line for
`docs/adr`: the absolute path of its copy, or `Skip: no <path>` when BASE has
no such file or no ADR. A skip deletes an older copy at that path, and the ADR
copy holds only the ADRs of BASE, so a file that BASE lost is not read from an
earlier run. When the fetch or a read fails, it prints the git error on stderr,
writes no copy, and exits 1.
"""

import shutil
import sys
from pathlib import Path

# The `craft` CLI runs git the same way: one runner for both.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "cli"))
from repo import GitError, git

FILES = (Path("docs") / "engineering.md", Path("CLAUDE.md"))
ADRS = Path("docs") / "adr"
# The arguments, in order.
ARGS = ("BASE", "OUT")


def show(sha: str, path: Path) -> str:
    """Return the text of `path` at commit `sha`."""
    return git("show", f"{sha}:{path.as_posix()}", strip=False)


def base_files(base: str) -> tuple[str, dict[Path, str | None], dict[Path, str]]:
    """Fetch `base`, and return its commit, its rule files or None, and its ADRs."""
    git("fetch", "--quiet", "origin", f"refs/heads/{base}")
    sha = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
    texts: dict[Path, str | None] = {}
    for path in FILES:
        found = git("ls-tree", "--name-only", sha, "--", path.as_posix())
        texts[path] = show(sha, path) if found else None
    listed = git("ls-tree", "-r", "--name-only", sha, "--", f"{ADRS.as_posix()}/")
    adrs = {Path(name): show(sha, Path(name)) for name in listed.splitlines()}
    return sha, texts, adrs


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


def write_adrs(out: Path, adrs: dict[Path, str]) -> str:
    """Replace the ADR copy under `out` with `adrs`, and return its line."""
    folder = (out / ADRS).resolve()
    if folder.exists():
        shutil.rmtree(folder)
    if not adrs:
        return f"Skip: no {ADRS.as_posix()}"
    for path, text in adrs.items():
        copy = out.resolve() / path
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(text, encoding="utf-8")
    return str(folder)


def main(argv: list[str]) -> int:
    """Copy the rule files and ADRs of the base branch and print where they are."""
    if len(argv) != len(ARGS):
        sys.stderr.write(f"Usage: base_rules.py {' '.join(ARGS)}\n")
        return 2
    base, out = argv
    try:
        sha, texts, adrs = base_files(base)
    except GitError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    lines = [
        f"Base: {base} {sha}",
        *write_copies(Path(out), texts),
        write_adrs(Path(out), adrs),
    ]
    sys.stdout.write("".join(f"{line}\n" for line in lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
