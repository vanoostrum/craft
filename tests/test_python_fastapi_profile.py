# Copyright (C) 2026 Theo van Oostrum
"""The python-fastapi profile holds the rules of its spec that no other profile has."""

from tests.skill_text import FASTAPI, profile_rule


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
