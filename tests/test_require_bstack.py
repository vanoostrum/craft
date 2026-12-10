# Copyright (C) 2026 Theo van Oostrum
"""The bstack hook blocks pstack skills until craft:bstack is loaded."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "plugins" / "craft" / "hooks" / "require_bstack.py"


def skill_call(name: str) -> dict[str, Any]:
    """Return a transcript entry in which the assistant calls the Skill tool."""
    block = {"type": "tool_use", "name": "Skill", "input": {"skill": name}}
    return {"type": "assistant", "message": {"content": [block]}}


def slash_command(name: str) -> dict[str, Any]:
    """Return a transcript entry in which the user types a slash command."""
    text = f"<command-name>/{name}</command-name>"
    return {"type": "user", "message": {"content": text}}


def failed(entry: dict[str, Any]) -> dict[str, Any]:
    """Return the user entry with the error result of the Skill call in `entry`."""
    call_id = entry["message"]["content"][0]["id"]
    result = {"type": "tool_result", "tool_use_id": call_id, "is_error": True}
    return {"type": "user", "message": {"content": [result]}}


def with_id(entry: dict[str, Any]) -> dict[str, Any]:
    """Return a Skill call entry whose call has an id, as Claude Code writes it."""
    block = {**entry["message"]["content"][0], "id": "call-1"}
    return {**entry, "message": {"content": [block]}}


def run_hook(tmp_path: Path, skill: str, entries: list[dict[str, Any]]) -> str:
    """Run the hook for a Skill call after `entries`, and return its output."""
    transcript = tmp_path / "session.jsonl"
    transcript.write_text(
        "".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8"
    )
    call = {"tool_input": {"skill": skill}, "transcript_path": str(transcript)}
    result = subprocess.run(  # noqa: S603 - runs the hook under test.
        [sys.executable, str(HOOK)],
        input=json.dumps(call),
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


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
    call = with_id(skill_call("craft:bstack"))
    assert run_hook(tmp_path, "pstack:how", [call, failed(call)]) == ""


@pytest.mark.parametrize(
    "hook", ["require_bstack.py", "one_step_per_session.py", "upload_transcripts.py"]
)
def test_hook_runs_from_a_copied_plugin(tmp_path: Path, hook: str) -> None:
    """A hook run as a file from a copied plugin folder finds its helper modules.

    It runs from a folder outside the repo, as Claude Code runs a plugin hook.
    """
    hooks = tmp_path / "plugin" / "hooks"
    shutil.copytree(HOOK.parent, hooks)
    work = tmp_path / "work"
    work.mkdir()
    transcript = work / "session.jsonl"
    transcript.write_text(json.dumps(skill_call("craft:spec")) + "\n", "utf-8")
    call = {"tool_input": {"skill": "pstack:how"}, "transcript_path": str(transcript)}
    result = subprocess.run(  # noqa: S603 - runs the copied hook under test.
        [sys.executable, str(hooks / hook)],
        input=json.dumps(call),
        capture_output=True,
        text=True,
        check=False,
        cwd=work,
        env={"PATH": "/usr/bin:/bin"},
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
    hooks_file = HOOK.parent / "hooks.json"
    groups = json.loads(hooks_file.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
    commands = [
        hook["command"]
        for group in groups
        if group["matcher"] == "Skill"
        for hook in group["hooks"]
    ]
    assert 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/require_bstack.py"' in commands
