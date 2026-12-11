# Copyright (C) 2026 Theo van Oostrum
"""The nestjs profile holds the rules of its spec that no other profile has."""

from tests.skill_text import NESTJS, profile_rule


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
