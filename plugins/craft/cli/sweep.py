# Copyright (C) 2026 Theo van Oostrum
"""`craft sweep`: the part of `craft:sweep` that needs no judgement.

It reads the `open` entries of the Findings log and marks the ones whose fate
is known: `fixed` when the fix ticket is Done, and `dropped` when the fix ticket
is canceled or the source PR closed without a merge. Each drop gets an `agent`
entry in the Decision log. It skips an entry whose fix ticket or source PR is
still open, and returns the rest for the skill to weigh. It also says whether a
project merge approval is in force. A rerun finds the marked entries closed,
so it marks and logs nothing twice.
"""

import argparse
import re
from typing import Any

import config
import github
import logs
from command import issue, show, where

DONE_TYPE = "completed"
CANCELED_TYPE = "canceled"
# The PR of a source: a GitHub PR URL, anywhere in the field.
PULL_URL = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/(\d+)")

type Fate = tuple[str, str | None, str]


def fix_fate(key: str) -> Fate:
    """Return what the fix ticket says: `mark` with a status, or `skip`; and why."""
    state = issue(key)["state"]
    if state["type"] == DONE_TYPE:
        return "mark", "fixed", f"fix ticket {key} is Done"
    if state["type"] == CANCELED_TYPE:
        return "mark", "dropped", f"fix ticket {key} was canceled"
    return "skip", None, f"fix ticket {key} is in {state['name']}"


def source_fate(source: str) -> Fate | None:
    """Return what the source PR says, or None to weigh the entry."""
    found = PULL_URL.search(source)
    if found is None:
        return None
    url = found[0]
    pull = github.api("GET", f"repos/{found[1]}/pulls/{found[2]}")
    if pull["state"] == "open":
        return "skip", None, f"source PR {url} is open"
    if not pull["merged_at"]:
        return "mark", "dropped", f"source PR {url} closed without a merge"
    return None


def drop_decision(n: int, reason: str) -> dict[str, str]:
    """Return the Decision log `agent` entry of a drop that the sweep marked."""
    return {
        "ticket": f"{logs.FINDING.title} #{n}",
        "kind": "agent",
        "decision": f"dropped: {reason}",
        "confidence": "high",
        "stakes": "low",
    }


def cmd_sweep(_: argparse.Namespace) -> None:
    """Mark the entries with a known fate; print them, the skips, and the rest."""
    place = where(config.read())
    project = place[1]
    approved = any(e["ticket"] == project for e in logs.approvals(place))
    found: dict[str, Any] = {
        "merge_approval": approved,
        "marked": [],
        "weigh": [],
        "skipped": [],
    }
    for entry in logs.read(*place, logs.FINDING):
        if entry["status"] != logs.OPEN:
            continue
        n = entry["n"]
        fate = fix_fate(entry["fix"]) if entry["fix"] else source_fate(entry["source"])
        if fate is None:
            found["weigh"].append(entry)
            continue
        action, status, reason = fate
        if action == "skip":
            found["skipped"].append({"n": n, "reason": reason})
            continue
        logs.change(place, n, {"status": str(status)})
        if status == "dropped":
            logs.append(place, logs.DECISION, drop_decision(n, reason))
        found["marked"].append({"n": n, "status": status, "reason": reason})
    show(found)
