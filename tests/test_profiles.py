# Copyright (C) 2026 Theo van Oostrum
"""Every stack profile follows `_template.md`, and holds the rules of its spec."""

import re
from pathlib import Path

import pytest

from tests.skill_text import (
    FASTAPI,
    KOTLIN_ANDROID,
    NESTJS,
    NEXTJS,
    PROFILE_FILES,
    PROFILE_SECTIONS,
    RULE_NAME,
    SOURCE_ENTRY,
    STACKS,
    SWIFT_IOS,
    TEMPLATE,
    has_profile_sections,
    intro,
    list_items,
    metrics_notes,
    paragraph,
    profile_rule,
    section,
    shared_rule_names,
    source_names,
    table_row,
    text_of,
)

RULE_SECTIONS = ["Structure", "Naming", "Libraries", "Error handling"]
METRICS = ["complexity", "crap", "duplication", "file length"]
REPLACES = re.compile(r"Replaces: engineering\.md \*\*(.+?)\*\*")
THRESHOLD = re.compile(r"shared|\d+(?:\.\d+)?")
CITED = re.compile(r" Source: (.+?)\.(?: Replaces: engineering\.md \*\*.+?\*\*)?$")
PROJECT_NAMES = [
    "LibRag",
    "Craft Console",
    "craft-console",
    "NapTime",
    "Nap Time",
    "nap-time",
]

FASTAPI_RULES = {
    "Structure": [
        "Domain modules, not layer folders.",
        "Thin routes.",
        "An app factory with a lifespan.",
        "Shared clients through Depends.",
        "Settings read once.",
        "No blocking call in async def.",
        "Fakes through the app factory.",
    ],
    "Naming": [
        "No grab-bag modules.",
        "Underscore for module-internal names.",
        "Plain pytest tests.",
    ],
    "Libraries": [
        "uv for dependencies.",
        "The Pydantic v2 API.",
        "SQLAlchemy 2.0 style.",
        "Schema changes through Alembic.",
        "Ruff, a type checker, and pytest.",
        "Logging, not print.",
    ],
    "Error handling": [
        "Domain errors, mapped at the route.",
        "Validate at the boundary.",
        "One error body shape.",
        "Broad catches in three places only.",
    ],
}
FASTAPI_METRICS = {
    "complexity": ("radon", "`uv run radon cc --json <files>`"),
    "crap": (
        "pytest-cov and radon",
        (
            "`uv run pytest --cov=<package> --cov-branch --cov-report=json`, with the"
            " radon complexity of each function; a module that no test imports counts"
            " as 0% covered"
        ),
    ),
    "duplication": (
        "jscpd",
        (
            "`node_modules/.bin/jscpd --min-tokens 50 --format python --reporters json"
            " --absolute <paths>`"
        ),
    ),
    "file length": ("line count", "the line count of the file"),
}

NEXTJS_RULES = {
    "Structure": [
        "The App Router only.",
        "Logic in lib, not in app.",
        "Server Components by default.",
        "Read data in the server component.",
        "Mark server-only modules.",
        "Server Actions are public endpoints.",
        "Settings read once.",
        "Caching stated per route.",
    ],
    "Naming": [
        "Kebab-case file names.",
        "Test files named by their seam.",
        "No grab-bag modules.",
        "No barrel files.",
    ],
    "Libraries": [
        "The APIs of the installed Next.js version.",
        "pnpm with exact versions.",
        "Strict TypeScript.",
        "ESLint, Prettier, tsc, Vitest, and Playwright.",
        "fetch, not an HTTP client package.",
    ],
    "Error handling": [
        "Parse outside data at the boundary.",
        "Expected failures are values.",
        "An error page for the unexpected.",
        "Rethrow Next.js control flow.",
        "Check the error type in a catch.",
        "No stray console output.",
    ],
}
NEXTJS_METRICS = {
    "complexity": (
        "ESLint `complexity` rule",
        (
            "`pnpm exec eslint --rule 'complexity: [warn, 0]' --format json <files>`,"
            " with the project's own ESLint config, so it parses TypeScript and TSX;"
            " each `complexity` message gives one function's value"
        ),
    ),
    "crap": (
        "Vitest V8 coverage and ESLint",
        (
            "`pnpm exec vitest run --coverage --coverage.reporter=json"
            " --coverage.include=<source paths>`, with the ESLint complexity of each"
            " function; a module that no unit test imports counts as 0% covered"
        ),
    ),
    "duplication": (
        "jscpd",
        (
            "`node_modules/.bin/jscpd --min-tokens 50 --format typescript,tsx"
            " --reporters json --absolute <paths>`"
        ),
    ),
    "file length": ("line count", "the line count of the file"),
}
NESTJS_RULES = {
    "Structure": [
        "One module per feature.",
        "Thin controllers.",
        "Controller, service, and the ORM's repository.",
        "Constructor injection only.",
        "App-wide providers in the root module.",
        "Settings read once.",
        "Close clients on shutdown.",
        "No circular dependencies.",
        "Fakes through the testing module.",
    ],
    "Naming": [
        "Nest file names.",
        "Test files named by their seam.",
        "No grab-bag modules.",
        "No barrel files.",
    ],
    "Libraries": [
        "The APIs of the installed NestJS version.",
        "First-party packages first.",
        "pnpm with exact versions.",
        "Strict TypeScript.",
        "oxlint, Prettier, tsc, Vitest, and Supertest.",
        "Logger, not console.",
        "Schema changes through migrations.",
        "fetch, not an HTTP client package.",
    ],
    "Error handling": [
        "Parse outside data at the boundary.",
        "Nest exceptions for expected failures.",
        "One error body shape.",
        "Check the error type in a catch.",
        "Await every promise.",
    ],
}
NESTJS_METRICS = {
    "complexity": (
        "oxlint `complexity` rule",
        (
            "`pnpm exec oxlint -c <metric config> --format json <files>`, with a metric"
            ' config that holds only `{"rules": {"eslint/complexity": ["warn",'
            ' {"max": 0}]}}`; each `complexity` message gives one function\'s value'
        ),
    ),
    "crap": (
        "Vitest V8 coverage and oxlint",
        (
            "`pnpm exec vitest run --config <metric config> --coverage"
            " --coverage.reporter=json --coverage.include=<source paths>`, with a"
            " metric Vitest config that extends the project's `vitest.config.ts` with"
            " `mergeConfig` and changes only `include`, to both `**/*.spec.ts` and"
            " `test/**/*.e2e-spec.ts`, so one run covers the unit tests and the e2e"
            " tests, and the oxlint complexity of each function; a module that no test"
            " imports counts as 0% covered"
        ),
    ),
    "duplication": (
        "jscpd",
        (
            "`node_modules/.bin/jscpd --min-tokens 50 --format typescript --reporters"
            " json --absolute <paths>`"
        ),
    ),
    "file length": ("line count", "the line count of the file"),
}
KOTLIN_ANDROID_RULES = {
    "Structure": [
        "One activity with Compose screens.",
        "A ViewModel per screen.",
        "Data through repositories.",
        "Use cases only for shared logic.",
        "ViewModels without Android types.",
        "State, not one-off events.",
        "Constructor injection.",
        "Dispatchers and the clock are inputs.",
        "No GlobalScope.",
    ],
    "Naming": [
        "The Kotlin coding conventions.",
        "No grab-bag files.",
        "Names from the architecture guide.",
        "The narrowest visibility.",
        "Tests named by behavior.",
    ],
    "Libraries": [
        "The APIs of the installed AGP and Kotlin versions.",
        "A version catalog with exact versions.",
        "Jetpack Compose for UI.",
        "Coroutines and Flow, not callbacks.",
        "Hilt or manual injection.",
        "kotlinx.serialization for JSON.",
        "Room and DataStore.",
        "Room migrations, never destructive.",
        "Android Lint and ktlint.",
        "Local tests with fakes.",
        "Log without personal data.",
    ],
    "Error handling": [
        "Exceptions for failures, values for outcomes.",
        "Never swallow cancellation.",
        "Catch specific exceptions.",
        "No !! on run-time nulls.",
        "Tell the user what failed.",
        "Parse outside data at the boundary.",
    ],
}
KOTLIN_ANDROID_METRICS = {
    "complexity": (
        "detekt `CyclomaticComplexMethod` rule",
        (
            "`java -jar detekt-cli-<version>-all.jar --input <paths> --config <metric"
            " config> --report xml:<report>`, with an exact detekt version and a metric"
            " config in which `CyclomaticComplexMethod` is the only active rule, with"
            " `threshold: 1` and `ignoreNestingFunctions: true`; each finding gives one"
            " function's value; the report reads the XML and ignores exit code 2, which"
            " detekt returns when the findings pass `build: maxIssues`"
        ),
    ),
    "crap": (
        "Kover and detekt",
        (
            "`./gradlew koverXmlReport<Variant>`, such as `koverXmlReportDebug`, in an"
            " Android module, and `./gradlew koverXmlReport` in a Kotlin JVM module,"
            " with the Kover plugin at an exact version; a function's coverage comes"
            " from the per-line counters of its source file in the XML, over the lines"
            " from its first line to its last line, so the lambdas inside it count;"
            " with the detekt complexity of each function; a class that no local test"
            " loads counts as 0% covered"
        ),
    ),
    "duplication": (
        "jscpd",
        (
            "`npx --yes jscpd@<version> --min-tokens 50 --format kotlin --reporters"
            " json --absolute <paths>`, with an exact version that the project pins"
            " in its verify skill and CI"
        ),
    ),
    "file length": ("line count", "the line count of the file"),
}
SWIFT_IOS_RULES = {
    "Structure": [
        "Logic in a local package.",
        "A generated Xcode project.",
        "Views without view models.",
        "Dependencies through the initializer or the environment.",
        "The clock is an input.",
        "UI code on the main actor.",
        "Test mode through launch arguments.",
    ],
    "Naming": [
        "The Swift API Design Guidelines.",
        "No grab-bag files.",
        "The narrowest access level.",
        "Tests named by behavior.",
    ],
    "Libraries": [
        "Swift 6 language mode.",
        "Swift Package Manager with pinned versions.",
        "Apple frameworks first.",
        "Observation, not ObservableObject.",
        "async/await, not callbacks.",
        "Swift Testing, and XCTest for UI tests.",
        "SwiftData or Core Data.",
        "A CloudKit schema only grows.",
        "The toolchain's swift format.",
        "Logger, not print.",
    ],
    "Error handling": [
        "Error enums with plain throws.",
        "No crash on a run-time failure.",
        "Catch the cases you handle.",
        "Tell the user what failed.",
        "Cancellation is not a failure.",
        "Parse outside data at the boundary.",
    ],
}
SWIFT_IOS_METRICS = {
    "complexity": (
        "SwiftLint `cyclomatic_complexity` rule",
        (
            "`swiftlint lint --config <metric config> --reporter json <paths>`, with a"
            " metric config that holds only `only_rules: [cyclomatic_complexity]` and"
            " `cyclomatic_complexity: {warning: 1}`; each message gives one function's"
            " value, and a function with no message has complexity 1"
        ),
    ),
    "crap": (
        "llvm-cov or xccov, and SwiftLint",
        (
            "`swift test --enable-code-coverage` for a local package, with the"
            " llvm-cov JSON at the path that `swift test --show-codecov-path` prints;"
            " on macOS, `xcodebuild test -enableCodeCoverage YES -resultBundlePath"
            " <bundle>` and `xcrun xccov view --report --json <bundle>` for the"
            " targets that are not a local Swift package; with the SwiftLint"
            " complexity of each function; a file that no test runs counts as 0%"
            " covered"
        ),
    ),
    "duplication": (
        "jscpd",
        (
            "`npx --yes jscpd@<version> --min-tokens 50 --format swift --reporters"
            " json --absolute <paths>`, with an exact version that the project pins"
            " in its verify skill and CI"
        ),
    ),
    "file length": ("line count", "the line count of the file"),
}
SPEC_RULES = {
    FASTAPI: FASTAPI_RULES,
    NEXTJS: NEXTJS_RULES,
    NESTJS: NESTJS_RULES,
    KOTLIN_ANDROID: KOTLIN_ANDROID_RULES,
    SWIFT_IOS: SWIFT_IOS_RULES,
}
SPEC_METRICS = {
    FASTAPI: FASTAPI_METRICS,
    NEXTJS: NEXTJS_METRICS,
    NESTJS: NESTJS_METRICS,
    KOTLIN_ANDROID: KOTLIN_ANDROID_METRICS,
    SWIFT_IOS: SWIFT_IOS_METRICS,
}
SPEC_REPLACES = {
    NESTJS: {"Controller, service, and the ORM's repository.": "Few layers."}
}
# The stack names that the first sentence of a profile holds; the first names its docs.
STACK_NAMES = {
    NEXTJS: ["Next.js"],
    NESTJS: ["NestJS"],
    KOTLIN_ANDROID: ["Kotlin", "Android"],
    SWIFT_IOS: ["Swift", "iOS"],
}
CONSOLE_RULES = {NEXTJS: "No stray console output.", NESTJS: "Logger, not console."}


def rule_bullets(text: str) -> list[str]:
    """Return the top-level bullets of the four rule sections of a profile."""
    return [
        line
        for name in RULE_SECTIONS
        for line in section(text, name).splitlines()
        if line.startswith("- ")
    ]


def rule_names(text: str, heading: str) -> list[str]:
    """Return the bold names of the rule bullets in one section."""
    lines = section(text, heading).splitlines()
    return [m.group(1) for line in lines if (m := RULE_NAME.match(line))]


def missing_replaced_rules(text: str) -> list[str]:
    """Return each rule that a `Replaces: engineering.md` line names but lacks."""
    shared = set(shared_rule_names())
    return [name for name in REPLACES.findall(text) if name not in shared]


def metrics_cells(text: str, metric: str) -> list[str]:
    """Return the cells of the `## Metrics` row of one metric."""
    row = table_row(section(text, "Metrics"), f"`{metric}`")
    return [cell.strip() for cell in row.strip("|").split("|")]


def first_sentence(path: Path) -> str:
    """Return the first sentence of a profile, below its title."""
    return text_of(path).split("\n\n", 2)[1].split(". ", 1)[0]


def uncited_rules(bullets: list[str], listed: list[str]) -> list[str]:
    """Return each rule that does not end with `Source:` and names from `listed`.

    A rule that overrides a shared rule ends with `Replaces:` after its `Source:`.
    """
    uncited = []
    for line in bullets:
        match = CITED.search(line)
        if not match or not set(match.group(1).split("; ")) <= set(listed):
            uncited.append(line)
    return uncited


# The checks that hold for every profile.


def test_profiles_folder_holds_a_profile() -> None:
    """The checks below run on at least one profile, so they cannot pass empty."""
    assert PROFILE_FILES


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_profile_has_the_sections_in_order(path: Path) -> None:
    """A profile holds the six sections of the template, in order."""
    assert has_profile_sections(text_of(path))


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_each_rule_starts_with_a_bold_name(path: Path) -> None:
    """Each bullet of the four rule sections starts with a bold name."""
    bullets = rule_bullets(text_of(path))
    assert bullets
    for line in bullets:
        assert RULE_NAME.match(line), line


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_bold_rule_names_hold_no_code_span(path: Path) -> None:
    """A `Replaces:` line can cite a rule name exactly as it is written."""
    for line in rule_bullets(text_of(path)):
        match = RULE_NAME.match(line)
        assert match, line
        assert "`" not in match.group(1), line


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_replaces_names_a_shared_rule(path: Path) -> None:
    """Each `Replaces: engineering.md **<name>**` names a rule of `engineering.md`."""
    assert missing_replaced_rules("\n".join(rule_bullets(text_of(path)))) == []


def test_replaces_check_catches_a_rule_that_does_not_exist() -> None:
    """The check fails a line that names no shared rule, and passes a real one."""
    unknown = "- **Sample.** Text. Replaces: engineering.md **No such rule.**"
    known = "- **Sample.** Text. Replaces: engineering.md **Catch narrowly.**"
    assert missing_replaced_rules(unknown) == ["No such rule."]
    assert missing_replaced_rules(known) == []


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("metric", METRICS)
def test_metrics_row_has_a_threshold(path: Path, metric: str) -> None:
    """Each metric has a row whose `Threshold` is `shared` or a number."""
    text = text_of(path)
    assert "| Metric | Tool | Command | Threshold |" in section(text, "Metrics")
    cells = metrics_cells(text, metric)
    assert len(cells) == len(["metric", "tool", "command", "threshold"])
    assert THRESHOLD.fullmatch(cells[-1]), cells


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_profile_names_no_project(path: Path) -> None:
    """The repo is public, and a profile holds for every project of its stack."""
    text = text_of(path)
    for name in PROJECT_NAMES:
        assert name not in text, name


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_profile_keeps_the_template_intro(path: Path) -> None:
    """The title, the layer order, and the rule format stay; the template note goes."""
    profile = intro(text_of(path))
    rule_format = paragraph(intro(text_of(TEMPLATE)), "Each rule")
    assert profile.startswith(f"# {path.stem} profile\n")
    assert (
        "This profile wins over the shared rules in `engineering.md`, and the project"
        " rules in `docs/engineering.md` win over it (`docs/adr/0011`)." in profile
    )
    assert rule_format in profile
    assert "This file is a template" not in profile


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("heading", PROFILE_SECTIONS)
def test_profile_drops_the_template_descriptions(path: Path, heading: str) -> None:
    """The description paragraph of each template section is gone."""
    description = section(TEMPLATE.read_text(encoding="utf-8"), heading).strip()
    assert description not in text_of(path)


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_sources_have_a_title_and_an_https_url(path: Path) -> None:
    """Each bullet of `## Sources` is `- <short name>: [<title>](https://...)`."""
    entries = list_items(section(text_of(path), "Sources"))
    assert entries
    for entry in entries:
        assert SOURCE_ENTRY.fullmatch(entry), entry


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_rules_cite_listed_sources(path: Path) -> None:
    """Each rule ends with `Source:` and short names that `## Sources` lists."""
    text = text_of(path)
    assert uncited_rules(rule_bullets(text), source_names(text)) == []


def test_source_check_allows_replaces_and_catches_a_missing_source() -> None:
    """A trailing `Replaces:` passes; no `Source:` or an unlisted name fails."""
    listed = ["Sample docs"]
    replaces = (
        "- **Sample.** Text. Source: Sample docs."
        " Replaces: engineering.md **Catch narrowly.**"
    )
    no_source = "- **Sample.** Text."
    unlisted = "- **Sample.** Text. Source: Other docs."
    assert uncited_rules([replaces], listed) == []
    assert uncited_rules([no_source, unlisted], listed) == [no_source, unlisted]


# The rules and metrics of the spec of each profile.


@pytest.mark.parametrize("path", SPEC_RULES, ids=lambda p: p.stem)
@pytest.mark.parametrize("heading", RULE_SECTIONS)
def test_profile_holds_the_rules_of_each_section(path: Path, heading: str) -> None:
    """Each rule section holds exactly the rules of the spec, in order."""
    rules = SPEC_RULES[path]
    assert rule_names(text_of(path), heading) == rules[heading]
    assert len(rule_bullets(text_of(path))) == sum(map(len, rules.values()))


@pytest.mark.parametrize("path", SPEC_RULES, ids=lambda p: p.stem)
def test_profile_replaces_only_the_spec_rules(path: Path) -> None:
    """Only the rules that the spec names replace a shared rule, and only that one."""
    replacing = {}
    for line in rule_bullets(text_of(path)):
        match = RULE_NAME.match(line)
        assert match, line
        replacing.update({match.group(1): name for name in REPLACES.findall(line)})
    assert replacing == SPEC_REPLACES.get(path, {})


@pytest.mark.parametrize("path", SPEC_METRICS, ids=lambda p: p.stem)
@pytest.mark.parametrize("metric", METRICS)
def test_profile_metrics_row(path: Path, metric: str) -> None:
    """Each row names the tool and command of the spec, with a `shared` threshold."""
    tool, command = SPEC_METRICS[path][metric]
    assert metrics_cells(text_of(path), metric) == [
        f"`{metric}`",
        tool,
        command,
        "shared",
    ]


# The checks over more than one profile, with the data of each profile.
# The checks of one profile only are in `test_<profile>_profile.py`.


# A rule that needs a feature of the app starts with its condition.
FEATURE_CONDITIONS = {
    (FASTAPI, "SQLAlchemy 2.0 style."): "When the project uses SQLAlchemy",
    (FASTAPI, "Schema changes through Alembic."): (
        "When the project has a relational database"
    ),
    (KOTLIN_ANDROID, "Room and DataStore."): "When the app stores data",
    (KOTLIN_ANDROID, "Room migrations, never destructive."): "When the app uses Room",
    (SWIFT_IOS, "A generated Xcode project."): "When the project generates",
    (SWIFT_IOS, "SwiftData or Core Data."): "When the app stores data",
    (SWIFT_IOS, "A CloudKit schema only grows."): "When the app syncs with CloudKit",
}


@pytest.mark.parametrize(
    ("path", "name"), FEATURE_CONDITIONS, ids=lambda v: getattr(v, "stem", v)
)
def test_feature_rules_say_when_they_apply(path: Path, name: str) -> None:
    """A rule for a tool or feature that many projects lack names its condition."""
    assert profile_rule(path, name).startswith(FEATURE_CONDITIONS[path, name])


@pytest.mark.parametrize("path", STACK_NAMES, ids=lambda p: p.stem)
def test_first_sentence_names_only_its_stack(path: Path) -> None:
    """The profile says which stack it is for, and names no other stack."""
    first = first_sentence(path)
    names = STACK_NAMES[path]
    for name in names:
        assert name in first, name
    for other in set(STACKS) - set(names):
        assert other not in first, other


@pytest.mark.parametrize("path", STACK_NAMES, ids=lambda p: p.stem)
def test_metrics_name_anonymous_functions_by_line(path: Path) -> None:
    """A function with no own name is `<path>:<line>`, based through the diff hunks."""
    notes = metrics_notes(path)
    assert "`<path>:<line>`" in notes
    assert "hunks of `git diff <merge base>`" in notes
    assert "has `—`" in notes


@pytest.mark.parametrize("path", [NEXTJS, NESTJS, KOTLIN_ANDROID], ids=lambda p: p.stem)
def test_sources_list_the_stack_docs_first(path: Path) -> None:
    """The official docs of the stack come before every other source."""
    names = source_names(text_of(path))
    docs = [name for name in names if name.startswith(f"{STACK_NAMES[path][0]} ")]
    assert docs
    assert names[: len(docs)] == docs


@pytest.mark.parametrize("path", CONSOLE_RULES, ids=lambda p: p.stem)
def test_scripts_may_read_the_environment_and_print(path: Path) -> None:
    """Only a script in `scripts/` reads `process.env` or prints its output."""
    settings = profile_rule(path, "Settings read once.")
    console = profile_rule(path, CONSOLE_RULES[path])
    assert "except a script in `scripts/`" in settings
    assert "App code does not call `console.log`." in console
    assert "A script in `scripts/` may print" in console


# The skip sentences of the metrics notes of each profile.
SKIPS = {
    FASTAPI: [
        "`crap` skips `tests/`.",
        (
            "`duplication` skips `tests/` and the Alembic migration scripts in every"
            " `versions/` folder of an Alembic script directory:"
            " `**/migrations/versions/` and `**/alembic/versions/`."
        ),
    ],
    NEXTJS: [
        "`crap` skips the `app/` folder, the tests, and `scripts/`:",
        "`duplication` skips the tests: `e2e/`, `tests/`, and `**/*.test.ts`.",
        "Both skip `.next/` and `next-env.d.ts`.",
    ],
    NESTJS: [
        (
            "`crap` skips the tests, `**/*.spec.ts` and `test/`, and `src/main.ts`,"
            " which the testing module does not run."
        ),
        (
            "`duplication` skips the tests, `**/*.spec.ts` and `test/`, and the"
            " migration folders `**/migrations/` and `drizzle/`."
        ),
        "Both skip `dist/`.",
    ],
    KOTLIN_ANDROID: [
        (
            "`crap` measures only `src/main/` of each module: it skips the tests,"
            " `src/test/` and `src/androidTest/`, and it skips functions annotated"
            " `@Composable`, which Kover excludes with `annotatedBy`,"
        ),
        "`duplication` skips the tests.",
        (
            "Every metric skips `build/` folders, generated code, and the Gradle build"
            " files (`*.gradle.kts`)."
        ),
    ],
    SWIFT_IOS: [
        "so `complexity` and `crap` do not measure computed properties,",
        "`crap` skips the test targets (`Tests/`, `*Tests/`, and `UITests/`).",
        (
            "On Linux, only the package command of `crap` runs, so `crap` skips every"
            " target that is not a local Swift package there."
        ),
        "`duplication` skips the test targets.",
        "Every metric skips `.build/`, `DerivedData/`, and a generated `*.xcodeproj`.",
    ],
}


@pytest.mark.parametrize("path", SKIPS, ids=lambda p: p.stem)
def test_metrics_notes_name_the_skips(path: Path) -> None:
    """The notes below the metrics table name what each metric skips."""
    notes = metrics_notes(path)
    for sentence in SKIPS[path]:
        assert sentence in notes, sentence
