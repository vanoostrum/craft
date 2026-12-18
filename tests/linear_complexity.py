# Copyright (C) 2026 Theo van Oostrum
"""The fake Linear's complexity estimate: Linear's documented rule for a request.

`tests/cli_fakes.py` refuses a request over the limit, as Linear does.
`tests/test_linear_complexity.py` checks the estimate against values of the real API.
"""

import re
from collections.abc import Iterator
from typing import Any

type Json = dict[str, Any]

# Linear's complexity rule, in tenths: an object costs 1, a scalar field 0.1, and
# a connection counts its `nodes` `first` times, 50 times when `first` is missing.
OBJECT, SCALAR, DEFAULT_FIRST = 10, 1, 50
# The most complexity that Linear allows in one request.
COMPLEXITY_LIMIT = 10_000
GRAPHQL_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|\$?\w+|[{}():]')

type Field = tuple[str, int | None, list[Any] | None]


def first_argument(parts: Iterator[str], variables: Json) -> int | None:
    """Read an argument list up to its `)`, and return its `first`, if any."""
    level, before, first = 0, ["", ""], None
    for part in parts:
        if part in {"(", "{"}:
            level += 1
        elif part in {")", "}"}:
            if level == 0:
                return first
            level -= 1
        elif level == 0 and before[-2:] == ["first", ":"]:
            value = variables[part[1:]] if part.startswith("$") else part
            first = int(value)
        before.append(part)
    return first


def selection(parts: Iterator[str], variables: Json) -> list[Field]:
    """Read a selection set up to its `}`: each field, its `first`, and its fields."""
    fields: list[Field] = []
    for part in parts:
        if part == "}":
            break
        if part == "(":
            name, _, sub = fields[-1]
            fields[-1] = (name, first_argument(parts, variables), sub)
        elif part == "{":
            name, first, _ = fields[-1]
            fields[-1] = (name, first, selection(parts, variables))
        else:
            fields.append((part, None, None))
    return fields


def cost(fields: list[Field]) -> int:
    """Return the complexity of fields in tenths, by Linear's rule."""
    total = 0
    for _, first, sub in fields:
        if sub is None:
            total += SCALAR
        elif any(name == "nodes" for name, _, _ in sub):
            total += connection_cost(first, sub)
        else:
            total += OBJECT + cost(sub)
    return total


def connection_cost(first: int | None, fields: list[Field]) -> int:
    """Return the complexity of a connection in tenths: its nodes `first` times."""
    nodes = sum(OBJECT + cost(sub or []) for name, _, sub in fields if name == "nodes")
    rest = [field for field in fields if field[0] != "nodes"]
    return (DEFAULT_FIRST if first is None else first) * nodes + cost(rest)


def complexity(query: str, variables: Json) -> int:
    """Return the complexity that Linear's documented rule gives a request."""
    parts = iter(GRAPHQL_TOKEN.findall(query))
    for part in parts:
        if part == "(":
            first_argument(parts, variables)
        elif part == "{":
            return -(-cost(selection(parts, variables)) // 10)
    return 0
