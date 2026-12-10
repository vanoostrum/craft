# Copyright (C) 2026 Theo van Oostrum
"""PreToolUse hook: block pstack skills until bstack is loaded in the session.

Claude Code runs this before every Skill tool call and passes the call as JSON
on stdin. A `pstack:` skill is denied unless the transcript shows that
`craft:bstack` was loaded after the last compaction, by the Skill tool or by
`/craft:bstack`. The name `bstack`, from before the plugin, counts too.
"""

import json
import sys
from pathlib import Path
from typing import Any

from transcript_lines import deny, entries, skill_calls, typed_commands

BUDGET_SKILL = "craft:bstack"
BUDGET_SKILLS = (BUDGET_SKILL, "bstack")
GATED_PREFIX = "pstack:"
REASON = (
    f"Load the {BUDGET_SKILL} skill with the Skill tool first, follow it, "
    "then retry this pstack skill."
)


def loads_budget_skill(entry: dict[str, Any]) -> bool:
    """Return whether a transcript entry loads the budget skill."""
    calls = [*typed_commands(entry), *skill_calls(entry)]
    return any(name in BUDGET_SKILLS for name, _ in calls)


def budget_skill_loaded(transcript: Path) -> bool:
    """Return whether the budget skill was loaded since the last compaction."""
    loaded = False
    for entry in entries(transcript):
        if entry.get("subtype") == "compact_boundary":
            loaded = False
        elif loads_budget_skill(entry):
            loaded = True
    return loaded


def main() -> None:
    """Deny a pstack Skill call when the budget skill is not loaded."""
    call = json.load(sys.stdin)
    skill = (call.get("tool_input") or {}).get("skill") or ""
    if not skill.startswith(GATED_PREFIX):
        return
    transcript = Path(call.get("transcript_path") or "")
    if transcript.is_file() and budget_skill_loaded(transcript):
        return
    deny(REASON)


if __name__ == "__main__":
    main()
