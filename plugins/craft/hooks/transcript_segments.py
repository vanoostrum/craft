# Copyright (C) 2026 Theo van Oostrum
"""Split a session's main transcript into the segments of `metadata.json`.

The upload hook and the re-process command both run this code, so they compute
the same segments.

Each step call starts a segment. A segment has its step, its ticket, its start
and end time, its tokens per model, its subagents with their own tokens, and
these fields:

- `model`: the model of most of the segment's own replies, each reply counted
  once. A tie goes to the model of the latest reply. `<synthetic>` replies do
  not count. Null without own replies.
- `work_seconds` and `wait_seconds`: craft time and waiting time, rounded to
  one decimal. The main transcript's lines with a `timestamp` are sorted by
  time. Each gap between two lines belongs to the segment running at the later
  line. It is waiting when that line is an incoming message: a
  `queue-operation` `enqueue` line, or a `user` line that is not `isMeta` and
  has no tool result. Any other gap is work. Subagent lines do not count,
  because subagents run inside the main session's time.

- `brief`: for a `brainstorm` or `setup` segment, the `url` in the result of
  a successful `save_document` or `create_document` call of that segment whose
  result `title` starts with `Brief: `. A save that created the document (a
  call without `id`) wins over a save that changed one; else the last save
  wins. Null for other steps, and without such a save.

- The ticket of a segment comes from the step's arguments, such as `ABC-12`,
  or else from the branch name, such as `abc-12/version-endpoint`.
- A spec session, whose first step call is `craft:spec`, splits per ticket.
  Its session ticket is the key in the arguments of that call, else the key
  after `one-shot plan` in a user line before it, else the branch's ticket.
  Its current ticket is the ticket last moved to Specifying (a successful
  `save_issue` or `update_issue` call with that `state`), until it moves to
  another state; else the session ticket. Each change of the current ticket
  starts a `spec` segment at the line of the call's result, and a step call
  without a ticket key gets the current ticket.
- A subagent belongs to the segment whose `Agent` call started it. When the
  transcript does not link the two, it belongs to the segment that was running
  when the subagent wrote its first line.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from transcript_lines import (
    SPEC_STEP,
    blocks,
    entries,
    first_step_call,
    step_calls,
    user_texts,
)

STEP_PREFIX = "craft:"
TICKET_BRANCH = re.compile(r"^([a-z]+)-(\d+)/")
TICKET_KEY = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")
AGENT_TOOLS = {"Agent", "Task"}
MOVE_TOOLS = ("save_issue", "update_issue")
BRIEF_TOOLS = ("save_document", "create_document")
BRIEF_STEPS = {"brainstorm", "setup"}
BRIEF_TITLE = "Brief: "
SPECIFYING = "specifying"
STATE_ID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
ONE_SHOT_PLAN = re.compile(r"one-shot plan ([A-Z][A-Z0-9]*-\d+)\b")
SYNTHETIC_MODEL = "<synthetic>"
USAGE_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)

Tokens = dict[str, dict[str, int]]


def ticket_of(branch: str) -> str | None:
    """Return the ticket key of a ticket branch, or None."""
    match = TICKET_BRANCH.match(branch)
    if match is None:
        return None
    return f"{match.group(1).upper()}-{match.group(2)}"


def add_usage(tokens: Tokens, model: str, usage: dict[str, Any]) -> None:
    """Add one reply's token usage to the totals of its model."""
    totals = tokens.setdefault(model, dict.fromkeys(USAGE_FIELDS, 0))
    for name in USAGE_FIELDS:
        value = usage.get(name)
        if isinstance(value, int):
            totals[name] += value


def usage_by_reply(path: Path) -> dict[str, tuple[str, str, dict[str, Any]]]:
    """Return each reply's timestamp, model, and usage, by message id.

    Claude Code writes one reply as several lines, one per content block, and
    repeats the usage on each. Keying by message id counts each reply once.
    """
    replies: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for number, entry in enumerate(entries(path)):
        message = entry.get("message") or {}
        usage = message.get("usage")
        if entry.get("type") != "assistant" or not isinstance(usage, dict):
            continue
        key = message.get("id") or f"line-{number}"
        replies[key] = (entry.get("timestamp") or "", message.get("model") or "", usage)
    return replies


@dataclass
class Subagent:
    """A subagent transcript and its totals."""

    agent_id: str
    role: str | None
    started_at: str | None
    ended_at: str | None
    tokens: Tokens = field(default_factory=dict)


@dataclass
class Segment:
    """The part of a session that one craft step ran."""

    step: str | None
    ticket: str | None
    started_at: str | None
    ended_at: str | None = None
    tokens: Tokens = field(default_factory=dict)
    subagents: list[Subagent] = field(default_factory=list)
    agent_calls: dict[str, str | None] = field(default_factory=dict)
    replies: dict[str, int] = field(default_factory=dict)
    latest: dict[str, str] = field(default_factory=dict)
    work_seconds: float = 0.0
    wait_seconds: float = 0.0
    craft_version: str | None = None
    created_brief: str | None = None
    changed_brief: str | None = None

    def add_brief(self, tool_input: dict[str, Any], result: dict[str, Any]) -> None:
        """Note a document save of the segment when it saved a brief."""
        title, url = result.get("title"), result.get("url")
        if not (isinstance(title, str) and title.startswith(BRIEF_TITLE)):
            return
        if not isinstance(url, str):
            return
        if "id" in tool_input:
            self.changed_brief = url
        else:
            self.created_brief = url

    @property
    def brief(self) -> str | None:
        """Return the URL of the brief that a brainstorm or setup segment saved."""
        if self.step not in BRIEF_STEPS:
            return None
        return self.created_brief or self.changed_brief

    def add_reply(self, stamp: str, model: str) -> None:
        """Count one of the segment's own replies toward its model."""
        if not model or model == SYNTHETIC_MODEL:
            return
        self.replies[model] = self.replies.get(model, 0) + 1
        self.latest[model] = max(self.latest.get(model, ""), stamp)

    @property
    def model(self) -> str | None:
        """Return the model of most replies; a tie goes to the latest reply."""
        if not self.replies:
            return None
        return max(self.replies, key=lambda m: (self.replies[m], self.latest[m]))


def failed_calls(path: Path) -> set[str]:
    """Return the ids of the tool calls whose result is an error."""
    return {
        str(block.get("tool_use_id"))
        for entry in entries(path)
        for block in blocks(entry)
        if block.get("type") == "tool_result" and block.get("is_error") is True
    }


def spec_session_ticket(
    path: Path, failed: set[str], branch_ticket: str | None
) -> tuple[bool, str | None]:
    """Return whether the session is a spec session, and its session ticket.

    The session ticket is the key in the arguments of the first `craft:spec`
    call, else the key after `one-shot plan` in a user line before it, else the
    branch's ticket.
    """
    first = first_step_call(path, failed)
    if first is None or first[0] != SPEC_STEP:
        return False, None
    found = TICKET_KEY.search(first[1])
    return True, str(found.group(0)) if found else plan_key(
        path, failed
    ) or branch_ticket


def plan_key(path: Path, failed: set[str]) -> str | None:
    """Return the key after `one-shot plan` in a user line before the first step."""
    for entry in entries(path):
        if step_calls(entry, failed):
            return None
        for text in user_texts(entry):
            plan = ONE_SHOT_PLAN.search(text)
            if plan is not None:
                return str(plan.group(1))
    return None


def result_json(block: dict[str, Any]) -> dict[str, Any]:
    """Return a tool result as a JSON object, or {} when it is none."""
    content = block.get("content")
    if isinstance(content, list):
        text = "".join(
            str(part.get("text") or "") for part in content if isinstance(part, dict)
        )
    else:
        text = str(content or "")
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def ticket_key(value: object) -> str | None:
    """Return `value` when it is a ticket key, such as `ABC-12`, or None."""
    return value if isinstance(value, str) and TICKET_KEY.fullmatch(value) else None


def move_of(
    tool_input: dict[str, Any], result: dict[str, Any]
) -> tuple[str, bool] | None:
    """Return the ticket that a call moved, and whether it moved to Specifying.

    Return None when the call names no state, a state id, or no ticket key.
    """
    state = tool_input.get("state")
    if not isinstance(state, str) or STATE_ID.match(state):
        return None
    ticket = ticket_key(tool_input.get("id")) or ticket_key(result.get("id"))
    if ticket is None:
        return None
    return ticket, bool(state.casefold() == SPECIFYING)


@dataclass
class ToolCall:
    """A Linear call that waits for its result, and the segment that made it."""

    name: str
    tool_input: dict[str, Any]
    segment: Segment


@dataclass
class Splitter:
    """Split the main transcript into segments, one line at a time."""

    branch_ticket: str | None
    spec: bool
    session_ticket: str | None
    segments: list[Segment]
    current: str | None = None
    calls: dict[str, ToolCall] = field(default_factory=dict)

    def start(self, step: str, ticket: str | None, stamp: str | None) -> None:
        """Start a segment at a line."""
        self.segments.append(Segment(step, ticket, stamp, stamp))

    def step_call(self, step: str, args: str, stamp: str | None) -> None:
        """Start the segment of a step call; without a key it gets the default."""
        found = TICKET_KEY.search(args)
        default = self.current if self.spec else self.branch_ticket
        self.start(step, found.group(0) if found else default, stamp)

    def tool_use(self, block: dict[str, Any]) -> None:
        """Note an `Agent` call, or a Linear call that may move a ticket or a brief."""
        name = str(block.get("name") or "")
        tool_input = block.get("input") or {}
        if name in AGENT_TOOLS:
            role = tool_input.get("description") or tool_input.get("subagent_type")
            self.segments[-1].agent_calls[str(block.get("id"))] = role
        elif name.endswith(MOVE_TOOLS + BRIEF_TOOLS) and isinstance(tool_input, dict):
            self.calls[str(block.get("id"))] = ToolCall(
                name, tool_input, self.segments[-1]
            )

    def tool_result(self, block: dict[str, Any], stamp: str | None) -> None:
        """Apply the successful result of a Linear call: a brief, or a move."""
        call = self.calls.pop(str(block.get("tool_use_id")), None)
        if call is None or block.get("is_error") is True:
            return
        result = result_json(block)
        if call.name.endswith(BRIEF_TOOLS):
            call.segment.add_brief(call.tool_input, result)
        elif self.spec and len(self.segments) > 1:
            self.move(move_of(call.tool_input, result), stamp)

    def move(self, moved: tuple[str, bool] | None, stamp: str | None) -> None:
        """Follow a ticket move: a new current ticket starts a segment."""
        if moved is None:
            return
        ticket, specifying = moved
        if specifying and ticket != self.current:
            self.current = ticket
            self.start("spec", ticket, stamp)
        elif not specifying and self.session_ticket != ticket == self.current:
            self.current = self.session_ticket
            self.start("spec", self.session_ticket, stamp)


def segment_starts(path: Path, branch_ticket: str | None) -> list[Segment]:
    """Return the segments of the main transcript, with their `Agent` calls."""
    failed = failed_calls(path)
    spec, session_ticket = spec_session_ticket(path, failed, branch_ticket)
    splitter = Splitter(
        branch_ticket=branch_ticket,
        spec=spec,
        session_ticket=session_ticket,
        segments=[Segment(step=None, ticket=branch_ticket, started_at=None)],
        current=session_ticket,
    )
    segments = splitter.segments
    for entry in entries(path):
        stamp = entry.get("timestamp")
        for name, args in step_calls(entry, failed):
            splitter.step_call(name.removeprefix(STEP_PREFIX), args, stamp)
        for block in blocks(entry):
            if block.get("type") == "tool_use":
                splitter.tool_use(block)
            elif block.get("type") == "tool_result":
                splitter.tool_result(block, stamp)
        if stamp:
            segments[-1].started_at = segments[-1].started_at or stamp
            segments[-1].ended_at = stamp
    return segments


def agent_links(path: Path) -> dict[str, str]:
    """Return the `Agent` call id that started each subagent, by agent id."""
    links: dict[str, str] = {}
    for entry in entries(path):
        result = entry.get("toolUseResult")
        agent_id = result.get("agentId") if isinstance(result, dict) else None
        if not agent_id:
            continue
        for block in blocks(entry):
            if block.get("type") == "tool_result" and block.get("tool_use_id"):
                links[str(agent_id)] = str(block["tool_use_id"])
    return links


def segment_at(segments: list[Segment], stamp: str | None) -> Segment:
    """Return the segment that was running at `stamp`."""
    current = segments[0]
    for segment in segments:
        start = segment.started_at
        if stamp is not None and start is not None and start <= stamp:
            current = segment
    return current


def incoming(entry: dict[str, Any]) -> bool:
    """Return whether a line is an incoming message: a queued or typed prompt.

    A `dequeue` line, a tool result, and a skill's `isMeta` text are not.
    """
    if entry.get("type") == "queue-operation":
        return bool(entry.get("operation") == "enqueue")
    return bool(
        entry.get("type") == "user"
        and entry.get("isMeta") is not True
        and not any(block.get("type") == "tool_result" for block in blocks(entry))
    )


def moment(stamp: object) -> datetime | None:
    """Return a transcript timestamp as a time, or None when it is none."""
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp)
    except ValueError:
        return None


def timed_lines(path: Path) -> list[tuple[datetime, str, bool]]:
    """Return the time, timestamp, and incoming flag of each line, in time order.

    Claude Code writes some lines a few milliseconds out of order, so the lines
    are sorted. Lines without a valid `timestamp` are left out.
    """
    lines = []
    for entry in entries(path):
        stamp = entry.get("timestamp")
        time = moment(stamp)
        if time is not None and isinstance(stamp, str):
            lines.append((time, stamp, incoming(entry)))
    return sorted(lines, key=lambda line: line[0])


def add_times(segments: list[Segment], path: Path) -> None:
    """Add each gap between two lines to the segment running at the later line.

    A gap that ends with an incoming message is waiting; any other gap is work.
    """
    lines = timed_lines(path)
    for (before, _, _), (after, stamp, is_incoming) in pairwise(lines):
        segment = segment_at(segments, stamp)
        gap = (after - before).total_seconds()
        if is_incoming:
            segment.wait_seconds += gap
        else:
            segment.work_seconds += gap


def add_replies(segments: list[Segment], transcript: Path) -> None:
    """Add each reply of the main transcript to the segment running at its time."""
    for stamp, model, usage in usage_by_reply(transcript).values():
        segment = segment_at(segments, stamp)
        add_usage(segment.tokens, model, usage)
        segment.add_reply(stamp, model)


def time_span(path: Path) -> tuple[str | None, str | None]:
    """Return the first and the last timestamp of a transcript, or None for each."""
    stamps = sorted(str(e["timestamp"]) for e in entries(path) if e.get("timestamp"))
    return (stamps[0], stamps[-1]) if stamps else (None, None)


def add_subagent(segments: list[Segment], path: Path, links: dict[str, str]) -> None:
    """Add a subagent transcript to the segment whose `Agent` call started it.

    Without a link, it goes to the segment that was running at its first line.
    """
    agent_id = path.stem.removeprefix("agent-")
    first, last = time_span(path)
    call = links.get(agent_id)
    owner = next((s for s in segments if call in s.agent_calls), None)
    owner = owner or segment_at(segments, first)
    role = owner.agent_calls.get(call) if call is not None else None
    subagent = Subagent(agent_id, role, started_at=first, ended_at=last)
    for _, model, usage in usage_by_reply(path).values():
        add_usage(subagent.tokens, model, usage)
    owner.subagents.append(subagent)


def segment_session(transcript: Path, branch_ticket: str | None) -> list[Segment]:
    """Split a session into segments; add the tokens, model, and times of each."""
    segments = segment_starts(transcript, branch_ticket)
    add_times(segments, transcript)
    add_replies(segments, transcript)
    links = agent_links(transcript)
    folder = transcript.with_suffix("")
    for path in sorted(folder.rglob("agent-*.jsonl")) if folder.is_dir() else []:
        add_subagent(segments, path, links)
    return [s for s in segments if s.step is not None or s.tokens or s.subagents]


def segment_json(segment: Segment) -> dict[str, Any]:
    """Return a segment as it goes into `metadata.json`."""
    return {
        "step": segment.step,
        "ticket": segment.ticket,
        "started_at": segment.started_at,
        "ended_at": segment.ended_at,
        "tokens": segment.tokens,
        "subagents": [
            {
                "agent_id": subagent.agent_id,
                "role": subagent.role,
                "started_at": subagent.started_at,
                "ended_at": subagent.ended_at,
                "tokens": subagent.tokens,
            }
            for subagent in segment.subagents
        ],
        "craft_version": segment.craft_version,
        "model": segment.model,
        "work_seconds": round(segment.work_seconds, 1),
        "wait_seconds": round(segment.wait_seconds, 1),
        "brief": segment.brief,
    }


def craft_segments(transcript: Path, branch: str) -> list[Segment] | None:
    """Return the segments of a session on `branch`, or None without a craft step.

    The re-process command calls this too, so both compute the same segments.
    """
    segments = segment_session(transcript, ticket_of(branch))
    if all(segment.step is None for segment in segments):
        return None
    return segments


def metadata_json(  # noqa: PLR0913 - the fields of `metadata.json`.
    *,
    repo: object,
    branch: object,
    session: object,
    segments: list[Segment],
    event: object,
    uploaded_at: object,
) -> str:
    """Return the text of `metadata.json`."""
    metadata = {
        "repo": repo,
        "branch": branch,
        "session_id": session,
        "tickets": sorted({s.ticket for s in segments if s.ticket is not None}),
        "segments": [segment_json(segment) for segment in segments],
        "event": event,
        "uploaded_at": uploaded_at,
    }
    return json.dumps(metadata, indent=2) + "\n"
