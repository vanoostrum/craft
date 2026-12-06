# Copyright (C) 2026 Theo van Oostrum
"""`stacks.py`: the stacks of a ticket, and the stack tables of the audit report.

The script runs as a command, as the audit runs it. The projects, tickets, and
values are made up.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.skill_text import SKILLS

SCRIPT = SKILLS / "audit" / "scripts" / "stacks.py"
CONFIG = """# Craft config

| Key | Value |
|---|---|
| Linear project | `Demo` |
| Stacks | {} |
"""
TWO_STACKS = "`/` → `python-fastapi`, `web/` → `nextjs`"
START = "2026-12-01T00:00:00Z"
END = "2026-12-08T00:00:00Z"

type Json = dict[str, Any]


def run(*args: str | Path) -> subprocess.CompletedProcess[str]:
    """Run `stacks.py` with arguments."""
    return subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
    )


def output(*args: str | Path) -> str:
    """Run `stacks.py`, check that it passed, and return its output."""
    done = run(*args)
    assert done.returncode == 0, done.stderr
    return done.stdout


def write(tmp_path: Path, name: str, content: object) -> Path:
    """Write a file, as JSON unless it is text, and return its path."""
    path = tmp_path / name
    text = content if isinstance(content, str) else json.dumps(content)
    path.write_text(text, encoding="utf-8")
    return path


def stacks(tmp_path: Path, config: str, files: list[str]) -> list[str]:
    """Return the stacks that `stacks.py of` prints for a ticket."""
    craft_md = write(tmp_path, "craft.md", config)
    printed = output("of", craft_md, write(tmp_path, "files.json", files))
    return [str(stack) for stack in json.loads(printed)]


def table(text: str) -> list[dict[str, str]]:
    """Return the data rows of the printed table, keyed by column."""
    lines = [line for line in text.splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in lines[0].strip("|").split("|")]
    return [
        dict(zip(names, (c.strip() for c in line.strip("|").split("|")), strict=True))
        for line in lines[2:]
    ]


# Criterion 8: the stacks of a ticket.


def test_each_file_takes_the_longest_stacks_path(tmp_path: Path) -> None:
    """Review focus 5: files in two stacks give both, each once."""
    out = stacks(
        tmp_path,
        CONFIG.format(TWO_STACKS),
        ["app/main.py", "web/page.tsx", "web/app/layout.tsx", "README.md"],
    )
    assert out == ["nextjs", "python-fastapi"]


def test_a_file_under_no_path_is_none(tmp_path: Path) -> None:
    """Only `web/` has a profile: other files count as `none`."""
    config = CONFIG.format("`web/` → `nextjs`")
    assert stacks(tmp_path, config, ["web/a.tsx", "api/main.py"]) == [
        "nextjs",
        "none",
    ]


@pytest.mark.parametrize(
    "config",
    [CONFIG.format("none"), CONFIG.replace("| Stacks | {} |\n", "")],
    ids=["none", "missing"],
)
def test_stacks_none_or_missing_is_none(tmp_path: Path, config: str) -> None:
    """Review focus 4: a project with `Stacks` `none`, such as craft."""
    assert stacks(tmp_path, config, ["a.py", "docs/b.md"]) == ["none"]


def test_craft_itself_has_stacks_none(tmp_path: Path) -> None:
    """The repo's own `.claude/craft.md` gives `none` for every file."""
    config = (SKILLS.parents[2] / ".claude" / "craft.md").read_text(encoding="utf-8")
    assert stacks(tmp_path, config, ["plugins/craft/skills/audit/SKILL.md"]) == ["none"]


# Criterion 9: the Per stack table.


def measures(rounds: float | None, failed: int | None, lens: int | None) -> Json:
    """Return the measures of one ticket for the Review rubric."""
    return {
        "Findings rounds": {
            "Rounds until PASS": rounds,
            "Blocking per round": None if rounds is None else 0,
            "Failed round 1": failed,
            "Five or more rounds": None if rounds is None else 0,
        },
        "Finding labels": {"spec": None if lens is None else 0, "lens": lens},
    }


def ticket(number: int, ticket_stacks: list[str], review: Json | str) -> Json:
    """Return one audited ticket with its stacks."""
    return {
        "project": "Demo",
        "ticket": f"CRAFT-{number}",
        "pr": number,
        "stacks": ticket_stacks,
        "rubrics": {"review": review},
    }


def judged(found: Json) -> Json:
    """Return a ticket's Review rubric results with these measures."""
    return {"craft_version": "2.11.0", "checks": {}, "measures": found}


def per_stack(tmp_path: Path, tickets: list[Json]) -> list[dict[str, str]]:
    """Return the rows of `stacks.py table`, keyed by column."""
    audit = write(tmp_path, "audit.json", {"rubrics": ["review"], "tickets": tickets})
    return table(output("table", audit))


def test_one_row_per_stack_with_its_tickets(tmp_path: Path) -> None:
    """Review focus 5: a ticket with two stacks counts in both rows."""
    rows = per_stack(
        tmp_path,
        [
            ticket(1, ["nextjs", "python-fastapi"], judged(measures(1, 0, 2))),
            ticket(2, ["python-fastapi"], judged(measures(4, 1, 1))),
        ],
    )
    assert [(r["Stack"], r["Tickets"]) for r in rows] == [
        ("nextjs", "1"),
        ("python-fastapi", "2"),
    ]
    fastapi = rows[1]
    assert fastapi["Findings rounds: Rounds until PASS"] == "2.50"
    assert fastapi["Findings rounds: Failed round 1"] == "0.50"
    assert fastapi["Finding labels: lens"] == "1.50"


def test_a_median_value_stays_a_median(tmp_path: Path) -> None:
    """Blocking per round has no `Aggregate:` mean: the median of 0, 0, 3."""
    found = [measures(1, 0, 0) for _ in range(3)]
    found[2]["Findings rounds"]["Blocking per round"] = 3
    rows = per_stack(
        tmp_path, [ticket(n, ["none"], judged(m)) for n, m in enumerate(found)]
    )
    assert rows[0]["Findings rounds: Blocking per round"] == "0"


def test_a_value_counts_only_tickets_with_data(tmp_path: Path) -> None:
    """Review focus 3: a ticket with no label data does not pull the mean down."""
    rows = per_stack(
        tmp_path,
        [
            ticket(1, ["none"], judged(measures(1, 0, 4))),
            ticket(2, ["none"], judged(measures(3, 1, None))),
        ],
    )
    assert rows[0]["Tickets"] == "2"
    assert rows[0]["Finding labels: lens"] == "4"
    assert rows[0]["Findings rounds: Rounds until PASS"] == "2"


def test_every_craft_ticket_counts_under_none(tmp_path: Path) -> None:
    """Review focus 4: a project with `Stacks` `none` has one row, `none`."""
    rows = per_stack(
        tmp_path,
        [ticket(n, ["none"], judged(measures(1, 0, 0))) for n in (1, 2, 3)],
    )
    assert [(r["Stack"], r["Tickets"]) for r in rows] == [("none", "3")]


def test_a_ticket_not_in_this_phase_counts_nowhere(tmp_path: Path) -> None:
    """A plan ticket, which the Review rubric does not judge."""
    rows = per_stack(
        tmp_path,
        [
            ticket(1, ["none"], judged(measures(1, 0, 0))),
            ticket(2, ["nextjs"], "not in this phase"),
        ],
    )
    assert [r["Stack"] for r in rows] == ["none"]


def test_no_ticket_judged_says_so(tmp_path: Path) -> None:
    """The table heading, and a line that no ticket was judged."""
    audit = write(tmp_path, "audit.json", {"rubrics": ["review"], "tickets": []})
    out = output("table", audit)
    assert out.startswith("| Stack | Tickets |")
    assert "No tickets judged." in out


def test_a_ticket_without_stacks_fails(tmp_path: Path) -> None:
    """`audit.json` must hold the stacks of each ticket."""
    found = ticket(1, ["none"], judged(measures(1, 0, 0)))
    del found["stacks"]
    audit = write(tmp_path, "audit.json", {"rubrics": ["review"], "tickets": [found]})
    done = run("table", audit)
    assert done.returncode == 2  # noqa: PLR2004 - the error exit code.
    assert "CRAFT-1 has no stacks" in done.stderr


# Criterion 10: the Rule change tickets table.


def issue(
    title: str, state: str = "Backlog", created: str = "2026-12-02T09:00:00Z"
) -> Json:
    """Return one ticket of the CRAFT team."""
    return {"title": title, "state": state, "createdAt": created, "project": "Craft"}


def rule_tickets(tmp_path: Path, issues: list[Json]) -> list[dict[str, str]]:
    """Return the rows of `stacks.py tickets`, keyed by column."""
    path = write(tmp_path, "issues.json", issues)
    return table(output("tickets", path, START, END))


def test_four_kinds_by_title(tmp_path: Path) -> None:
    """One row per kind and stack or project, in kind order."""
    rows = rule_tickets(
        tmp_path,
        [
            issue("Change profiles/nextjs.md rule **One fetch per page**"),
            issue("Change profiles/nextjs.md rule **No client state**", "Done"),
            issue("Write the swift-ios profile"),
            issue("Change engineering.md rule **Catch narrowly**", "Canceled"),
            issue("Change docs/engineering.md rule **Use uv**") | {"project": "LibRag"},
            issue("Count finding labels and profile tickets in the audit"),
        ],
    )
    assert [tuple(r.values()) for r in rows] == [
        ("profile rule", "nextjs", "2", "1"),
        ("new profile", "swift-ios", "1", "1"),
        ("shared rule", "—", "1", "0"),
        ("project rule", "LibRag", "1", "1"),
    ]
    assert list(rows[0]) == ["Kind", "Stack or project", "Created in window", "Open"]


def test_created_counts_only_the_window_and_open_counts_now(tmp_path: Path) -> None:
    """A ticket from before the window is still open now."""
    rows = rule_tickets(
        tmp_path,
        [
            issue("Write the nestjs profile", created="2026-11-20T09:00:00Z"),
            issue("Write the nestjs profile", "In Review", "2026-12-07T23:59:59Z"),
            issue("Write the nestjs profile", "Todo", "2026-12-08T00:00:01Z"),
        ],
    )
    assert [tuple(r.values()) for r in rows] == [("new profile", "nestjs", "1", "3")]


def test_no_rule_change_tickets_says_so(tmp_path: Path) -> None:
    """The table still shows, with a line that there are none."""
    path = write(tmp_path, "issues.json", [issue("Plan: Technical code review")])
    out = output("tickets", path, START, END)
    assert out.startswith("| Kind | Stack or project | Created in window | Open |")
    assert "No rule change tickets." in out
