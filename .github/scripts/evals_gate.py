# Copyright (C) 2026 Theo van Oostrum
"""Decide whether the `evals` job runs the smoke suite on this PR.

Usage: `python3 .github/scripts/evals_gate.py <base sha>`, in the PR checkout.

It fails when the secret `ANTHROPIC_API_KEY` is empty, on every PR. Otherwise
it writes `run=true` to `$GITHUB_OUTPUT` when the PR changes a file under one
of `WATCHED`, and `run=false` when it does not.
"""

import sys

from ci_helpers import changed_files, key_missing, write_lines

WATCHED = ("plugins/", ".claude-plugin/", ".github/workflows/")


def main() -> int:
    """Check the secret, then write whether the suite runs."""
    if key_missing():
        return 1
    run = any(path.startswith(WATCHED) for path in changed_files(sys.argv[1]))
    line = f"run={str(run).lower()}"
    write_lines("GITHUB_OUTPUT", [line])
    print(line)  # noqa: T201 - the gate line is the job log.
    return 0


if __name__ == "__main__":
    sys.exit(main())
