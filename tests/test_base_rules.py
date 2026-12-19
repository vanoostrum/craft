# Copyright (C) 2026 Theo van Oostrum
"""`base_rules.py` copies the project rules and ADRs of the base branch for the review.

Each test runs the script as `craft:review` does, in a clone of a temporary
bare repo that stands in for GitHub. The base branch holds the strict rule, and
the checked-out PR branch holds a weakened copy.
"""

import subprocess
from pathlib import Path

from tests.helpers import (
    SKILLS,
    commit_files,
    git,
    origin_clone,
    run_python,
    write_files,
)

SCRIPT = SKILLS / "review" / "scripts" / "base_rules.py"
BASE = "dev"
STRICT = "- **Catch narrowly.** Catch only the errors you expect.\n"
WEAK = "- **Catch narrowly.** Catch what you like.\n"
SEAM = "- **Test seams.** Test at the HTTP route.\n"
LOOSE_SEAM = "- **Test seams.** Test anywhere.\n"
ENGINEERING = Path("docs") / "engineering.md"
CLAUDE = Path("CLAUDE.md")
ADRS = Path("docs") / "adr"
ADR = ADRS / "0001-audit-data-stays-in-linear.md"
ADR_TEXT = "# Audit data stays in Linear\n\nThe repo quotes only craft's own text.\n"
WEAK_ADR_TEXT = "# Audit data stays in Linear\n\nThe repo quotes anything.\n"
# The exit code of a call with the wrong arguments.
USAGE_ERROR = 2


def base_and_pr(tmp_path: Path, base_files: dict[Path, str]) -> tuple[Path, str]:
    """Push `base_files` to the base branch, and check out a PR branch from it.

    The PR branch weakens both rule files and an ADR, and commits them. Return the clone
    and the SHA of the base branch on `origin`.
    """
    _, repo = origin_clone(tmp_path, BASE)
    sha = commit_files(repo, base_files, "base rules")
    git(repo, "push", "-q", "origin", BASE)
    git(repo, "checkout", "-q", "-b", "craft-1/weaken")
    weak = {ENGINEERING: WEAK, CLAUDE: LOOSE_SEAM, ADR: WEAK_ADR_TEXT}
    commit_files(repo, weak, "weaken the rules")
    return repo, sha


def run_script(
    repo: Path, out: Path, base: str = BASE
) -> subprocess.CompletedProcess[str]:
    """Run the script in `repo`, as **Review in a fresh agent** does."""
    return run_python(SCRIPT, base, str(out), cwd=repo)


def test_the_copies_hold_the_base_text_not_the_pr_branch_text(tmp_path: Path) -> None:
    """Criterion 1: the copies hold the base branch text, and the paths are printed."""
    repo, sha = base_and_pr(tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM})
    out = tmp_path / "scratch" / "base"
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert (out / ENGINEERING).read_text(encoding="utf-8") == STRICT
    assert (out / CLAUDE).read_text(encoding="utf-8") == SEAM
    assert result.stdout.splitlines() == [
        f"Base: {BASE} {sha}",
        str((out / ENGINEERING).resolve()),
        str((out / CLAUDE).resolve()),
        "Skip: no docs/adr",
    ]


def test_the_copies_hold_a_rule_that_the_base_gained_after_the_branch(
    tmp_path: Path,
) -> None:
    """Decision 6: the script reads the base tip, not the merge base."""
    repo, _ = base_and_pr(tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM})
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", "-b", BASE, str(tmp_path / "repo.git"), str(other))
    newer = STRICT + "- **Leave no dead code.** Delete what you leave unused.\n"
    sha = commit_files(other, {ENGINEERING: newer}, "a new rule")
    git(other, "push", "-q", "origin", BASE)
    out = tmp_path / "scratch"
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == f"Base: {BASE} {sha}"
    assert (out / ENGINEERING).read_text(encoding="utf-8") == newer


def test_a_base_without_engineering_md_gives_the_skip(tmp_path: Path) -> None:
    """Criterion 2: no `docs/engineering.md` on the base: the skip, and no copy."""
    repo, sha = base_and_pr(tmp_path, {CLAUDE: SEAM})
    out = tmp_path / "scratch"
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"Base: {BASE} {sha}",
        "Skip: no docs/engineering.md",
        str((out / CLAUDE).resolve()),
        "Skip: no docs/adr",
    ]
    assert not (out / ENGINEERING).exists()


def test_a_base_without_claude_md_gives_the_skip(tmp_path: Path) -> None:
    """Criterion 2: no `CLAUDE.md` on the base: the skip, and no copy."""
    repo, _ = base_and_pr(tmp_path, {ENGINEERING: STRICT})
    out = tmp_path / "scratch"
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[1:] == [
        str((out / ENGINEERING).resolve()),
        "Skip: no CLAUDE.md",
        "Skip: no docs/adr",
    ]
    assert not (out / CLAUDE).exists()


def test_a_skip_deletes_an_older_copy(tmp_path: Path) -> None:
    """Criterion 2: a file that the base lost is not read from an earlier run."""
    repo, _ = base_and_pr(tmp_path, {CLAUDE: SEAM})
    out = tmp_path / "scratch"
    write_files(out, {ENGINEERING: WEAK})
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert not (out / ENGINEERING).exists()


def test_the_adr_copies_hold_the_base_text_not_the_pr_branch_text(
    tmp_path: Path,
) -> None:
    """CRAFT-134 criterion 4: the ADRs are copied as the base branch holds them."""
    later = ADRS / "0002-ticket-runs-merge.md"
    later_text = "# Ticket runs merge\n\nOn the standing merge approval.\n"
    repo, sha = base_and_pr(
        tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM, ADR: ADR_TEXT, later: later_text}
    )
    out = tmp_path / "scratch" / "base"
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        f"Base: {BASE} {sha}",
        str((out / ENGINEERING).resolve()),
        str((out / CLAUDE).resolve()),
        str((out / ADRS).resolve()),
    ]
    assert (out / ADR).read_text(encoding="utf-8") == ADR_TEXT
    assert (out / later).read_text(encoding="utf-8") == later_text


def test_an_adr_that_the_base_lost_is_not_read_from_an_earlier_run(
    tmp_path: Path,
) -> None:
    """CRAFT-134 criterion 4: the ADR copy holds only the ADRs of the base."""
    repo, _ = base_and_pr(tmp_path, {CLAUDE: SEAM, ADR: ADR_TEXT})
    out = tmp_path / "scratch"
    gone = ADRS / "0009-gone.md"
    write_files(out, {gone: WEAK_ADR_TEXT})
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (out / ADRS).iterdir()) == [ADR.name]


def test_a_base_without_adrs_gives_the_skip_and_deletes_an_older_copy(
    tmp_path: Path,
) -> None:
    """CRAFT-134 criterion 4: no `docs/adr/` on the base: the skip, and no copy."""
    repo, _ = base_and_pr(tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM})
    out = tmp_path / "scratch"
    write_files(out, {ADR: WEAK_ADR_TEXT})
    result = run_script(repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "Skip: no docs/adr"
    assert not (out / ADRS).exists()


def test_a_missing_base_branch_exits_1_with_no_copies(tmp_path: Path) -> None:
    """Criterion 3: a base branch that is not on `origin` fails with the git error."""
    repo, _ = base_and_pr(tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM})
    out = tmp_path / "scratch"
    result = run_script(repo, out, base="no-such-branch")
    assert result.returncode == 1
    assert "no-such-branch" in result.stderr
    assert result.stdout == ""
    assert not out.exists()


def test_a_failed_fetch_exits_1_with_no_copies(tmp_path: Path) -> None:
    """Criterion 3, Review focus 5: an unreachable `origin` fails with the git error."""
    repo, _ = base_and_pr(tmp_path, {ENGINEERING: STRICT, CLAUDE: SEAM})
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    out = tmp_path / "scratch"
    result = run_script(repo, out)
    assert result.returncode == 1
    assert "gone.git" in result.stderr
    assert not out.exists()


def test_a_call_without_both_arguments_prints_the_usage(tmp_path: Path) -> None:
    """The script needs the base branch and the output folder."""
    result = run_python(SCRIPT, BASE, cwd=tmp_path)
    assert result.returncode == USAGE_ERROR
    assert "Usage: base_rules.py BASE OUT" in result.stderr
