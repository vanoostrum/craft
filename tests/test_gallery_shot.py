# Copyright (C) 2026 Theo van Oostrum
"""`gallery-shot` checks its arguments, and opens each platform at its window size."""

import os
import subprocess
from pathlib import Path

import pytest

from tests.skill_text import GALLERY, section, table

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins" / "craft" / "skills" / "rules" / "scripts" / "gallery-shot"


# A browser that writes the screenshot and records its window size.
FAKE_BROWSER = """#!/bin/sh
for arg in "$@"; do
  case "$arg" in
  --window-size=*) echo "${arg#--window-size=}" > "$FAKE_BROWSER_LOG" ;;
  --screenshot=*) echo png > "${arg#--screenshot=}" ;;
  esac
done
"""


def run_script(
    project: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the script from a project's root."""
    return subprocess.run(  # noqa: S603 - runs the script under test.
        [str(SCRIPT), *args],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def platforms() -> dict[str, str]:
    """Return the window of each platform in the gallery rules, as `<w>,<h>`."""
    rows = table(section(GALLERY.read_text(encoding="utf-8"), "Platforms"))
    return {
        row["Platform"].strip("`"): row["Window"].replace("\u00d7", ",") for row in rows
    }


@pytest.mark.parametrize("platform", platforms())
def test_opens_each_platform_at_its_window(tmp_path: Path, platform: str) -> None:
    """The browser opens at the window size of the gallery rules' platform table."""
    page = tmp_path / "design" / "pages" / "a" / "default.html"
    page.parent.mkdir(parents=True)
    page.write_text("<p>a</p>", encoding="utf-8")
    browser = tmp_path / "browser"
    browser.write_text(FAKE_BROWSER, encoding="utf-8")
    browser.chmod(0o755)
    log = tmp_path / "window.log"
    env = {**os.environ, "CRAFT_BROWSER": str(browser), "FAKE_BROWSER_LOG": str(log)}

    result = run_script(
        tmp_path, str(page.relative_to(tmp_path)), platform, "out", env=env
    )

    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").strip() == platforms()[platform]


def test_unknown_platform_names_the_table_platforms(tmp_path: Path) -> None:
    """The unknown-platform message names the platforms of the gallery rules."""
    result = run_script(tmp_path, "design/pages/a/default.html", "tv", str(tmp_path))
    named = result.stderr.split("Use ", 1)[1].rstrip(".\n")
    assert set(named.replace(", or ", ", ").split(", ")) == set(platforms())


def test_rejects_an_unknown_platform(tmp_path: Path) -> None:
    """A platform outside the gallery rules is an error."""
    result = run_script(tmp_path, "design/pages/a/default.html", "tv", str(tmp_path))
    assert result.returncode != 0
    assert "unknown platform 'tv'" in result.stderr


def test_rejects_a_missing_page(tmp_path: Path) -> None:
    """A page that is not in the project's design/ is an error."""
    result = run_script(tmp_path, "pages/a/default.html", "mobile", str(tmp_path))
    assert result.returncode != 0
    assert "no gallery page design/pages/a/default.html" in result.stderr
