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


# Criterion 2: the rules of each section.


@pytest.mark.parametrize("heading", RULE_SECTIONS)
def test_fastapi_profile_holds_the_rules_of_each_section(heading: str) -> None:
    """Each rule section holds exactly the rules of the spec, in order."""
    assert rule_names(text_of(FASTAPI), heading) == FASTAPI_RULES[heading]
    assert len(rule_bullets(text_of(FASTAPI))) == sum(map(len, FASTAPI_RULES.values()))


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
