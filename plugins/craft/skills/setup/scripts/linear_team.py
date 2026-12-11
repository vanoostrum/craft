#!/usr/bin/env python3
# Copyright (C) 2026 Theo van Oostrum
"""Create or complete the Linear team and the Linear project of a craft project.

Usage: linear_team.py <TEAM KEY> <team name> <project name>

The team gets the craft states and the `ui` label, and the project is created
in the team if it is missing. One team holds many projects. A team that exists keeps
its own states and labels, and gets only what craft still misses. A second
run changes nothing.

In a cloud session, the proxy adds the Linear API key: the cloud environment
has a network secret for `api.linear.app`. In a terminal, set `LINEAR_API_KEY`.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

URL = os.environ.get("LINEAR_API_URL", "https://api.linear.app/graphql")
# The cloud proxy replaces this value with the real key.
PLACEHOLDER_KEY = "set-by-the-cloud-proxy"

# Each craft state, its Linear type, and its color.
STATES = [
    ("Backlog", "backlog", "#bec2c8"),
    ("Todo", "unstarted", "#e2e2e2"),
    ("Specifying", "started", "#f2c94c"),
    ("Ready to build", "started", "#4cb782"),
    ("Building", "started", "#4cb782"),
    ("In Review", "started", "#bb87fc"),
    ("Needs human", "started", "#eb5757"),
    ("Done", "completed", "#5e6ad2"),
    ("Canceled", "canceled", "#95a2b3"),
    ("Duplicate", "duplicate", "#95a2b3"),
]
# A new Linear team has "In Progress"; craft calls that state "Specifying".
RENAMED = {"In Progress": "Specifying"}
# Craft does not use these types itself: a team that has a state of the type,
# under any name, keeps it and gets no second one.
OWN_NAME_TYPES = {"backlog", "canceled", "duplicate"}
KEY_HINT = (
    "Linear needs an API key. In a cloud session, add a network secret for "
    "api.linear.app (header Authorization, the key without Bearer). "
    "In a terminal, set LINEAR_API_KEY."
)
UI_LABEL = {
    "name": "ui",
    "color": "#2f5d50",
    "description": "Adds or changes a screen.",
}


class LinearError(Exception):
    """Linear refused a request."""


def say(line: str) -> None:
    """Tell the caller what changed."""
    sys.stdout.write(line + "\n")


def send(request: urllib.request.Request) -> dict[str, Any]:
    """Send a request to Linear; return its JSON, or an error list on a failure."""
    try:
        with urllib.request.urlopen(request) as response:  # noqa: S310 - fixed host.
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            out: dict[str, Any] = json.load(error)
        except ValueError:
            out = {"errors": [{"message": f"HTTP {error.code} {error.reason}"}]}
        if error.code == 401:  # noqa: PLR2004 - HTTP Unauthorized.
            out.setdefault("errors", []).append({"message": KEY_HINT})
        return out
    except urllib.error.URLError as error:
        return {"errors": [{"message": f"cannot reach Linear: {error.reason}"}]}


def error_message(errors: list[dict[str, Any]]) -> str:
    """Return the messages of Linear's errors, with the key hint when sign-in fails."""
    messages = [
        str(e.get("extensions", {}).get("userPresentableMessage") or e["message"])
        for e in errors
    ]
    if any("authenticat" in m.lower() for m in messages):
        messages.append(KEY_HINT)
    return "; ".join(dict.fromkeys(messages))


def gql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    """Send one GraphQL operation to Linear and return its data."""
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    key = os.environ.get("LINEAR_API_KEY", PLACEHOLDER_KEY)
    headers = {"Content-Type": "application/json", "Authorization": key}
    request = urllib.request.Request(URL, body, headers)  # noqa: S310 - fixed host.
    out = send(request)
    errors: list[dict[str, Any]] = out.get("errors") or []
    if errors:
        raise LinearError(error_message(errors))
    return out["data"]


def find_or_create_team(key: str, name: str) -> str:
    """Return the id of the team with this key, created if it is missing."""
    teams = gql("query Teams { teams(first: 250) { nodes { id key } } }")["teams"][
        "nodes"
    ]
    for team in teams:
        if team["key"] == key:
            return str(team["id"])
    created = gql(
        "mutation CreateTeam($input: TeamCreateInput!) "
        "{ teamCreate(input: $input) { team { id } } }",
        {"input": {"key": key, "name": name}},
    )
    say(f"Created team {key}.")
    return str(created["teamCreate"]["team"]["id"])


def update_state(state_id: str, changes: dict[str, Any]) -> None:
    """Change a workflow state."""
    gql(
        "mutation UpdateState($id: String!, $input: WorkflowStateUpdateInput!) "
        "{ workflowStateUpdate(id: $id, input: $input) { success } }",
        {"id": state_id, "input": changes},
    )


def rename_states(by_name: dict[str, dict[str, Any]]) -> None:
    """Rename the states that craft renamed, unless the new name is there."""
    for old, new in RENAMED.items():
        if new not in by_name and old in by_name:
            update_state(by_name[old]["id"], {"name": new})
            by_name[new] = by_name.pop(old)
            say(f"Renamed state {old} to {new}.")


def create_state(team_id: str, name: str, kind: str, color: str, position: int) -> None:
    """Create a craft state at its position."""
    gql(
        "mutation CreateState($input: WorkflowStateCreateInput!) "
        "{ workflowStateCreate(input: $input) { success } }",
        {
            "input": {
                "teamId": team_id,
                "name": name,
                "type": kind,
                "color": color,
                "position": position,
            }
        },
    )
    say(f"Created state {name}.")


def place_state(
    team_id: str,
    state: dict[str, Any] | None,
    spec: tuple[str, str, str],
    position: int,
) -> None:
    """Create a missing craft state, or move a started state to its position."""
    name, kind, color = spec
    if state is None:
        create_state(team_id, name, kind, color, position)
    elif kind == "started" and state["position"] != position:
        # Only the started states need craft's order. Linear refuses
        # changes to its reserved states, such as Duplicate.
        update_state(state["id"], {"position": position})


def complete_states(team_id: str, states: list[dict[str, Any]]) -> None:
    """Add the craft states the team misses, and put them in craft's order."""
    by_name = {s["name"]: s for s in states}
    rename_states(by_name)
    types = {s["type"] for s in states}
    for position, spec in enumerate(STATES):
        name, kind, _ = spec
        state = by_name.get(name)
        if state is None and kind in OWN_NAME_TYPES and kind in types:
            continue
        place_state(team_id, state, spec, position)


def main(key: str, name: str, project: str) -> None:
    """Create or complete the team, its states, its `ui` label, and the project."""
    team_id = find_or_create_team(key, name)
    team = gql(
        "query TeamSetup($id: String!) { team(id: $id) { "
        "states(first: 250) { nodes { id name type position } } "
        "labels(first: 250) { nodes { name } } "
        "projects(first: 250) { nodes { name } } } }",
        {"id": team_id},
    )["team"]
    complete_states(team_id, team["states"]["nodes"])
    if not any(label["name"] == "ui" for label in team["labels"]["nodes"]):
        gql(
            "mutation CreateLabel($input: IssueLabelCreateInput!) "
            "{ issueLabelCreate(input: $input) { success } }",
            {"input": {"teamId": team_id, **UI_LABEL}},
        )
        say("Created label ui.")
    if not any(p["name"] == project for p in team["projects"]["nodes"]):
        gql(
            "mutation CreateProject($input: ProjectCreateInput!) "
            "{ projectCreate(input: $input) { success } }",
            {"input": {"name": project, "teamIds": [team_id]}},
        )
        say(f"Created project {project}.")
    say(f"Team {key} and project {project} are ready for craft.")


if __name__ == "__main__":
    if len(sys.argv) != 4:  # noqa: PLR2004 - the key, the team, the project.
        sys.exit(__doc__)
    try:
        main(sys.argv[1], sys.argv[2], sys.argv[3])
    except LinearError as error:
        sys.exit(f"Linear refused: {error}")
