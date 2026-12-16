# Copyright (C) 2026 Theo van Oostrum
"""`linear_team.py` creates or completes the Linear team and project for craft.

The fake Linear of `tests/cli_fakes.py` stands in for Linear, so the tests can
read what the script made.
"""

import os
import subprocess
from http import HTTPStatus
from typing import Any

from tests.cli_fakes import CRAFT_STATES, LINEAR_DEFAULT_STATES, FakeLinear
from tests.skill_text import (
    LINEAR_TEAM,
    README,
    SKILLS,
    numbered_step,
    rules_bullet,
    run_python,
    skill,
)

STARTED_ORDER = ["Specifying", "Ready to build", "Building", "In Review", "Needs human"]


def run(
    url: str, *args: str, key: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the script against the fake Linear."""
    env = {k: v for k, v in os.environ.items() if k != "LINEAR_API_KEY"}
    env["LINEAR_API_URL"] = url
    if key is not None:
        env["LINEAR_API_KEY"] = key
    return run_python(LINEAR_TEAM, *args, env=env)


def started_order(team: dict[str, Any]) -> list[str]:
    """Return the names of the team's started states, in board order."""
    started = [s for s in team["states"] if s["type"] == "started"]
    return [s["name"] for s in sorted(started, key=lambda s: s["position"])]


def test_creates_a_team_with_the_craft_states_and_the_ui_label(
    linear: tuple[FakeLinear, str],
) -> None:
    """A new key gets a team with exactly the craft states, in order, and `ui`."""
    fake, url = linear
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode == 0, result.stderr
    team = fake.team("ABC")
    assert {s["name"]: s["type"] for s in team["states"]} == CRAFT_STATES
    assert started_order(team) == STARTED_ORDER
    assert team["labels"] == ["ui"]
    assert team["projects"] == ["Abc app"]
    assert "ABC" in result.stdout


def test_completes_an_existing_team_and_keeps_its_states(
    linear: tuple[FakeLinear, str],
) -> None:
    """An existing team keeps what it has and gets what craft still misses."""
    fake, url = linear
    fake.add_team("ABC", [*LINEAR_DEFAULT_STATES, ("QA", "started")])
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode == 0, result.stderr
    team = fake.team("ABC")
    names = {s["name"] for s in team["states"]}
    assert set(CRAFT_STATES) <= names
    assert "QA" in names
    assert "In Progress" not in names
    assert [s["name"] for s in team["states"]].count("Specifying") == 1
    assert started_order(team)[:2] == ["Specifying", "Ready to build"]
    assert "CreateTeam" not in fake.mutations


def test_leaves_reserved_states_alone(linear: tuple[FakeLinear, str]) -> None:
    """A team whose reserved states are out of craft's order still completes."""
    fake, url = linear
    fake.add_team("ABC", list(reversed(LINEAR_DEFAULT_STATES)))
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode == 0, result.stderr
    assert started_order(fake.team("ABC")) == STARTED_ORDER


def test_keeps_the_team_s_own_backlog_state(linear: tuple[FakeLinear, str]) -> None:
    """A team with a backlog state under its own name gets no second one."""
    fake, url = linear
    fake.add_team("ABC", [("Triage", "backlog"), *LINEAR_DEFAULT_STATES[1:]])
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode == 0, result.stderr
    names = [s["name"] for s in fake.team("ABC")["states"]]
    assert "Triage" in names
    assert "Backlog" not in names


def test_an_http_error_shows_linear_s_message(
    linear: tuple[FakeLinear, str],
) -> None:
    """Linear answers some errors with HTTP 400; the owner reads the message."""
    fake, url = linear
    fake.http_status = HTTPStatus.BAD_REQUEST
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode != 0
    assert "Query too complex" in result.stderr
    assert "Traceback" not in result.stderr


def test_a_refused_key_says_where_to_set_it(linear: tuple[FakeLinear, str]) -> None:
    """Without a valid key, the message says how to give the script one."""
    fake, url = linear
    fake.http_status = HTTPStatus.UNAUTHORIZED
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode != 0
    assert "LINEAR_API_KEY" in result.stderr
    assert "api.linear.app" in result.stderr


def test_adds_a_second_project_to_a_shared_team(
    linear: tuple[FakeLinear, str],
) -> None:
    """One team holds many projects: a new project joins the existing team."""
    fake, url = linear
    run(url, "ABC", "Abc team", "Abc app")
    fake.mutations.clear()
    result = run(url, "ABC", "Abc team", "Other app")
    assert result.returncode == 0, result.stderr
    assert fake.team("ABC")["projects"] == ["Abc app", "Other app"]
    assert fake.mutations == ["CreateProject"]


def test_a_second_run_changes_nothing(linear: tuple[FakeLinear, str]) -> None:
    """The script is safe to run again: a complete team gets no writes."""
    fake, url = linear
    run(url, "ABC", "Abc team", "Abc app")
    fake.mutations.clear()
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode == 0, result.stderr
    assert fake.mutations == []


def test_a_plan_limit_fails_with_linear_s_message(
    linear: tuple[FakeLinear, str],
) -> None:
    """When Linear refuses a new team, the owner reads why."""
    fake, url = linear
    fake.team_limit = 0
    result = run(url, "ABC", "Abc team", "Abc app")
    assert result.returncode != 0
    assert "limit of teams" in result.stderr


def test_sends_linear_api_key_when_set(linear: tuple[FakeLinear, str]) -> None:
    """In a terminal, `LINEAR_API_KEY` authenticates; in the cloud, the proxy does."""
    fake, url = linear
    run(url, "ABC", "Abc team", "Abc app", key="lin_api_test")
    assert set(fake.auth) == {"lin_api_test"}


def test_setup_creates_the_team_before_asking_the_owner() -> None:
    """Setup runs the script, and only an unmade team stays on the owner's list."""
    where = numbered_step(skill("setup"), "Where craft works.")
    assert "scripts/linear_team.py" in where
    assert "the Linear team" not in numbered_step(skill("setup"), "Owner checklist.")
    assert "api.linear.app" in README.read_text(encoding="utf-8")


def test_one_linear_project_per_project() -> None:
    """Briefs, plans, and tickets live in the Linear project from the config."""
    rules = skill("rules")
    assert "| Linear project |" in rules
    assert "Linear project from the config" in numbered_step(
        skill("brainstorm"), "Write the brief."
    )
    assert "as a Linear document in the Linear project" in numbered_step(
        skill("plan"), "Write the plan"
    )
    assert "sub-issue of the plan ticket" in skill("plan")
    assert "Create a Linear project for" not in skill("brainstorm")
    assert "Create a Linear project named" not in skill("setup")


def test_no_step_reads_a_plan_from_the_plan_ticket() -> None:
    """The plan is a `Plan: <name>` document, not a `## Plan` ticket section."""
    for path in SKILLS.rglob("*.md"):
        assert "## Plan`" not in path.read_text(encoding="utf-8"), path


def test_several_plans_share_one_linear_project() -> None:
    """Several plans share one Linear project, and old projects get the key."""
    nxt = skill("next")
    assert "ticket's plan document" in nxt
    assert "For each open plan ticket" in nxt
    assert "`<plan name>: <milestone>`" in skill("plan")
    assert "no `Linear project` key" in skill("rules")
    assert "Upgrade to 2.3" in README.read_text(encoding="utf-8")


def test_a_step_refuses_a_ticket_of_another_project() -> None:
    """In a shared team, a step checks the ticket's Linear project first."""
    rule = rules_bullet("One project's tickets")
    assert "Linear project from the config" in rule
    assert "stop and tell the owner" in rule
