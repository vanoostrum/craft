# Copyright (C) 2026 Theo van Oostrum
"""`main` holds releases, `dev` takes the work, and the README says how to release."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.skill_text import (
    RELEASE_PREP,
    glossary_row,
    load_script,
    numbered_step,
    section,
)

ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
README = ROOT / "README.md"
CRAFT_CONFIG = ROOT / ".claude" / "craft.md"
CI = ROOT / ".github" / "workflows" / "ci.yml"
ADR_0003 = ROOT / "docs" / "adr" / "0003-pin-craft-to-a-release-tag.md"
ADR_0004 = ROOT / "docs" / "adr" / "0004-main-is-the-release-branch.md"
ADR_0005 = ROOT / "docs" / "adr" / "0005-release-from-the-owners-message.md"
ADR_0006 = ROOT / "docs" / "adr" / "0006-release-prs-auto-merge.md"
RELEASE_SKILL = ROOT / ".claude" / "skills" / "release" / "SKILL.md"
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


def readme_section(heading: str) -> str:
    """Return a `##` section of the README."""
    return section(README.read_text(encoding="utf-8"), heading)


def test_readme_release_steps_are_in_order() -> None:
    """Bump on `dev`, auto-merge into `main`, tag, wait, metrics, note."""
    release = readme_section("Release")
    marks = [
        "release_prep.py status",
        "plugin.json",
        "squash auto-merge",
        "from `dev` to `main`",
        "`release` workflow",
        "`v<version>`",
        "release_prep.py wait-tag",
        "release_metrics.py publish",
        "new thread",
    ]
    places = [release.find(mark) for mark in marks]
    assert -1 not in places, dict(zip(marks, places, strict=True))
    assert places == sorted(places)
    assert "pyproject.toml" in release
    assert "merge commit" in release
    assert "release note" in release
    assert "docs/adr/0006" in release
    assert "ref" not in release


def test_readme_release_has_rollback_and_hotfix_lines() -> None:
    """A bad release goes back to the last good tag; a hotfix goes back into `dev`."""
    release = readme_section("Release")
    assert "last good tag" in release
    assert "docs/adr/0002" in release
    assert "Hotfix" in release
    assert "back into `dev`" in release
    hotfix = release.split("Hotfix", 1)[1]
    assert "tag it" not in hotfix
    assert "`release` workflow" in hotfix


def test_readme_release_starts_from_the_owners_message() -> None:
    """A "release" message starts the release skill and approves its merges."""
    release = readme_section("Release")
    assert '"release" message' in release
    assert "`.claude/skills/release/`" in release
    assert "docs/adr/0005" in release
    assert "Nobody tags by hand" in release


def release_skill() -> str:
    """Return the text of the repo's release skill."""
    return RELEASE_SKILL.read_text(encoding="utf-8")


def test_release_skill_is_named_and_says_when_to_use_it() -> None:
    """The skill loads by name, and its description names the message."""
    head = release_skill().split("---", 2)[1]
    assert "name: release" in head
    assert '"release"' in head


def test_release_skill_message_is_approval_for_both_merges() -> None:
    """The message approves the bump merge and the `dev` to `main` merge only."""
    text = release_skill()
    assert "approval" in text
    assert "bump PR" in text
    assert "`dev` to `main` PR" in text
    assert "merge commit" in text
    assert "required checks" in text


def test_release_skill_stops_and_asks_when_it_cannot_go_on() -> None:
    """Red checks, a conflict, an unmerged hotfix, or no tag stop the release."""
    stops = section(release_skill(), "Stop and ask")
    for case in ("check fails", "conflict", "hotfix", "tag"):
        assert case in stops, case


def test_release_skill_steps_are_in_order() -> None:
    """Pick the version, bump, merge, note while CI runs, tag, metrics, reply."""
    text = release_skill()
    marks = [
        "## Pick the version",
        "**Bump.**",
        "**Wait for `dev`.**",
        "**Merge into `main`.**",
        "**Release note.**",
        "**Tag.**",
        "**Release metrics.**",
        "**Reply.**",
    ]
    places = [text.find(mark) for mark in marks]
    assert -1 not in places, dict(zip(marks, places, strict=True))
    assert places == sorted(places)


def step(heading: str) -> str:
    """Return one numbered step of the release skill, up to the next one."""
    steps = section(release_skill(), "Steps")
    start = steps.index(f"**{heading}.**")
    following = re.search(r"\n\d\. \*\*", steps[start:])
    return steps[start : start + following.start()] if following else steps[start:]


def test_release_skill_auto_merges_the_bump_pr_and_waits_for_its_event() -> None:
    """Squash auto-merge on the bump PR, then end the turn until it merges."""
    bump = step("Bump")
    assert "named `Bump craft to <version>`. Turn on auto-merge with squash." in bump
    wait = step("Wait for `dev`")
    assert "Subscribe to PR activity. End the turn until" in wait
    assert "merge event" in wait
    assert "failed check" in wait
    assert "**Stop and ask**" in wait


def test_release_skill_waits_for_the_tag_in_the_same_turn() -> None:
    """Merge-commit auto-merge on the `dev` to `main` PR, then `wait-tag` in turn."""
    merge = step("Merge into `main`")
    assert "auto-merge with a merge commit" in merge
    assert "after the bump pr merged" in merge.lower()
    tag = step("Tag")
    assert "release_prep.py wait-tag <version>" in tag
    assert "same turn" in tag
    assert "Do not end the turn" in tag


def test_release_skill_names_the_auto_merge_fallback() -> None:
    """A refusal by GitHub or the session falls back to merge on green checks."""
    fallback = section(release_skill(), "Auto-merge")
    assert "GitHub or the session refuses" in fallback
    assert (
        "use the fallback. Wait for green required checks. Then merge the PR "
        "yourself with the same merge method."
    ) in fallback
    assert "docs/adr/0005" in fallback
    assert "fallback" in step("Reply")


def test_release_skill_uses_the_script_instead_of_project_verify() -> None:
    """`release_prep.py` does the start checks and the bump; no local verify."""
    text = release_skill()
    assert "release_prep.py status" in section(text, "Check the start")
    assert "The bump is done" in section(text, "Check the start")
    assert "skip step 1" in section(text, "Check the start")
    bump = step("Bump")
    assert "release_prep.py bump" in bump
    assert "Do not run `project-verify`" in bump
    assert "Run the `project-verify` skill" not in text


def test_release_skill_names_one_reason_when_the_tag_wait_fails() -> None:
    """A failed check, an unmerged PR, or a merged PR without a tag."""
    tag = step("Tag")
    reasons = tag.split("When `wait-tag` fails", 1)[1]
    assert "A check failed: name that check" in reasons
    assert "did not merge and no check failed" in reasons
    assert "state of each check" in reasons
    assert "auto-merge is still on" in reasons
    assert "The PR merged: give the `release` workflow run link" in reasons


def test_release_skill_writes_the_note_while_ci_runs() -> None:
    """The note is written before the tag wait, and gets the time after it."""
    note = step("Release note")
    assert "While CI runs on the `dev` to `main` PR" in note
    assert "/mnt/project-files/releases/craft-v<version>.md" in note
    assert "add the release time to the note" in step("Tag")
    assert "owner's message" in step("Tag")


def test_release_skill_has_no_account_step() -> None:
    """The reply asks for a check in a new thread instead."""
    text = release_skill()
    head = text.split("---", 2)[1]
    assert "account" not in head
    assert "Check the account" not in text
    assert "new thread" in step("Reply")


def test_release_skill_turns_off_auto_merge_on_every_stop() -> None:
    """A stop leaves no release PR that merges on a later push."""
    stops = section(release_skill(), "Stop and ask")
    assert "On every stop, turn off auto-merge on each open release PR" in stops
    assert "(`disable_pr_auto_merge`). Say so in the reply." in stops
    assert "Tell the owner what happened. Then wait." in stops


def test_release_skill_reuses_an_open_dev_to_main_pr() -> None:
    """An open `dev` to `main` PR is used, not doubled."""
    start = section(release_skill(), "Check the start")
    assert "already open" in start
    assert "use it in step 3 below. Do not open a second one." in start
    assert "or use the open one" in step("Merge into `main`")


def test_release_skill_names_both_merges_in_its_first_message() -> None:
    """The first message names the action the owner's message approves."""
    text = release_skill()
    assert "merge the two release PRs, with auto-merge where GitHub allows it" in text


def test_adr_0006_records_auto_merge_on_release_prs() -> None:
    """ADR 0006 says why release PRs auto-merge, and how a stop ends it."""
    adr = ADR_0006.read_text(encoding="utf-8")
    assert adr.startswith("# Release PRs use auto-merge")
    assert "squash" in adr
    assert "merge commit" in adr
    assert "ADR 0005" in adr
    assert "turns off auto-merge" in adr
    assert "docs/adr/0006" in release_skill()


def test_adr_0005_records_the_message_as_approval() -> None:
    """ADR 0005 says why a release needs no merge or tag by the owner."""
    adr = ADR_0005.read_text(encoding="utf-8")
    assert "GITHUB_TOKEN" in adr
    assert '"release"' in adr
    assert "approval" in adr


def test_readme_development_does_not_say_how_to_release() -> None:
    """The release steps live only in the Release section."""
    assert "release" not in readme_section("Development").lower()


def test_readme_install_names_only_the_account_plugin() -> None:
    """Install points to the account plugin, which runs the craft on `main`."""
    install = readme_section("Install")
    assert "account" in install
    assert "`main`" in install
    assert "`ref`" not in install
    assert "extraKnownMarketplaces" not in install
    assert ".claude/settings.json" not in install


def test_adr_0004_replaces_the_tag_pin() -> None:
    """ADR 0004 records why the pin went, and ADR 0003 points to it."""
    adr = ADR_0004.read_text(encoding="utf-8")
    assert "`dev`" in adr
    assert "git-subdir" in adr
    assert "Craft is installed only as an account plugin" in adr
    assert "Superseded by `docs/adr/0004`" in ADR_0003.read_text(encoding="utf-8")


# CRAFT-126 criteria 7 and 8: the release waits for `reviewer-cases`.


def reviewer_cases() -> str:
    """Return the **Reviewer cases** section of the release skill."""
    return section(release_skill(), "Reviewer cases")


def test_release_waits_for_reviewer_cases_before_auto_merge() -> None:
    """Step 3 opens the PR, waits for the job, and only then turns on auto-merge."""
    merge = step("Merge into `main`")
    wait = merge.index("Wait for the `reviewer-cases` job on that PR")
    assert merge.index("open the `dev` to `main` PR") < wait
    assert wait < merge.index("turn on auto-merge with a merge commit")
    assert "as **Reviewer cases** says" in merge


def test_release_waits_for_the_job_in_the_same_turn() -> None:
    """The job is not a required check, so the thread waits for it with a script."""
    text = reviewer_cases()
    assert "It is not a required check" in text
    assert "run `release_prep.py reviewer-cases <head sha> current.md`" in text
    prep = load_script(RELEASE_PREP)
    minutes = prep.REVIEWER_TIMEOUT // 60
    assert minutes * 60 == prep.REVIEWER_TIMEOUT
    assert (
        f"about every {prep.REVIEWER_INTERVAL} seconds, for at most {minutes} minutes"
    ) in text
    assert (
        "Run it in the background, because a foreground command stops after 10 "
        "minutes. Do not end the turn until it exits."
    ) in text


def test_release_note_says_when_the_set_did_not_run() -> None:
    """A gate line `run=false` goes into the note, and the release goes on."""
    text = reviewer_cases()
    assert "When it writes `Reviewer cases: not run — <reason>`" in text
    assert "put that line in the release note" in text


def test_release_compares_with_the_last_scored_release_note() -> None:
    """The script finds the last scored note in the release notes folder."""
    text = reviewer_cases()
    assert (
        "run `python3 .github/scripts/reviewer_cases.py compare current.md "
        "--notes /mnt/project-files/releases/`. The script finds the last scored "
        "release note."
    ) in text
    assert "under `## Reviewer cases` in the release note" in text


def test_release_stops_on_a_regression_an_error_or_a_failed_job() -> None:
    """A stop in **Stop and ask** names the cases or the job."""
    assert (
        "When it exits 1, stop as **Stop and ask** says, with its message. The "
        "message holds the run link when the job started."
    ) in reviewer_cases()
    stops = section(release_skill(), "Stop and ask")
    assert (
        "`compare` finds a regression or an `error`: name each `Regression:` and "
        "`Error:` line"
    ) in stops
    assert (
        "`reviewer-cases` failed before it printed the gate line or the section, "
        "or did not start or complete in time: name the job. Give its run link "
        "when the script printed one."
    ) in stops


def test_release_anyway_turns_on_auto_merge_and_is_recorded() -> None:
    """Only the owner's "release anyway" goes on after a reviewer cases stop."""
    stops = section(release_skill(), "Stop and ask")
    assert (
        'The owner\'s "release anyway" turns on auto-merge with a merge commit'
    ) in stops
    assert "`Released anyway: <cases or reason>`" in stops
    assert "Any other reply keeps the release stopped." in stops


# CRAFT-299 criteria 8 and 9: the release writes the release metrics.


def test_release_writes_the_release_metrics_after_the_tag() -> None:
    """The step runs the full command in the background and waits in the turn."""
    text = numbered_step(release_skill(), "Release metrics.")
    assert (
        "Run `python3 .claude/skills/release/scripts/release_metrics.py publish` "
        "from the repo root."
    ) in text
    assert "Run it in the background. Do not end the turn until it exits." in text
    assert (
        "It writes the release metrics of each tag that has none yet to the "
        "transcript bucket."
    ) in text
    assert "Keep its last line for the reply." in text


def test_a_failed_metrics_run_does_not_stop_the_release() -> None:
    """The tag is out, so a failure goes into the reply and the next release."""
    assert (
        "When it exits 1, do not stop the release: the tag is already out, and "
        "the next release writes the missing tags."
    ) in numbered_step(release_skill(), "Release metrics.")


def test_the_reply_gives_the_release_metrics_line() -> None:
    """The reply carries the result line of `publish`."""
    reply = numbered_step(release_skill(), "Reply.")
    assert "Give the last line of `release_metrics.py publish`." in reply


def test_readme_release_names_the_release_metrics() -> None:
    """Step 5 of the README names the metrics run after `wait-tag`."""
    assert (
        "Then `release_metrics.py publish` writes the release metrics of each tag "
        "that has none yet to the transcript bucket, for Craft Console."
    ) in readme_section("Release")


def test_readme_install_names_the_release_metrics_bucket() -> None:
    """The bucket setting serves the transcripts and the release metrics."""
    assert (
        "To upload transcripts and release metrics to Google Cloud Storage, set "
        "`CRAFT_GCS_BUCKET` in the cloud environment"
    ) in readme_section("Install")


def test_glossary_defines_release_metrics() -> None:
    """The term names what is measured, where it goes, and what it is not."""
    row = glossary_row("Release metrics")
    assert "files, lines, and words per category of file, per skill" in row
    assert "the number of tests" in row
    assert "`releases/v<version>/metrics.json`, once per tag" in row
    assert "Craft Console charts them across craft versions" in row
    assert "They are not the metric report" in row
