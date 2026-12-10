# Copyright (C) 2026 Theo van Oostrum
"""PreToolUse hook: a spec session never runs the build steps.

Claude Code runs this before every Skill tool call and passes the call as JSON
on stdin. A Skill call to `craft:build`, `craft:review`, or `craft:merge` is
denied in a spec session.

The session's step is the first step skill it loads, by the Skill tool or by a
typed `/craft:<step>` command. A spec session is a session whose step is
`craft:spec`. A later typed `/craft:build`, `/craft:review`, or `/craft:merge`
makes it a build session: that is the owner's own choice. Other skills, such as
`craft:rules`, do not decide the step, and a compaction does not reset it.
Without a readable transcript the hook cannot tell, so it allows the call.
"""

import json
import sys
from pathlib import Path

from transcript_lines import (
    BUILD_STEPS,
    SPEC_STEP,
    deny,
    entries,
    first_step_call,
    typed_commands,
)

REASON = (
    "This session ran craft:spec, so it does not run craft:build, craft:review, "
    "or craft:merge. Run craft:next instead: it starts the build in a new "
    "session. Then end this session."
)


def typed_build_step(transcript: Path) -> bool:
    """Return whether the owner typed a build step anywhere in the session."""
    return any(
        name in BUILD_STEPS
        for entry in entries(transcript)
        for name, _ in typed_commands(entry)
    )


def spec_session(transcript: Path) -> bool:
    """Return whether the session's step is `craft:spec`.

    Its step is its first step call, unless the owner typed a build step.
    """
    first = first_step_call(transcript)
    return (
        first is not None and first[0] == SPEC_STEP and not typed_build_step(transcript)
    )


def main() -> None:
    """Deny a build step Skill call in a spec session."""
    call = json.load(sys.stdin)
    skill = (call.get("tool_input") or {}).get("skill") or ""
    if skill not in BUILD_STEPS:
        return
    transcript = Path(call.get("transcript_path") or "")
    if transcript.is_file() and spec_session(transcript):
        deny(REASON)


if __name__ == "__main__":
    main()
