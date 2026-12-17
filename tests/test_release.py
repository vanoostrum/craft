# Copyright (C) 2026 Theo van Oostrum
"""`main` holds releases, `dev` takes the work, and the marketplace pins pstack."""

import json
import re
from typing import Any

import pytest
import yaml

from tests.helpers import (
    CI,
    CRAFT_CONFIG,
    ROOT,
)

MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
VENDORED = ROOT / "plugins" / "craft" / "VENDORED.md"
TAG = re.compile(r"^v\d+\.\d+\.\d+$")
VERSION = re.compile(r"\bv?\d+\.\d+\.\d+\b")

type Entry = dict[str, Any]


def entry(name: str) -> Entry:
    """Return the plugin entry called `name` in the marketplace."""
    marketplace = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
    return next(plugin for plugin in marketplace["plugins"] if plugin["name"] == name)


def test_craft_source_is_the_local_path() -> None:
    """claude.ai syncs craft only from a local path on `main` (ADR 0004)."""
    craft = entry("craft")
    assert craft["source"] == "./plugins/craft"
    assert craft["description"] == "The craft steps, rules, and hooks."


def test_pstack_stays_pinned_to_its_tag() -> None:
    """The pstack entry keeps its source, pinned to a vX.Y.Z tag in `ref`.

    `ref` is the one place that holds the tag.
    """
    source = entry("pstack")["source"]
    assert source["source"] == "git-subdir"
    assert source["url"] == "michael-denyer/pstack-claude"
    assert source["path"] == "plugins/pstack"
    assert TAG.match(source["ref"])


def versions_in(text: str) -> list[str]:
    """Return the version numbers in `text`, with or without a leading `v`."""
    return [match.group() for match in VERSION.finditer(text)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("pinned to tag `v0.9.102`", ["v0.9.102"]),
        ("version 0.9.102", ["0.9.102"]),
        ("| tdd | `0123456789abcdef0123456789abcdef01234567` | MIT |", []),
        ("Copyright (c) 2026", []),
    ],
)
def test_versions_in_finds_version_numbers(text: str, expected: list[str]) -> None:
    """A tag counts with or without its `v`; a commit hash or a year does not."""
    assert versions_in(text) == expected


def test_vendored_holds_no_pstack_tag() -> None:
    """The `ref` in the marketplace is the one place that holds the pstack tag."""
    assert versions_in(VENDORED.read_text(encoding="utf-8")) == []


def unnamed_plugins(marketplace: dict[str, Any]) -> list[str]:
    """Return the names of the listed plugins that the `description` leaves out."""
    return [
        plugin["name"]
        for plugin in marketplace["plugins"]
        if plugin["name"] not in marketplace["description"]
    ]


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("This marketplace lists craft and pstack.", ["extra"]),
        ("This marketplace lists craft, pstack, and extra.", []),
    ],
)
def test_unnamed_plugins_reads_the_plugin_entries(
    description: str, expected: list[str]
) -> None:
    """Each plugin entry, also a third one, must be named in the description."""
    marketplace = {
        "description": description,
        "plugins": [{"name": name} for name in ("craft", "pstack", "extra")],
    }
    assert unnamed_plugins(marketplace) == expected


def test_marketplace_description_names_each_plugin() -> None:
    """The marketplace description is its own sentence and names every plugin."""
    marketplace = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
    assert unnamed_plugins(marketplace) == []


def test_craft_prs_target_dev() -> None:
    """Craft steps open their PRs on `dev`, so a merge does not reach the projects."""
    assert "| Base branch | `dev` |" in CRAFT_CONFIG.read_text(encoding="utf-8")


def test_ci_runs_on_pushes_to_main_and_dev() -> None:
    """Both long-lived branches get the `checks` job on every push."""
    workflow = yaml.safe_load(CI.read_text(encoding="utf-8"))
    assert set(workflow["on"]["push"]["branches"]) == {"main", "dev"}
