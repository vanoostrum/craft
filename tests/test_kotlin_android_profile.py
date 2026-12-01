# Copyright (C) 2026 Theo van Oostrum
"""The kotlin-android profile holds the rules and metric notes of its spec."""

from tests.skill_text import (
    PROFILES,
    metrics_notes,
    profile_rule,
    source_entries,
    text_of,
)

KOTLIN_ANDROID = PROFILES / "kotlin-android.md"
# The official docs, in the order that `## Sources` lists them, before any other.
OFFICIAL_HOSTS = ["kotlinlang.org", "developer.android.com"]


def rule(name: str) -> str:
    """Return the text of one kotlin-android rule after its bold name."""
    return profile_rule(KOTLIN_ANDROID, name)


def test_metrics_name_what_detekt_counts() -> None:
    """The detekt rule counts branches, not scope functions; names nest."""
    notes = metrics_notes(KOTLIN_ANDROID)
    assert "With `ignoreNestingFunctions: true`, it does not count scope" in notes
    assert "`<path>:<Class>.<function>` with the path from the repo root" in notes
    assert "`CartViewModel.addItem.validate`" in notes
    assert "`<Class>.Companion.<function>`" in notes


def test_metrics_name_the_skips() -> None:
    """`crap` measures `src/main/` without composables; every metric skips builds."""
    notes = metrics_notes(KOTLIN_ANDROID)
    assert "`crap` measures only `src/main/` of each module" in notes
    assert "functions annotated `@Composable`, which Kover excludes with" in notes
    assert "`annotatedBy`" in notes
    assert "`duplication` skips the tests." in notes
    assert (
        "Every metric skips `build/` folders, generated code, and the Gradle build"
        " files (`*.gradle.kts`)." in notes
    )


def test_metrics_pin_the_tool_versions() -> None:
    """The first project can change the detekt jar and Kover one version at a time."""
    notes = metrics_notes(KOTLIN_ANDROID)
    assert "The detekt CLI jar is a tool at an exact version" in notes
    assert "Kover is a Gradle plugin in the version catalog." in notes


def test_sources_list_the_kotlin_then_the_android_docs_first() -> None:
    """Kotlin docs, then Android docs from the architecture guide, then the rest."""
    entries = source_entries(text_of(KOTLIN_ANDROID))
    hosts = [url.split("/")[2] for _, url in entries]
    official = [host for host in hosts if host in OFFICIAL_HOSTS]
    assert hosts[: len(official)] == official
    assert official == sorted(official, key=OFFICIAL_HOSTS.index)
    android = [name for name, url in entries if "//developer.android.com/" in url]
    assert android[0] == "Android architecture recommendations"


def test_version_rule_names_the_current_and_the_old_apis() -> None:
    """Built-in Kotlin, the Compose Compiler plugin, and KSP replace the old setup."""
    text = rule("The APIs of the installed AGP and Kotlin versions.")
    for api in [
        "`org.jetbrains.kotlin.android`",
        "`org.jetbrains.kotlin.plugin.compose`",
        "`kotlinCompilerExtensionVersion`",
        "KSP",
        "kapt",
    ]:
        assert api in text, api


def test_library_rules_name_the_old_apis() -> None:
    """Each library rule names the old API that agents still reach for."""
    compose = rule("Jetpack Compose for UI.")
    assert "XML layouts" in compose
    assert "`collectAsStateWithLifecycle`, not `collectAsState`" in compose
    assert "`SharedPreferences`" in rule("Room and DataStore.")
    coroutines = rule("Coroutines and Flow, not callbacks.")
    for api in ["RxJava", "`LiveData`", "`AsyncTask`"]:
        assert api in coroutines, api
    assert "Gson" in rule("kotlinx.serialization for JSON.")


def test_storage_rules_say_when_they_apply() -> None:
    """Many apps store nothing, so the Room and DataStore rules name their condition."""
    assert rule("Room and DataStore.").startswith("When the app stores data")
    migrations = rule("Room migrations, never destructive.")
    assert migrations.startswith("When the app uses Room")
    assert "`fallbackToDestructiveMigration`" in migrations


def test_layer_rules_keep_the_layers_few() -> None:
    """Repositories and ViewModels narrow **Few layers.**; no extra wrapper."""
    repositories = rule("Data through repositories.")
    assert "also when the repository has only one source" in repositories
    assert "only when a test fake implements it too" in repositories
    assert "not the pass-through wrapper that **Few layers.** forbids" in rule(
        "A ViewModel per screen."
    )
    assert "Do not add a use case that forwards one repository call." in rule(
        "Use cases only for shared logic."
    )
    assert "never `<Name>Impl`" in rule("Names from the architecture guide.")
    events = rule("State, not one-off events.")
    assert "`Channel`" in events
    assert "`SharedFlow`" in events
    injection = rule("Constructor injection.")
    assert "`object`" in injection
    assert "`getInstance()`" in injection


def test_coroutine_and_test_rules_name_their_apis() -> None:
    """Cancellation passes through, test names fit API 30, mocks only for SDKs."""
    cancellation = rule("Never swallow cancellation.")
    for api in ["`runCatching`", "`CancellationException`", "`ensureActive()`"]:
        assert api in cancellation, api
    assert "API level 30" in rule("Tests named by behavior.")
    fakes = rule("Local tests with fakes.")
    assert "`runTest`" in fakes
    assert "only for a type of an outside SDK that you cannot fake" in fakes
