# Copyright (C) 2026 Theo van Oostrum
"""Every stack profile follows `_template.md`; `python-fastapi` holds its rules."""

import re
from pathlib import Path

import pytest

from tests.skill_text import (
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
SOURCE_CITATION = re.compile(r" Source: (.+)\.$")
REPLACES_CLAUSE = re.compile(r" Replaces: engineering\.md \*\*.+?\*\*$")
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
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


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


# Criterion 8: the checks that hold for every profile.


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


# Criterion 1: the shape of the python-fastapi and nestjs profiles.


@pytest.mark.parametrize("path", [FASTAPI, NESTJS], ids=lambda p: p.stem)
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


@pytest.mark.parametrize("path", [FASTAPI, NESTJS], ids=lambda p: p.stem)
@pytest.mark.parametrize("heading", PROFILE_SECTIONS)
def test_profile_drops_the_template_descriptions(path: Path, heading: str) -> None:
    """The description paragraph of each template section is gone."""
    description = section(TEMPLATE.read_text(encoding="utf-8"), heading).strip()
    assert description not in text_of(path)


# Criterion 2: the rules of each section.


@pytest.mark.parametrize("heading", RULE_SECTIONS)
def test_fastapi_profile_holds_the_rules_of_each_section(heading: str) -> None:
    """Each rule section holds exactly the rules of the spec, in order."""
    assert rule_names(text_of(FASTAPI), heading) == FASTAPI_RULES[heading]
    assert len(rule_bullets(text_of(FASTAPI))) == sum(map(len, FASTAPI_RULES.values()))


# Criteria 3 and 6: sources, for every profile.


def source_names(text: str) -> list[str]:
    """Return the short names that `## Sources` lists."""
    lines = section(text, "Sources").splitlines()
    return [m.group(1) for line in lines if (m := SOURCE_ENTRY.fullmatch(line))]


def cited_sources(line: str) -> list[str]:
    """Return the short names after `Source:`, past a trailing `Replaces:` clause."""
    match = SOURCE_CITATION.search(REPLACES_CLAUSE.sub("", line))
    if not match:
        return []
    return str(match.group(1)).split("; ")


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
    listed = set(source_names(text))
    for line in rule_bullets(text):
        names = cited_sources(line)
        assert names, line
        for name in names:
            assert name in listed, (name, line)


def test_source_citation_reads_past_a_replaces_clause() -> None:
    """A rule that replaces a shared rule still cites its sources."""
    line = "- **Sample.** Text. Source: A; B. Replaces: engineering.md **Few layers.**"
    assert cited_sources(line) == ["A", "B"]
    assert cited_sources("- **Sample.** Text with no source.") == []


# Criterion 4: no rule replaces a shared rule.


def test_fastapi_profile_replaces_no_shared_rule() -> None:
    """The profile narrows shared rules, and replaces none."""
    for line in rule_bullets(text_of(FASTAPI)):
        assert "Replaces:" not in line, line


# Criterion 5: the metrics table and its skips.


@pytest.mark.parametrize("metric", METRICS)
def test_fastapi_metrics_row(metric: str) -> None:
    """Each row names the tool and command of the spec, with a `shared` threshold."""
    tool, command = FASTAPI_METRICS[metric]
    assert metrics_cells(text_of(FASTAPI), metric) == [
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


# Criterion 9: the scope of the rules the owner shaped at the spec gate.


def fastapi_rule(name: str) -> str:
    """Return the text of one python-fastapi rule after its bold name."""
    return bullet(text_of(FASTAPI), name).strip()


def test_database_rules_say_when_they_apply() -> None:
    """The SQLAlchemy and Alembic rules hold only for a project that has the tool."""
    assert fastapi_rule("SQLAlchemy 2.0 style.").startswith(
        "When the project uses SQLAlchemy"
    )
    assert fastapi_rule("Schema changes through Alembic.").startswith(
        "When the project has a relational database"
    )


def test_cli_entry_point_may_read_the_environment_and_print() -> None:
    """Only the entry point of a command-line tool reads `os.environ` or prints."""
    settings = fastapi_rule("Settings read once.")
    printing = fastapi_rule("Logging, not print.")
    assert (
        "No other code reads `os.environ`, except the entry point of a command-line"
        " tool" in settings
    )
    assert "App code does not call `print`." in printing
    assert "The entry point of a command-line tool may print" in printing


def test_broad_catches_name_the_three_places() -> None:
    """A re-raise around a library, a log at a loop top, and the app-level handler."""
    text = fastapi_rule("Broad catches in three places only.")
    assert "raise <DomainError>(...) from error" in text
    assert "At the top of a loop or process" in text
    assert "`logger.exception`" in text
    assert "The app-level `Exception` handler" in text
    assert "never ends with only a `# noqa: BLE001` comment" in text


def test_one_error_body_shape_covers_every_error() -> None:
    """The 404, 405, 422, and 500, the three handlers, and the 500 test client."""
    text = fastapi_rule("One error body shape.")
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


# CRAFT-112 criterion 3: the rules of each nestjs section.


@pytest.mark.parametrize("heading", RULE_SECTIONS)
def test_nestjs_profile_holds_the_rules_of_each_section(heading: str) -> None:
    """Each rule section holds exactly the rules of the spec, in order."""
    assert rule_names(text_of(NESTJS), heading) == NESTJS_RULES[heading]
    assert len(rule_bullets(text_of(NESTJS))) == sum(map(len, NESTJS_RULES.values()))


# CRAFT-112 criterion 5: one rule replaces Few layers.


def test_nestjs_profile_replaces_only_few_layers() -> None:
    """Only the controller and service rule replaces a shared rule."""
    replacing = [line for line in rule_bullets(text_of(NESTJS)) if "Replaces:" in line]
    assert len(replacing) == 1
    match = RULE_NAME.match(replacing[0])
    assert match
    assert match.group(1) == "Controller, service, and the ORM's repository."
    assert REPLACES.findall(replacing[0]) == ["Few layers."]


# CRAFT-112 criterion 6: the nestjs metrics table and the lines below it.


@pytest.mark.parametrize("metric", METRICS)
def test_nestjs_metrics_row(metric: str) -> None:
    """Each row names the tool and command of the spec, with a `shared` threshold."""
    tool, command = NESTJS_METRICS[metric]
    assert metrics_cells(text_of(NESTJS), metric) == [
        f"`{metric}`",
        tool,
        command,
        "shared",
    ]


def nestjs_metrics_notes() -> str:
    """Return the text of `## Metrics` below its table."""
    lines = section(text_of(NESTJS), "Metrics").splitlines()
    return "\n".join(line for line in lines if not line.startswith("|"))


def test_nestjs_metrics_name_anonymous_functions_by_line() -> None:
    """An anonymous function is `<path>:<line>`, with its base from the diff hunks."""
    notes = nestjs_metrics_notes()
    assert "`<path>:<line>`" in notes
    assert "the hunks of `git diff <merge base>`" in notes
    assert "has `—`" in notes


def test_nestjs_metrics_name_the_skips() -> None:
    """`crap` skips the tests and `main.ts`; `duplication` the tests and migrations."""
    notes = nestjs_metrics_notes()
    crap = next(line for line in notes.splitlines() if line.startswith("`crap` skips"))
    for path in ["`**/*.spec.ts`", "`test/`", "`src/main.ts`"]:
        assert path in crap, path
    duplication = crap.split("`duplication` skips", 1)[1]
    for path in ["`**/*.spec.ts`", "`test/`", "`**/migrations/`", "`drizzle/`"]:
        assert path in duplication, path
    assert "Both skip `dist/`." in crap


# CRAFT-112 criterion 8: no email address and no project name.


def test_nestjs_profile_holds_no_email_address() -> None:
    """The repo is public: the profile names no person."""
    assert EMAIL.findall(text_of(NESTJS)) == []


# CRAFT-112 criteria 9 and 11: the rules that depend on a version or a place.


def nestjs_rule(name: str) -> str:
    """Return the text of one nestjs rule after its bold name."""
    return bullet(text_of(NESTJS), name).strip()


def test_nestjs_version_rule_names_express_5_and_esm() -> None:
    """From 11 the Express adapter runs Express 5; from 12 Nest is ESM only."""
    text = nestjs_rule("The APIs of the installed NestJS version.")
    assert "From 11, the Express adapter runs Express 5" in text
    assert "From 12, Nest's packages are ESM only" in text


def test_nestjs_strict_typescript_turns_no_explicit_any_back_on() -> None:
    """`nest new` turns `typescript/no-explicit-any` off; the profile turns it on."""
    assert "`typescript/no-explicit-any`" in nestjs_rule("Strict TypeScript.")


def test_nestjs_scripts_may_read_the_environment_and_print() -> None:
    """Only a script in `scripts/` reads `process.env` or prints."""
    settings = nestjs_rule("Settings read once.")
    printing = nestjs_rule("Logger, not console.")
    assert "except a script in `scripts/`" in settings
    assert "App code does not call `console.log`." in printing
    assert "A script in `scripts/` may print" in printing


def test_nestjs_main_gets_the_port_from_config_service() -> None:
    """`main.ts` reads no `process.env` either."""
    assert "`main.ts` gets the port from `ConfigService`" in nestjs_rule(
        "Settings read once."
    )


def test_nestjs_schema_pipe_names_its_version() -> None:
    """`StandardSchemaValidationPipe` and `@Body({ schema })` need NestJS 12.1."""
    text = nestjs_rule("Parse outside data at the boundary.")
    assert "From NestJS 12.1" in text
    assert "`StandardSchemaValidationPipe`" in text


# CRAFT-112 criteria 1 and 7: the first sentence and the order of the sources.

OTHER_STACKS = ["FastAPI", "Python", "Next.js", "Swift", "iOS", "Kotlin", "Android"]


def test_nestjs_first_sentence_names_only_nestjs() -> None:
    """The first sentence names the NestJS stack and no other stack."""
    intro = text_of(NESTJS).split("\n## ", 1)[0]
    first = intro.split("\n\n")[1].split(". ", 1)[0]
    assert "NestJS" in first
    for stack in OTHER_STACKS:
        assert stack not in first, stack


def test_nestjs_docs_come_first_in_sources() -> None:
    """The official NestJS docs lead `## Sources`, before every other source."""
    lines = section(text_of(NESTJS), "Sources").splitlines()
    urls = [line for line in lines if line.startswith("- ")]
    nest_docs = [
        i for i, line in enumerate(urls) if "](https://docs.nestjs.com/" in line
    ]
    assert nest_docs == list(range(len(nest_docs)))
    assert nest_docs
