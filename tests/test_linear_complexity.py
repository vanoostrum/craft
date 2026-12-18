# Copyright (C) 2026 Theo van Oostrum
"""The complexity estimate of the fake Linear, against values of the real API.

No `craft` command sends these queries any more, so the tests call the
estimator directly. The real API charged each value on 2026-12-17.
"""

import pytest

from tests.linear_complexity import complexity

# `TicketSetup` before CRAFT-346: `teams` had no `first`, so Linear counted 50.
OLD_TICKET_SETUP = (
    "query TicketSetup($team: String!, $project: String!) { "
    "teams(filter: { key: { eq: $team } }) { nodes { id "
    "states(first: 50) { nodes { id name } } "
    "labels(first: 250) { nodes { id name } } "
    "projects(first: 1, filter: { name: { eq: $project } }) { nodes { id "
    "projectMilestones(first: 250) { nodes { id name } } } } } } }"
)
FIXED_TICKET_SETUP = OLD_TICKET_SETUP.replace(
    "teams(filter:", "teams(first: 1, filter:"
)
TEAM_BY_ID = (
    "query Team($id: String!) { team(id: $id) { id "
    "states(first: 50) { nodes { id name } } "
    "labels(first: 250) { nodes { id name } } } }"
)
LABELS = "query Labels { issueLabels(first: 250) { nodes { id name } } }"
LOG = (
    "query Log($team: String!, $project: String!, $title: String!) { "
    "projects(first: 5, filter: { name: { eq: $project }, "
    "accessibleTeams: { some: { key: { eq: $team } } } }) { nodes { id "
    "documents(first: 50, filter: { title: { eq: $title } }) "
    "{ nodes { id title content createdAt } } } } }"
)


@pytest.mark.parametrize(
    ("query", "charged"),
    [
        (OLD_TICKET_SETUP, 33110),
        (FIXED_TICKET_SETUP, 663),
        (TEAM_BY_ID, 362),
        (LABELS, 300),
        (LOG, 356),
    ],
    ids=["old TicketSetup", "fixed TicketSetup", "team by id", "issueLabels", "Log"],
)
def test_the_estimate_equals_what_the_real_api_charged(
    query: str, charged: int
) -> None:
    """Objects 1, scalars 0.1, a connection times its `first`, rounded up."""
    assert complexity(query, {}) == charged


COMMENTS = (
    "query Comments($id: String!, $first: Int!, $after: String) { issue(id: $id) "
    "{ comments(first: $first, after: $after) { nodes { body createdAt url } "
    "pageInfo { hasNextPage endCursor } } } }"
)


@pytest.mark.parametrize(
    ("first", "charged"),
    # issue 1, pageInfo 1.2, and `first` x (1 + three scalars 0.3), rounded up.
    [(10, 16), (100, 133)],
)
def test_a_first_variable_counts_at_its_value(first: int, charged: int) -> None:
    """`first: $first` counts the page size that the variables give."""
    assert complexity(COMMENTS, {"first": first, "after": None}) == charged


def test_a_connection_without_first_counts_fifty_nodes() -> None:
    """Linear counts 50 nodes when a connection has no `first`."""
    query = "query Teams { teams { nodes { id } } }"
    fifty_ids = 55  # 50 x (1 + 0.1)
    assert complexity(query, {}) == fifty_ids
