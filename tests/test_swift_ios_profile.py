# Copyright (C) 2026 Theo van Oostrum
"""The swift-ios profile holds the checks of its spec that no other profile has."""

import re

from tests.skill_text import (
    SWIFT_IOS,
    metrics_notes,
    profile_rule,
    source_names,
    text_of,
)


def test_swift_ios_metrics_name_the_function_form() -> None:
    """`Where` by Swift name with its types; by line when two names collide."""
    notes = metrics_notes(SWIFT_IOS)
    assert "`<path>:<Type>.<name>(<labels>:)` with the path from the repo root" in notes
    assert "each enclosing type before it" in notes
    assert "Swift's documentation form" in notes
    assert "at the head or at the base" in notes


def test_swift_ios_metrics_name_the_skips() -> None:
    """Computed properties, the test targets, Linux, and the build folders."""
    notes = metrics_notes(SWIFT_IOS)
    assert "`complexity` and `crap` do not measure computed properties" in notes
    assert (
        "`crap` skips the test targets (`Tests/`, `*Tests/`, and `UITests/`)" in notes
    )
    assert (
        "On Linux, only the package command of `crap` runs, so `crap` skips every"
        " target that is not a local Swift package there" in notes
    )
    assert "`duplication` skips the test targets" in notes
    assert (
        "Every metric skips `.build/`, `DerivedData/`, and a generated `*.xcodeproj`"
        in notes
    )


def test_swift_ios_sources_list_the_api_design_guidelines_first() -> None:
    """The Swift API Design Guidelines come before every other source."""
    assert source_names(text_of(SWIFT_IOS))[0] == "Swift API Design Guidelines"


def test_swift_ios_profile_names_no_nap_time() -> None:
    """The repo name `nap-time`, and the whole words nap and naps, do not occur."""
    text = text_of(SWIFT_IOS)
    assert "nap-time" not in text
    assert re.search(r"\bnaps?\b", text, re.IGNORECASE) is None


def test_swift_ios_concurrency_rules_name_the_swift_6_tools() -> None:
    """The escape hatches, `@concurrent`, and Xcode 26's default isolation."""
    mode = profile_rule(SWIFT_IOS, "Swift 6 language mode.")
    for hatch in [
        "`@unchecked Sendable`",
        "`nonisolated(unsafe)`",
        "`@preconcurrency import`",
        "a `@preconcurrency` conformance",
    ]:
        assert hatch in mode, hatch
    main_actor = profile_rule(SWIFT_IOS, "UI code on the main actor.")
    assert "`@concurrent` function from Swift 6.2" in main_actor
    assert "default actor isolation to `MainActor`, which Xcode 26 does" in main_actor


def test_swift_ios_dependency_rule_allows_two_kinds_of_exception() -> None:
    """A protocol over an outside client, and `shared` only for system-made callers."""
    text = profile_rule(
        SWIFT_IOS, "Dependencies through the initializer or the environment."
    )
    assert "has two implementations: the real type and a test fake" in text
    assert "Do not add a `static let shared` singleton of your own type." in text
    assert "an instance that an object the system creates must read" in text


def test_swift_ios_feature_rules_start_with_their_condition() -> None:
    """A rule that needs a generated project, a store, or CloudKit says so first."""
    assert profile_rule(SWIFT_IOS, "A generated Xcode project.").startswith(
        "When the project generates"
    )
    assert profile_rule(SWIFT_IOS, "SwiftData or Core Data.").startswith(
        "When the app stores data"
    )
    assert profile_rule(SWIFT_IOS, "A CloudKit schema only grows.").startswith(
        "When the app syncs with CloudKit"
    )


def test_swift_ios_store_rules() -> None:
    """CloudKit schema changes only add; Core Data only for shared records; logs."""
    schema = profile_rule(SWIFT_IOS, "A CloudKit schema only grows.")
    assert (
        "only adds models or entities, and properties that are optional or have a"
        " default value" in schema
    )
    assert "never removes, renames, or retypes one" in schema
    store = profile_rule(SWIFT_IOS, "SwiftData or Core Data.")
    assert (
        "Use Core Data with `NSPersistentCloudKitContainer` only when users share"
        " records with each other" in store
    )
    assert "holds no personal data: then mark it `privacy: .public`" in profile_rule(
        SWIFT_IOS, "Logger, not print."
    )


def test_swift_ios_gate_answers() -> None:
    """The clock types, UI test file names, and `exactVersion:` from the gate."""
    clock = profile_rule(SWIFT_IOS, "The clock is an input.")
    assert "takes a `Date` parameter" in clock
    assert "takes a `Clock`" in clock
    assert "`<Flow>Tests.swift`" in profile_rule(SWIFT_IOS, "Tests named by behavior.")
    assert "`exactVersion:`" in profile_rule(
        SWIFT_IOS, "Swift Package Manager with pinned versions."
    )


def test_swift_ios_rules_name_the_old_apis() -> None:
    """Observation, async/await, and Swift Testing name what they replace."""
    observation = profile_rule(SWIFT_IOS, "Observation, not ObservableObject.")
    for api in [
        "`ObservableObject`",
        "`@Published`",
        "`@StateObject`",
        "`@ObservedObject`",
        "`@EnvironmentObject`",
    ]:
        assert api in observation, api
    callbacks = profile_rule(SWIFT_IOS, "async/await, not callbacks.")
    for api in ["`DispatchQueue`", "completion handlers", "Combine"]:
        assert api in callbacks, api
    testing = profile_rule(SWIFT_IOS, "Swift Testing, and XCTest for UI tests.")
    assert (
        "Use XCTest only for UI tests with `XCUIApplication`, and for performance"
        " tests" in testing
    )
