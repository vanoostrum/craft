# Copyright (C) 2026 Theo van Oostrum
"""The project's craft config: `.claude/craft.md` at the root of the checkout."""

import re
import subprocess
from pathlib import Path

CONFIG = Path(".claude") / "craft.md"
STACKS_ROW = re.compile(r"^\|[ \t]*Stacks[ \t]*\|(.*)\|[ \t]*$", re.MULTILINE)
STACKS_PAIR = re.compile(r"`([^`]+)`\s*→\s*`([^`]+)`")
TABLE_ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|[ \t]*$")
SEPARATOR = re.compile(r"^[\s:-]*$")
NOTES = "## Standing notes"
BULLET = re.compile(r"^[-*] (.*)$")

type Config = dict[str, str | dict[str, str] | list[str]]


class ConfigError(Exception):
    """The config cannot be read."""


def parse_stacks(config: str) -> dict[str, str]:
    """Return each `Stacks` path with its profile; empty for `none` or no key."""
    row = STACKS_ROW.search(config)
    return dict(STACKS_PAIR.findall(row.group(1))) if row else {}


def root() -> Path:
    """Return the root of the git checkout that holds the working directory."""
    found = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],  # noqa: S607 - git is on PATH in every session.
        capture_output=True,
        text=True,
        check=False,
    )
    if found.returncode != 0:
        message = f"not in a git checkout: {found.stderr.strip()}"
        raise ConfigError(message)
    return Path(found.stdout.strip())


def table(text: str) -> dict[str, str]:
    """Return each key of the config table with its value, without backticks."""
    rows: dict[str, str] = {}
    for line in text.split(NOTES, 1)[0].splitlines():
        row = TABLE_ROW.match(line.strip())
        if row is None:
            continue
        key, value = row.group(1).strip(), row.group(2).strip()
        if key == "Key" or SEPARATOR.match(key):
            continue
        rows[key] = value.replace("`", "")
    return rows


def standing_notes(text: str) -> list[str]:
    """Return the text of each bullet under `## Standing notes`."""
    if NOTES not in text:
        return []
    section = re.split(r"^#", text.split(NOTES, 1)[1], flags=re.MULTILINE)[0]
    notes: list[str] = []
    for line in section.splitlines():
        bullet = BULLET.match(line)
        if bullet:
            notes.append(bullet.group(1).strip())
        elif notes and line.startswith((" ", "\t")) and line.strip():
            notes[-1] += " " + line.strip()
    return notes


def read() -> Config:
    """Return the config of the checkout as the `craft config` JSON object."""
    path = root() / CONFIG
    if not path.is_file():
        message = f"no craft config at {path}"
        raise ConfigError(message)
    text = path.read_text(encoding="utf-8")
    config: Config = {**table(text)}
    config["Stacks"] = parse_stacks(text)
    config["Standing notes"] = standing_notes(text)
    return config


def value(config: Config, key: str) -> str:
    """Return the text value of a config key, or fail with the key's name."""
    found = config.get(key)
    if not isinstance(found, str) or not found:
        message = f"the craft config has no `{key}`"
        raise ConfigError(message)
    return found
