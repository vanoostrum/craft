# Copyright (C) 2026 Theo van Oostrum
"""Git in the working directory, for the `craft` CLI."""

import subprocess


class GitError(Exception):
    """Git failed; the message is git's."""


def git(*args: str) -> str:
    """Run git here; return its output, or fail with git's message."""
    done = subprocess.run(  # noqa: S603 - git with the CLI's own arguments.
        ["git", *args],  # noqa: S607 - git is on PATH in every session.
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise GitError(done.stderr.strip() or f"git {args[0]} failed")
    return done.stdout.strip()


def has_ref(ref: str) -> bool:
    """Return whether the checkout has this ref."""
    try:
        git("rev-parse", "--verify", "--quiet", ref)
    except GitError:
        return False
    return True
