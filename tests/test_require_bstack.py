# Copyright (C) 2026 Theo van Oostrum
"""The bstack hook blocks pstack skills until craft:bstack is loaded."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tests.skill_text import run_python
from tests.transcripts import (
    BSTACK_HOOK,
    HOOKS,
    call_result,
    hook_commands,
    run_skill_hook,
    skill_call,
    slash_command,
    tool_call,
)


def run_hook(tmp_path: Path, skill: str, entries: list[dict[str, Any]]) -> str:
    """Run the bstack hook for a Skill call after `entries`, and return its output."""
    return run_skill_hook(BSTACK_HOOK, tmp_path, skill, entries)


@pytest.mark.parametrize(
    "entry",
    [
        skill_call("craft:bstack"),
        skill_call("bstack"),
        slash_command("craft:bstack"),
        slash_command("bstack"),
    ],
)
def test_pstack_runs_after_bstack(tmp_path: Path, entry: dict[str, Any]) -> None:
    """A pstack skill runs once bstack is loaded, by its plugin or its old name."""
    assert run_hook(tmp_path, "pstack:how", [entry]) == ""


def text_blocks(*blocks: object) -> dict[str, Any]:
    """Return a user entry whose content is a list of blocks."""
    return {"type": "user", "message": {"content": list(blocks)}}


BSTACK_TEXT = {"type": "text", "text": "<command-name>/craft:bstack</command-name>"}


@pytest.mark.parametrize(
    ("entry", "allowed"),
    [
        (slash_command("craft:bstack"), True),
        (text_blocks(BSTACK_TEXT), True),
        (text_blocks("not an object", BSTACK_TEXT), True),
        (text_blocks("not an object", 7), False),
        (text_blocks({"type": "image"}), False),
    ],
    ids=["string", "text block", "non-object then text", "non-objects", "image"],
)
def test_user_content_shapes(
    tmp_path: Path, entry: dict[str, Any], *, allowed: bool
) -> None:
    """The hook reads a typed command in a string or in text blocks, and skips the rest.

    A block that is not an object does not crash the hook.
    """
    output = run_hook(tmp_path, "pstack:how", [entry])
    assert (output == "") is allowed


def test_typed_command_without_a_slash_counts(tmp_path: Path) -> None:
    """A command tag without a leading `/` names the command too."""
    entry = {
        "type": "user",
        "message": {"content": "<command-name>craft:bstack</command-name>"},
    }
    assert run_hook(tmp_path, "pstack:how", [entry]) == ""


def test_failed_bstack_call_still_counts(tmp_path: Path) -> None:
    """A Skill call of craft:bstack that returned an error still lets pstack run."""
    call = tool_call(1, "call-1", "Skill", {"skill": "craft:bstack"})
    failed = call_result(2, "call-1", "Unknown skill", error=True)
    assert run_hook(tmp_path, "pstack:how", [call, failed]) == ""


@pytest.mark.parametrize(
    "hook", ["require_bstack.py", "one_step_per_session.py", "upload_transcripts.py"]
)
def test_hook_runs_from_a_copied_plugin(tmp_path: Path, hook: str) -> None:
    """A hook run as a file from a copied plugin folder finds its helper modules.

    It runs from a folder outside the repo, as Claude Code runs a plugin hook.
    """
    hooks = tmp_path / "plugin" / "hooks"
    shutil.copytree(HOOKS, hooks)
    work = tmp_path / "work"
    work.mkdir()
    transcript = work / "session.jsonl"
    transcript.write_text(json.dumps(skill_call("craft:spec")) + "\n", "utf-8")
    call = {"tool_input": {"skill": "pstack:how"}, "transcript_path": str(transcript)}
    result = run_python(
        hooks / hook, input=json.dumps(call), cwd=work, env={"PATH": "/usr/bin:/bin"}
    )
    assert (result.returncode, result.stderr) == (0, "")


def test_pstack_is_denied_without_bstack(tmp_path: Path) -> None:
    """A pstack skill is denied, and the reason names craft:bstack."""
    output = json.loads(run_hook(tmp_path, "pstack:how", [skill_call("craft:spec")]))
    decision = output["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "craft:bstack" in decision["permissionDecisionReason"]


def test_compaction_unloads_bstack(tmp_path: Path) -> None:
    """After a compaction, bstack must be loaded again."""
    entries = [skill_call("craft:bstack"), {"subtype": "compact_boundary"}]
    assert "deny" in run_hook(tmp_path, "pstack:how", entries)


def test_other_skills_pass(tmp_path: Path) -> None:
    """Skills outside pstack are never blocked."""
    assert run_hook(tmp_path, "craft:spec", []) == ""


def test_plugin_runs_the_hook_before_each_skill() -> None:
    """The plugin runs the hook before every Skill call, next to other Skill hooks."""
    commands = hook_commands("PreToolUse", "Skill")
    assert 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/require_bstack.py"' in commands
