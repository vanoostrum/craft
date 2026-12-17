# Copyright (C) 2026 Theo van Oostrum
"""`craft shipped`: post the what shipped report on a ticket after its merge.

The run gives the body: `## What changed`, `## Screenshots`, and `## For you`.
The command adds the ticket's `agent` and `criterion` entries of the Decision
log, right before `## For you`, or at the end. It posts the report once: a run
again prints the URL of the report that the ticket already has.
"""

import argparse

import config
import github
import logs
from command import (
    CliError,
    comments,
    github_place,
    issue,
    out,
    post_comment,
    read_body,
    where,
)

HEAD = "🤖 shipped:"
FOR_YOU = "## For you"
# The Decision log kinds that the report lists, each under its heading.
SECTIONS = (
    ("agent", "## Decisions the agent took"),
    ("criterion", "## Adjusted criteria"),
)


def entry_line(entry: logs.Entry, revoked: dict[int, int]) -> str:
    """Return a report line of a Decision log entry, marked when overturned."""
    line = (
        f"- #{entry['n']} · {entry['decision']} · confidence {entry['confidence']}"
        f" · stakes {entry['stakes']}"
    )
    if entry["n"] in revoked:
        line += f" · overturned by #{revoked[entry['n']]}"
    return line


def sections(key: str, held: list[logs.Entry]) -> list[str]:
    """Return a section per kind that has entries of the ticket, else none."""
    revoked = logs.overturned_by(held)
    mine = sorted((e for e in held if e["ticket"].upper() == key), key=lambda e: e["n"])
    found = []
    for kind, heading in SECTIONS:
        lines = [entry_line(e, revoked) for e in mine if e["kind"] == kind]
        if lines:
            found.append("\n".join([heading, "", *lines]))
    return found


def report(head: str, body: str, added: list[str]) -> str:
    """Return the report: the head, then the body with the sections added."""
    parts = body.split("\n")
    stripped = [line.rstrip() for line in parts]
    at = stripped.index(FOR_YOU) if FOR_YOU in stripped else len(parts)
    before = "\n".join(parts[:at]).rstrip("\n")
    after = "\n".join(parts[at:])
    return "\n\n".join(p for p in [head, before, *added, after] if p)


def cmd_shipped(args: argparse.Namespace) -> None:
    """Post the what shipped report once, and print its URL."""
    key = args.key.upper()
    body = read_body(args.body_file)
    cfg = config.read()
    repo, base = github_place(cfg)
    pull = github.merged_pull(repo, base, key)
    if pull is None:
        message = f"no merged PR for {key} into {base}"
        raise CliError(message)
    posted = [c for c in comments(key) if c["body"].startswith(HEAD)]
    if posted:
        out(posted[0]["url"])
        return
    held = logs.read(*where(cfg), logs.DECISION)
    head = f"{HEAD} success — {pull['html_url']}"
    out(post_comment(issue(key), report(head, body, sections(key, held))))
