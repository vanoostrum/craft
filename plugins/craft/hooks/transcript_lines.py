# Copyright (C) 2026 Theo van Oostrum
"""Read a Claude Code transcript: its lines, typed commands, and step calls.

The hooks read the transcript only through this module, so a change of
the transcript format needs one fix. A transcript is a JSONL file. A broken
line, a line that is not an object, and a content block that is not an object
are skipped.

A typed command is a `<command-name>` tag in a user line, with or without a
leading `/`, and its `<command-args>`. A Skill call is a `Skill` tool call in
any line. A step call is a typed command or a Skill call of a craft step, as
`STEPS` lists them.
"""

import json
import re
import sys
from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any

SPEC_STEP = "craft:spec"
STEPS = (
    "craft:brainstorm",
    "craft:setup",
    "craft:plan",
    SPEC_STEP,
    "craft:design",
    "craft:build",
    "craft:review",
    "craft:merge",
    "craft:next",
    "craft:sweep",
    "craft:audit",
)
SLASH_COMMAND = re.compile(
    r"<command-name>/?(?P<name>[^<]*)</command-name>"
    r"(?:\s*<command-args>(?P<args>[^<]*)</command-args>)?"
)

Call = tuple[str, str]


def entries(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the JSON objects of a transcript, skipping broken lines."""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            yield entry


def blocks(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the content blocks of a transcript entry that are objects."""
    content = (entry.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def user_texts(entry: dict[str, Any]) -> list[str]:
    """Return the text of a user line, as a string or as text blocks."""
    if entry.get("type") != "user":
        return []
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return [content]
    return [
        str(block.get("text") or "")
        for block in blocks(entry)
        if block.get("type") == "text"
    ]


def typed_commands(entry: dict[str, Any]) -> list[Call]:
    """Return the name and arguments of each command that a user line types."""
    return [
        (str(command["name"]).strip(), str(command["args"] or ""))
        for text in user_texts(entry)
        for command in SLASH_COMMAND.finditer(text)
    ]


def skill_calls(entry: dict[str, Any], failed: Collection[str] = ()) -> list[Call]:
    """Return the skill and arguments of each Skill call in a line.

    A call whose id is in `failed` is left out.
    """
    return [
        (str(tool_input.get("skill") or ""), str(tool_input.get("args") or ""))
        for block in blocks(entry)
        if block.get("type") == "tool_use" and block.get("name") == "Skill"
        if str(block.get("id")) not in failed
        for tool_input in [block.get("input") or {}]
    ]


def step_calls(entry: dict[str, Any], failed: Collection[str] = ()) -> list[Call]:
    """Return the typed commands and Skill calls of a line that call a step."""
    calls = [*typed_commands(entry), *skill_calls(entry, failed)]
    return [(name, args) for name, args in calls if name in STEPS]


def first_step_call(path: Path, failed: Collection[str] = ()) -> Call | None:
    """Return the first step call of a transcript, or None without one."""
    for entry in entries(path):
        for call in step_calls(entry, failed):
            return call
    return None


def deny(reason: str) -> None:
    """Print the PreToolUse answer that denies the tool call, with its reason."""
    decision = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
    }
    sys.stdout.write(json.dumps(decision) + "\n")
