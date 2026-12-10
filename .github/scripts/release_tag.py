# Copyright (C) 2026 Theo van Oostrum
"""Tag `main` as `v<version>` from the craft `plugin.json`, once per version.

Usage: `python3 .github/scripts/release_tag.py`, in a checkout of `main`.

It reads `version` from `plugins/craft/.claude-plugin/plugin.json`. When
`origin` has no tag `v<version>`, it tags `HEAD` and pushes the tag. When the
tag exists, it leaves it as it is: the tag stays on the commit that released
that version, also after a later merge without a bump. A version that is not
`X.Y.Z` fails without a tag.
"""

import json
import sys
from pathlib import Path

# The release script owns the version facts, and the metric report the git runner.
sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / ".claude/skills/release/scripts")
)
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / ".claude/skills/project-verify/scripts"),
)
from metric_report import git
from release_prep import PLUGIN_JSON, Version, has_tag


def main() -> int:
    """Tag `HEAD` with the plugin version, unless that tag exists."""
    text = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))["version"]
    version = Version.parse(text)
    if version is None:
        print(f"{PLUGIN_JSON} has version {text!r}, not X.Y.Z. No tag.")  # noqa: T201 - the reason is the job log.
        return 1
    if has_tag(version):
        print(f"{version.tag} already exists. No new tag.")  # noqa: T201 - the result is the job log.
        return 0
    git("tag", version.tag, "HEAD")
    git("push", "origin", f"refs/tags/{version.tag}")
    print(f"Tagged {git('rev-parse', 'HEAD')} as {version.tag}.")  # noqa: T201 - the result is the job log.
    return 0


if __name__ == "__main__":
    sys.exit(main())
