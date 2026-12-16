# Copyright (C) 2026 Theo van Oostrum
"""`craft config` prints the project's craft config, and the CLI's exit codes.

The CLI runs as a subprocess in a real git checkout, as a skill runs it.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.cli_fakes import FakeLinear
from tests.skill_text import CLI_BASE, CLI_PROJECT, CLI_TEAM, run_craft

EXPECTED = {
    "Linear team": CLI_TEAM,
    "Linear project": CLI_PROJECT,
    "GitHub repo": "owner/abc",
    "Base branch": CLI_BASE,
    "Required CI checks": "checks, e2e",
    "Stacks": {"/": "python-fastapi", "web/": "nextjs"},
    "Standing notes": [
        "Run the checks before each push.",
        "The cloud agents run on Linux.",
    ],
}
PADDED = """# Craft config

| Key                | Value                                          |
| ------------------ | ---------------------------------------------- |
| Linear team        | `ABC`                                          |
| Linear project     | `Abc app`                                      |
| GitHub repo        | `owner/abc`                                    |
| Base branch        | `dev`                                          |
| Required CI checks | `checks`, `e2e`                                |
| Stacks             | `/` → `python-fastapi`, `web/` → `nextjs`      |

## Standing notes

* Run the checks before each
  push.
* The cloud agents run on Linux.
"""
NO_NOTES = """| Key | Value |
|---|---|
| Linear team | `ABC` |
| Stacks | none |

## Standing notes

None yet. A note here applies to every ticket.
"""
NO_URL = "http://127.0.0.1:9/graphql"


def config(checkout: Path, cwd: Path | None = None) -> dict[str, Any]:
    """Run `craft config` and return its JSON."""
    result = run_craft(NO_URL, "config", cwd=cwd or checkout)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def write_config(checkout: Path, text: str) -> None:
    """Replace the checkout's craft config."""
    (checkout / ".claude" / "craft.md").write_text(text, encoding="utf-8")


def test_config_prints_each_key_stacks_and_notes(craft_checkout: Path) -> None:
    """Each table key with its value, `Stacks` as path to profile, notes as a list."""
    assert config(craft_checkout) == EXPECTED


def test_a_padded_table_gives_the_same_json(craft_checkout: Path) -> None:
    """A padded table, and `* ` bullets that wrap, read the same."""
    write_config(craft_checkout, PADDED)
    assert config(craft_checkout) == EXPECTED


def test_stacks_none_and_no_notes(craft_checkout: Path) -> None:
    """`Stacks` `none` is `{}`, and a notes section without bullets is `[]`."""
    write_config(craft_checkout, NO_NOTES)
    expected = {"Linear team": CLI_TEAM, "Stacks": {}, "Standing notes": []}
    assert config(craft_checkout) == expected


def test_config_from_a_subfolder_reads_the_git_root(craft_checkout: Path) -> None:
    """Run from a subfolder, the CLI reads the config at the root of the checkout."""
    sub = craft_checkout / "src" / "deep"
    sub.mkdir(parents=True)
    assert config(craft_checkout, cwd=sub) == EXPECTED


def test_no_config_exits_1_and_names_the_path(craft_checkout: Path) -> None:
    """Without `.claude/craft.md`, the CLI names the path it looked for."""
    (craft_checkout / ".claude" / "craft.md").unlink()
    result = run_craft(NO_URL, "config", cwd=craft_checkout)
    assert result.returncode == 1
    assert str(craft_checkout / ".claude" / "craft.md") in result.stderr


@pytest.mark.parametrize(
    "args",
    [
        ("deploy",),
        ("config", "--verbose"),
        ("start",),
        ("comment", "ABC-1", "build"),
        ("log", "decision", "--ticket", "ABC-1"),
        ("log",),
    ],
    ids=["unknown command", "unknown option", "no key", "no line", "no kind", "no log"],
)
def test_a_usage_error_exits_2(
    craft_checkout: Path, board: tuple[FakeLinear, str], args: tuple[str, ...]
) -> None:
    """`argparse` finds an unknown command or option, or a missing argument."""
    fake, url = board
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 2  # noqa: PLR2004 - the usage error exit code.
    assert fake.mutations == []


@pytest.mark.parametrize(
    "args",
    [
        ("log", "read", "notes"),
        ("log", "finding", "--entry", "one", "--status", "fixed"),
        ("log", "decision", "--ticket", "ABC-1", "--kind", "guess", "--decision", "x"),
    ],
    ids=["unknown log", "entry not a number", "unknown kind"],
)
def test_a_bad_value_exits_1(
    craft_checkout: Path, board: tuple[FakeLinear, str], args: tuple[str, ...]
) -> None:
    """The CLI checks values itself after parsing, and refuses with exit 1."""
    fake, url = board
    result = run_craft(url, *args, cwd=craft_checkout)
    assert result.returncode == 1
    assert result.stderr.startswith("craft: ")
    assert fake.mutations == []


def test_outside_a_git_checkout_exits_1(tmp_path: Path) -> None:
    """The CLI finds the config through git, and says when there is no checkout."""
    result = run_craft(NO_URL, "config", cwd=tmp_path)
    assert result.returncode == 1
    assert "not in a git checkout" in result.stderr


def test_a_missing_config_key_is_named(
    craft_checkout: Path, board: tuple[FakeLinear, str]
) -> None:
    """A command that needs a key the config lacks names the key."""
    _, url = board
    write_config(craft_checkout, NO_NOTES)
    result = run_craft(url, "next", cwd=craft_checkout)
    assert result.returncode == 1
    assert "`Linear project`" in result.stderr
