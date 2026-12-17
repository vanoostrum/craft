# Copyright (C) 2026 Theo van Oostrum
"""The `Decision log` and the `Findings log`: Linear documents in the project.

Each entry is one bullet `- #<n> · <date> · ...`, in the formats of
`docs/adr/0020`. A write reads the log right before it and again after it, and
when its entry is missing or another entry has its number, it renumbers and
writes again, up to REWRITES times. A change of a Findings log entry, its
status or its fix key, checks the entry the same way.

A Findings log entry ends with `fix <KEY>`, the key of its fix ticket, or
`fix none`. An entry written before that field reads as `fix none`, and the
CLI writes the field when it changes the entry.

Linear rewrites Markdown when it stores a document: it turns a URL or a file
name such as `a.py` into a link, escapes some characters, turns `_x_` into
`*x*`, and writes `* ` bullets. A read takes Linear's own links and its
escapes out of each field, and keeps a link that the writer typed. A check
compares entries by `same()`, which also ignores the emphasis marks.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from linear import gql, unescape

SEP = " · "
ENTRY = re.compile(r"^\s*[-*] #(\d+) · (.*)$")
# A Markdown link, with or without `<>` around its target.
LINK = re.compile(r"\[([^\]]*)\]\(<?([^)>]*)>?\)")
# The schemes that Linear puts before a URL or a host-like word that it links.
SCHEMES = re.compile(r"^(?:https?://|mailto:)")
# The marks that Linear may add, drop, or swap in stored text.
MARKS = re.compile(r"[*_\\\s]")
REWRITES = 3
LEVELS = ("low", "medium", "high")
KINDS = ("answer", "agent", "criterion", "overturned", "merge approval")
MERGE_APPROVAL = "merge approval"
NOT_APPLICABLE = "n/a"
STATUSES = ("open", "fixed", "dropped")
OPEN = "open"
# The value of a field that holds no key, such as `fix none`.
NONE = "none"
LOG_QUERY = (
    "query Log($team: String!, $project: String!, $title: String!) { "
    "projects(first: 5, filter: { name: { eq: $project }, "
    "accessibleTeams: { some: { key: { eq: $team } } } }) { nodes { id "
    "documents(first: 50, filter: { title: { eq: $title } }) "
    "{ nodes { id title content createdAt } } } } }"
)

type Entry = dict[str, Any]


class LogError(Exception):
    """A log write or read was refused."""


@dataclass(frozen=True)
class Log:
    """A log: its document title, and its fields after the number and the date."""

    title: str
    fields: tuple[str, ...]
    # A field written with a word before its value, such as `confidence high`.
    prefixes: tuple[tuple[str, str], ...] = ()
    # A last field that a line written before it lacks. It reads as None, as
    # its value `none` does.
    late: str | None = None

    def parse(self, line: str) -> Entry | None:
        """Return the entry of a line with named fields, or None for another line."""
        match = ENTRY.match(line)
        if match is None:
            return None
        parts = [plain(part) for part in match.group(2).split(SEP)]
        if self.late is not None and len(parts) == len(self.fields):
            parts.append(self.prefix(self.late) + NONE)
        if len(parts) != 1 + len(self.fields):
            return None
        entry: Entry = {"n": int(match.group(1)), "date": parts[0]}
        entry.update(zip(self.fields, parts[1:], strict=True))
        for field, prefix in self.prefixes:
            if not entry[field].startswith(prefix):
                return None
            entry[field] = entry[field].removeprefix(prefix)
        if self.late is not None and entry[self.late] == NONE:
            entry[self.late] = None
        return entry

    def prefix(self, field: str) -> str:
        """Return the word written before a field's value, or nothing."""
        return dict(self.prefixes).get(field, "")

    def text(self, entry: Entry) -> str:
        """Return an entry's text after its number, as it is written."""
        parts = [self.prefix(f) + (entry.get(f) or NONE) for f in self.fields]
        return SEP.join([str(entry["date"]), *parts])


DECISION = Log(
    "Decision log",
    ("ticket", "kind", "decision", "confidence", "stakes"),
    (("confidence", "confidence "), ("stakes", "stakes ")),
)
FINDING = Log(
    "Findings log",
    ("source", "status", "label", "what", "fix"),
    (("fix", "fix "),),
    late="fix",
)
LOGS = {"decision": DECISION, "finding": FINDING}


def plain(text: str) -> str:
    """Return a field as written, without the links and escapes Linear adds.

    Linear links a URL or a host-like word to itself. A link to another target
    is the writer's, and stays, without `<>` around its target.
    """
    return unescape(LINK.sub(unlink, text))


def unlink(link: re.Match[str]) -> str:
    """Return a link's text when Linear made the link, else the link."""
    text, target = str(link[1]), str(link[2])
    if SCHEMES.sub("", target) in {text, SCHEMES.sub("", text)}:
        return text
    return f"[{text}]({target})"


def same(one: str, other: str) -> bool:
    """Return whether two entry texts match, apart from Linear's rewrites."""
    return MARKS.sub("", plain(one)) == MARKS.sub("", plain(other))


def named(decision: str) -> set[int]:
    """Return the entry numbers `#<n>` that an `overturned` decision names."""
    return {int(n) for n in re.findall(r"#(\d+)", decision)}


def overturned_by(held: list[Entry]) -> dict[int, int]:
    """Return each overturned entry number with the first later entry that names it.

    An `overturned` entry revokes each earlier entry that it names.
    """
    found: dict[int, int] = {}
    for e in sorted(held, key=lambda e: e["n"]):
        if e["kind"] == "overturned":
            for n in named(e["decision"]):
                if n < e["n"]:
                    found.setdefault(n, e["n"])
    return found


def check_fields(values: dict[str, str]) -> None:
    """Refuse an empty field, and `·` or a newline in a field."""
    for name, text in values.items():
        if not text.strip():
            message = f"--{name} is empty"
            raise LogError(message)
        if "·" in text or "\n" in text or "\r" in text:
            message = f"--{name} holds `·` or a newline"
            raise LogError(message)


def entries(log: Log, lines: list[str]) -> list[Entry]:
    """Return the entries of a log's lines, skipping the other lines."""
    return [e for e in map(log.parse, lines) if e is not None]


@dataclass
class Document:
    """A log as Linear holds it: its project, and its document if there is one."""

    project_id: str
    id: str | None
    lines: list[str]


def find(team: str, project: str, log: Log) -> Document:
    """Read the oldest document of the log's title in the project."""
    variables = {"team": team, "project": project, "title": log.title}
    projects = gql(LOG_QUERY, variables)["projects"]["nodes"]
    if not projects:
        message = f"no Linear project {project} in team {team}"
        raise LogError(message)
    documents = sorted(projects[0]["documents"]["nodes"], key=lambda d: d["createdAt"])
    if not documents:
        return Document(projects[0]["id"], None, [])
    oldest = documents[0]
    return Document(
        projects[0]["id"], oldest["id"], str(oldest["content"] or "").splitlines()
    )


def save(document: Document, log: Log, lines: list[str]) -> None:
    """Write the log's lines: a new document, or new content of the existing one."""
    content = "\n".join(lines)
    if document.id is None:
        gql(
            "mutation CreateDocument($input: DocumentCreateInput!) "
            "{ documentCreate(input: $input) { success } }",
            {
                "input": {
                    "title": log.title,
                    "content": content,
                    "projectId": document.project_id,
                }
            },
        )
    else:
        gql(
            "mutation UpdateDocument($id: String!, $input: DocumentUpdateInput!) "
            "{ documentUpdate(id: $id, input: $input) { success } }",
            {"id": document.id, "input": {"content": content}},
        )


def read(team: str, project: str, log: Log) -> list[Entry]:
    """Return the entries of a log; none when it is missing."""
    return entries(log, find(team, project, log).lines)


def append(
    where: tuple[str, str],
    log: Log,
    values: dict[str, str],
    check: Callable[[list[Entry]], None] | None = None,
) -> int:
    """Append an entry under a number that no other entry has, and return it.

    `where` is the team key and the project name, and the date is today's in
    UTC. `check` sees the entries before the first write, and raises LogError
    to refuse it.
    """
    text = log.text({"date": datetime.now(UTC).date().isoformat(), **values})
    n = 0
    for attempt in range(1 + REWRITES):
        document = find(*where, log)
        # A rewrite first takes out this run's entry under its old number.
        lines = [line for line in document.lines if not ours(log, line, n, text)]
        if attempt == 0 and check is not None:
            check(entries(log, lines))
        n = max((int(e["n"]) for e in entries(log, lines)), default=0) + 1
        save(document, log, [*lines, f"- #{n}{SEP}{text}"])
        if alone(where, log, n, text):
            return n
    message = f"{log.title}: entry #{n} ({text}) has no number of its own"
    raise LogError(message)


def alone(where: tuple[str, str], log: Log, n: int, text: str) -> bool:
    """Read the log again: return whether entry `#<n>` is this text, and only it."""
    held = [log.text(e) for e in read(*where, log) if e["n"] == n]
    return len(held) == 1 and same(held[0], text)


def ours(log: Log, line: str, n: int, text: str) -> bool:
    """Return whether a line is entry `#<n>` with this text."""
    entry = log.parse(line)
    return entry is not None and int(entry["n"]) == n and same(log.text(entry), text)


def finding(lines: list[str], n: int) -> tuple[int, Entry]:
    """Return the index and the entry of Findings log entry `#<n>`, or refuse."""
    for index, line in enumerate(lines):
        entry = FINDING.parse(line)
        if entry is not None and entry["n"] == n:
            return index, entry
    message = f"{FINDING.title} has no entry #{n}"
    raise LogError(message)


def change(
    where: tuple[str, str],
    n: int,
    values: dict[str, str],
    check: Callable[[Entry], None] | None = None,
) -> None:
    """Rewrite fields of Findings log entry `#<n>`, and check that they hold.

    `check` sees the entry before the first write, and raises LogError to
    refuse it.
    """
    for attempt in range(1 + REWRITES):
        document = find(*where, FINDING)
        lines = list(document.lines)
        index, entry = finding(lines, n)
        if attempt == 0 and check is not None:
            check(entry)
        bullet = lines[index][: lines[index].index("#")]
        lines[index] = f"{bullet}#{n}{SEP}{FINDING.text({**entry, **values})}"
        save(document, FINDING, lines)
        held = finding(find(*where, FINDING).lines, n)[1]
        if all(held[k] == v for k, v in values.items()):
            return
    wanted = ", ".join(f"{k} {v}" for k, v in values.items())
    message = f"{FINDING.title}: entry #{n} does not hold {wanted}"
    raise LogError(message)


def approvals(where: tuple[str, str]) -> list[Entry]:
    """Return the merge approval entries that no later `overturned` entry names."""
    held = read(*where, DECISION)
    revoked = overturned_by(held)
    return [e for e in held if e["kind"] == MERGE_APPROVAL and e["n"] not in revoked]


def project_approved(where: tuple[str, str]) -> bool:
    """Return whether a merge approval entry for the project is in force.

    `where` is the team key and the project name. An entry for a ticket key
    does not count.
    """
    return any(e["ticket"] == where[1] for e in approvals(where))
