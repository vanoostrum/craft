# Copyright (C) 2026 Theo van Oostrum
"""The project's craft config: `.claude/craft.md` at the root of the checkout."""

import re
from pathlib import Path
from typing import TypedDict, cast

from repo import GitError, git

CONFIG = Path(".claude") / "craft.md"
STACKS_ROW = re.compile(r"^\|[ \t]*Stacks[ \t]*\|(.*)\|[ \t]*$", re.MULTILINE)
STACKS_PAIR = re.compile(r"`([^`]+)`\s*→\s*`([^`]+)`")
# The last pipe is optional, as in Markdown: a row is read, or it is an error.
PARTS_ROW = re.compile(r"^[ \t]*\|[ \t]*Parts[ \t]*\|(.*?)\|?[ \t]*$", re.MULTILINE)
# A comma between two parts, not one between the platforms in brackets.
PARTS_COMMA = re.compile(r",(?![^(]*\))")
PARTS_PAIR = re.compile(r"`([^`]+)`\s*→\s*`([^`]+)`(?:\s*\(([^()]*)\))?")
PART_NAME = re.compile(r"[a-z0-9-]+")
# The platforms of `gallery.md`.
PLATFORMS = ("desktop", "mobile", "ios", "android")
TABLE_ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|[ \t]*$")
SEPARATOR = re.compile(r"^[\s:-]*$")
NOTES = "## Standing notes"
BULLET = re.compile(r"^[-*] (.*)$")


class Part(TypedDict):
    """One codebase of the repo: its name, its folder, and its app's platforms."""

    name: str
    path: str
    platforms: list[str]


type Config = dict[str, str | dict[str, str] | list[str] | list[Part]]


class ConfigError(Exception):
    """The config cannot be read."""


def parse_stacks(config: str) -> dict[str, str]:
    """Return each `Stacks` path with its profile; empty for `none` or no key."""
    row = STACKS_ROW.search(config)
    return dict(STACKS_PAIR.findall(row.group(1))) if row else {}


def part_problem(part: Part, before: list[Part]) -> str | None:
    """Return what is wrong with a part that follows the parts `before`, or None."""
    name, path = part["name"], part["path"]
    if path.startswith("/") or not path.endswith("/"):
        return f"has the path `{path}`, which must be a folder such as `ios/`"
    if not PART_NAME.fullmatch(name):
        return f"has the name `{name}`: use lowercase letters, digits, and `-`"
    if any(path == p["path"] for p in before):
        return f"has the path `{path}` twice"
    if any(name == p["name"] for p in before):
        return f"has the name `{name}` twice"
    for platform in part["platforms"]:
        if platform not in PLATFORMS:
            return f"has the platform `{platform}`, not one of {', '.join(PLATFORMS)}"
    return None


def parse_parts(config: str) -> list[Part]:
    """Return each part of the `Parts` row in its order; empty for `none` or no row."""
    row = PARTS_ROW.search(config.split(NOTES, 1)[0])
    if row is None or row.group(1).strip(" \t`") == "none":
        return []
    found: list[Part] = []
    for text in PARTS_COMMA.split(row.group(1)):
        pair = PARTS_PAIR.fullmatch(text.strip())
        if pair is None:
            message = f"`Parts` has `{text.strip()}`, not a pair `<path>` → `<name>`"
            raise ConfigError(message)
        path, name, platforms = pair.groups()
        listed = [] if platforms is None else platforms.split(",")
        part = Part(name=name, path=path, platforms=[p.strip() for p in listed])
        problem = part_problem(part, found)
        if problem is not None:
            message = f"`Parts` {problem}"
            raise ConfigError(message)
        found.append(part)
    return found


def parts(config: Config) -> list[Part]:
    """Return the parts of a config that `read` returned."""
    return cast("list[Part]", config["Parts"])


def part_of(path: str, parts: list[Part]) -> str | None:
    """Return the name of the part with the longest path that holds a file, or None."""
    holding = [p for p in parts if path.startswith(p["path"])]
    return max(holding, key=lambda p: len(p["path"]))["name"] if holding else None


def root() -> Path:
    """Return the root of the git checkout that holds the working directory."""
    try:
        return Path(git("rev-parse", "--show-toplevel"))
    except GitError as error:
        message = f"not in a git checkout: {error}"
        raise ConfigError(message) from error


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
    config["Parts"] = parse_parts(text)
    config["Standing notes"] = standing_notes(text)
    return config


def value(config: Config, key: str) -> str:
    """Return the text value of a config key, or fail with the key's name."""
    found = config.get(key)
    if not isinstance(found, str) or not found:
        message = f"the craft config has no `{key}`"
        raise ConfigError(message)
    return found
