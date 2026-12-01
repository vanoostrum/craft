# Copyright (C) 2026 Theo van Oostrum
"""Every stack profile follows `_template.md`, and holds the rules of its spec."""

import re
from pathlib import Path

import pytest

from tests.skill_text import (
    EMAIL,
    PROFILE_SECTIONS,
    PROFILES,
    RULE_NAME,
    TEMPLATE,
    bullet,
    has_profile_sections,
    section,
    shared_rule_names,
    table_row,
)

PROFILE_FILES = sorted(p for p in PROFILES.glob("*.md") if not p.name.startswith("_"))
RULE_SECTIONS = ["Structure", "Naming", "Libraries", "Error handling"]
METRICS = ["complexity", "crap", "duplication", "file length"]
REPLACES = re.compile(r"Replaces: engineering\.md \*\*(.+?)\*\*")
THRESHOLD = re.compile(r"shared|\d+(?:\.\d+)?")
SOURCE_ENTRY = re.compile(r"- (.+?): \[.+?\]\(https://\S+\)")
CITED = re.compile(r" Source: (.+?)\.(?: Replaces: engineering\.md \*\*.+?\*\*)?$")
PROJECT_NAMES = ["LibRag", "Craft Console", "NapTime", "Nap Time"]

FASTAPI = PROFILES / "python-fastapi.md"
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

NEXTJS = PROFILES / "nextjs.md"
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
NESTJS = PROFILES / "nestjs.md"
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
SWIFT_IOS = PROFILES / "swift-ios.md"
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
    SWIFT_IOS: SWIFT_IOS_RULES,
}
SPEC_METRICS = {
    FASTAPI: FASTAPI_METRICS,
    NEXTJS: NEXTJS_METRICS,
    NESTJS: NESTJS_METRICS,
    SWIFT_IOS: SWIFT_IOS_METRICS,
}
SPEC_REPLACES = {
    NESTJS: {"Controller, service, and the ORM's repository.": "Few layers."}
}
STACK_NAMES = {NEXTJS: ["Next.js"], NESTJS: ["NestJS"], SWIFT_IOS: ["Swift", "iOS"]}
CONSOLE_RULES = {NEXTJS: "No stray console output.", NESTJS: "Logger, not console."}
STACKS = ["FastAPI", "Python", "Next.js", "NestJS", "Swift", "iOS", "Kotlin", "Android"]


def text_of(path: Path) -> str:
    """Return the text of a profile file."""
    return path.read_text(encoding="utf-8")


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


def profile_rule(path: Path, name: str) -> str:
    """Return the text of one rule of a profile after its bold name."""
    return bullet(text_of(path), name).strip()


def first_sentence(path: Path) -> str:
    """Return the first sentence of a profile, below its title."""
    return text_of(path).split("\n\n", 2)[1].split(". ", 1)[0]


def source_names(text: str) -> list[str]:
    """Return the short names that `## Sources` of a profile lists."""
    lines = section(text, "Sources").splitlines()
    return [m.group(1) for line in lines if (m := SOURCE_ENTRY.fullmatch(line))]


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
    intro = text_of(path).split("\n## ", 1)[0]
    template_intro = TEMPLATE.read_text(encoding="utf-8").split("\n## ", 1)[0]
    rule_format = next(
        p for p in template_intro.split("\n\n") if p.startswith("Each rule")
    )
    assert intro.startswith(f"# {path.stem} profile\n")
    assert (
        "This profile wins over the shared rules in `engineering.md`, and the project"
        " rules in `docs/engineering.md` win over it (`docs/adr/0011`)." in intro
    )
    assert rule_format in intro
    assert "This file is a template" not in intro


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("heading", PROFILE_SECTIONS)
def test_profile_drops_the_template_descriptions(path: Path, heading: str) -> None:
    """The description paragraph of each template section is gone."""
    description = section(TEMPLATE.read_text(encoding="utf-8"), heading).strip()
    assert description not in text_of(path)


@pytest.mark.parametrize("path", PROFILE_FILES, ids=lambda p: p.stem)
def test_sources_have_a_title_and_an_https_url(path: Path) -> None:
    """Each bullet of `## Sources` is `- <short name>: [<title>](https://...)`."""
    lines = section(text_of(path), "Sources").splitlines()
    bullets = [line for line in lines if line.startswith("- ")]
    assert bullets
    for line in bullets:
        assert SOURCE_ENTRY.fullmatch(line), line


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


def test_fastapi_metrics_name_the_skips() -> None:
    """`crap` skips the tests; `duplication` skips the tests and Alembic migrations."""
    lines = section(text_of(FASTAPI), "Metrics").splitlines()
    skips = next(line for line in lines if line.startswith("`crap` skips"))
    assert skips.startswith("`crap` skips `tests/`. `duplication` skips `tests/`")
    assert "`**/migrations/versions/`" in skips
    assert "`**/alembic/versions/`" in skips


# The python-fastapi rules that the owner shaped at its spec gate.


def test_database_rules_say_when_they_apply() -> None:
    """The SQLAlchemy and Alembic rules hold only for a project that has the tool."""
    assert profile_rule(FASTAPI, "SQLAlchemy 2.0 style.").startswith(
        "When the project uses SQLAlchemy"
    )
    assert profile_rule(FASTAPI, "Schema changes through Alembic.").startswith(
        "When the project has a relational database"
    )


def test_cli_entry_point_may_read_the_environment_and_print() -> None:
    """Only the entry point of a command-line tool reads `os.environ` or prints."""
    settings = profile_rule(FASTAPI, "Settings read once.")
    printing = profile_rule(FASTAPI, "Logging, not print.")
    assert (
        "No other code reads `os.environ`, except the entry point of a command-line"
        " tool" in settings
    )
    assert "App code does not call `print`." in printing
    assert "The entry point of a command-line tool may print" in printing


def test_broad_catches_name_the_three_places() -> None:
    """A re-raise around a library, a log at a loop top, and the app-level handler."""
    text = profile_rule(FASTAPI, "Broad catches in three places only.")
    assert "raise <DomainError>(...) from error" in text
    assert "At the top of a loop or process" in text
    assert "`logger.exception`" in text
    assert "The app-level `Exception` handler" in text
    assert "never ends with only a `# noqa: BLE001` comment" in text


def test_one_error_body_shape_covers_every_error() -> None:
    """The 404, 405, 422, and 500, the three handlers, and the 500 test client."""
    text = profile_rule(FASTAPI, "One error body shape.")
    for status in ["404", "405", "422", "500"]:
        assert f"the {status}" in text, status
    assert "`app.add_exception_handler`" in text
    for handler in [
        "`RequestValidationError`",
        "Starlette's `HTTPException`",
        "`Exception`",
    ]:
        assert handler in text, handler
    assert "does not log" in text
    assert "`TestClient(app, raise_server_exceptions=False)`" in text


# The nextjs profile.


@pytest.mark.parametrize("path", STACK_NAMES, ids=lambda p: p.stem)
def test_first_sentence_names_only_its_stack(path: Path) -> None:
    """The profile says which stack it is for, and names no other stack."""
    first = first_sentence(path)
    for stack in STACKS:
        assert (stack in first) == (stack in STACK_NAMES[path]), stack


def metrics_notes(path: Path) -> str:
    """Return the text of `## Metrics` below its table."""
    lines = section(text_of(path), "Metrics").splitlines()
    return "\n".join(line for line in lines if not line.startswith("|"))


@pytest.mark.parametrize("path", STACK_NAMES, ids=lambda p: p.stem)
def test_metrics_name_anonymous_functions_by_line(path: Path) -> None:
    """A function with no own name is `<path>:<line>`, based through the diff hunks."""
    notes = metrics_notes(path)
    assert "`<path>:<line>`" in notes
    assert "hunks of `git diff <merge base>`" in notes
    assert "has `—`" in notes


def test_nextjs_metrics_name_the_skips() -> None:
    """`crap` skips `app/`, the tests, and `scripts/`; both skip the build output."""
    notes = metrics_notes(NEXTJS)
    assert "`crap` skips the `app/` folder, the tests, and `scripts/`" in notes
    assert (
        "`duplication` skips the tests: `e2e/`, `tests/`, and `**/*.test.ts`" in notes
    )
    assert "Both skip `.next/` and `next-env.d.ts`." in notes


@pytest.mark.parametrize("path", [NEXTJS, NESTJS], ids=lambda p: p.stem)
def test_sources_list_the_stack_docs_first(path: Path) -> None:
    """The official docs of the stack come before every other source."""
    names = source_names(text_of(path))
    docs = [name for name in names if name.startswith(f"{STACK_NAMES[path][0]} ")]
    assert docs
    assert names[: len(docs)] == docs


def test_nextjs_profile_names_no_repo_and_no_email() -> None:
    """The repo is public: no project repo name and no email address."""
    text = text_of(NEXTJS)
    assert "craft-console" not in text
    assert EMAIL.search(text) is None


def test_nextjs_version_rule_names_the_changes_of_15_and_16() -> None:
    """Async request APIs from 15; `proxy.ts` and no `next lint` from 16."""
    text = profile_rule(NEXTJS, "The APIs of the installed Next.js version.")
    from_15 = text.split("From 15, ", 1)[1].split("From 16, ", 1)[0]
    from_16 = text.split("From 16, ", 1)[1]
    for api in ["`params`", "`searchParams`", "`cookies()`", "`headers()`"]:
        assert api in from_15, api
    assert "async" in from_15
    assert "`proxy.ts` replaces `middleware.ts`" in from_16
    assert "`next lint` is gone" in from_16


def test_nextjs_rethrow_rule_names_unstable_rethrow() -> None:
    """A `catch` around `notFound()` or `redirect()` rethrows the control flow."""
    assert "`unstable_rethrow(error)`" in profile_rule(
        NEXTJS, "Rethrow Next.js control flow."
    )


@pytest.mark.parametrize("path", CONSOLE_RULES, ids=lambda p: p.stem)
def test_scripts_may_read_the_environment_and_print(path: Path) -> None:
    """Only a script in `scripts/` reads `process.env` or prints its output."""
    settings = profile_rule(path, "Settings read once.")
    console = profile_rule(path, CONSOLE_RULES[path])
    assert "except a script in `scripts/`" in settings
    assert "App code does not call `console.log`." in console
    assert "A script in `scripts/` may print" in console


# The nestjs profile.


def test_nestjs_metrics_name_the_skips() -> None:
    """`crap` skips the tests and `main.ts`; `duplication` the tests and migrations."""
    notes = metrics_notes(NESTJS)
    crap = next(line for line in notes.splitlines() if line.startswith("`crap` skips"))
    for path in ["`**/*.spec.ts`", "`test/`", "`src/main.ts`"]:
        assert path in crap, path
    duplication = crap.split("`duplication` skips", 1)[1]
    for path in ["`**/*.spec.ts`", "`test/`", "`**/migrations/`", "`drizzle/`"]:
        assert path in duplication, path
    assert "Both skip `dist/`." in crap


def test_nestjs_version_rule_names_express_5_and_esm() -> None:
    """From 11 the Express adapter runs Express 5; from 12 Nest is ESM only."""
    text = profile_rule(NESTJS, "The APIs of the installed NestJS version.")
    assert "From 11, the Express adapter runs Express 5" in text
    assert "From 12, Nest's packages are ESM only" in text


def test_nestjs_strict_typescript_turns_no_explicit_any_back_on() -> None:
    """`nest new` turns `typescript/no-explicit-any` off; the profile turns it on."""
    assert "`typescript/no-explicit-any`" in profile_rule(NESTJS, "Strict TypeScript.")


def test_nestjs_main_gets_the_port_from_config_service() -> None:
    """`main.ts` reads no `process.env` either."""
    assert "`main.ts` gets the port from `ConfigService`" in profile_rule(
        NESTJS, "Settings read once."
    )


def test_nestjs_schema_pipe_names_its_version() -> None:
    """`StandardSchemaValidationPipe` and `@Body({ schema })` need NestJS 12.1."""
    text = profile_rule(NESTJS, "Parse outside data at the boundary.")
    assert "From NestJS 12.1" in text
    assert "`StandardSchemaValidationPipe`" in text


# The swift-ios profile.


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
