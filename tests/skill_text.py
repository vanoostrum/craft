# Copyright (C) 2026 Theo van Oostrum
"""Helpers for the tests that read the text of craft's skills and rules."""

import importlib.util
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "craft" / "skills"
RULES = SKILLS / "rules"
EVALS = ROOT / "plugins" / "craft" / "evals"
SHARED = RULES / "engineering.md"
GALLERY = RULES / "gallery.md"
GLOSSARY = ROOT / "GLOSSARY.md"
README = ROOT / "README.md"
CLAUDE_MD = ROOT / "CLAUDE.md"
PYPROJECT = ROOT / "pyproject.toml"
PROFILES = RULES / "profiles"
TEMPLATE = PROFILES / "_template.md"
# The stack profiles; a file whose name starts with `_` is a template.
PROFILE_FILES = sorted(p for p in PROFILES.glob("*.md") if not p.name.startswith("_"))
SWIFT_IOS = PROFILES / "swift-ios.md"
KOTLIN_ANDROID = PROFILES / "kotlin-android.md"
# The sections of a stack profile, in order, as `_template.md` has them.
PROFILE_SECTIONS = [
    "Structure",
    "Naming",
    "Libraries",
    "Error handling",
    "Metrics",
    "Sources",
]
# The reviewer set and the `verify` skill, relative to a repo root (docs/adr/0015).
REVIEWER_EVALS = Path("plugins") / "craft" / "reviewer-evals"
PLUGIN_JSON = Path("plugins") / "craft" / ".claude-plugin" / "plugin.json"
VERIFY_SKILL = Path(".claude") / "skills" / "verify" / "SKILL.md"
REVIEWER_CASES = ROOT / ".github" / "scripts" / "reviewer_cases.py"
LINEAR_TEAM = SKILLS / "setup" / "scripts" / "linear_team.py"
RELEASE_PREP = ROOT / ".claude" / "skills" / "release" / "scripts" / "release_prep.py"
CI = ROOT / ".github" / "workflows" / "ci.yml"
RELEASE_YML = ROOT / ".github" / "workflows" / "release.yml"
CRAFT_CONFIG = ROOT / ".claude" / "craft.md"
MODELS = RULES / "models.md"
AUDIT = SKILLS / "audit"
AUDIT_SCRIPTS = AUDIT / "scripts"
# The command of the `Metric report` step, in `project-verify` and in CI.
METRIC_REPORT = "uv run python .claude/skills/project-verify/scripts/metric_report.py"
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
# A rule bullet of a rule file, and its bold name.
RULE_NAME = re.compile(r"^- \*\*(.+?)\*\* ", re.MULTILINE)
# An email address, which no rule file holds: the repo is public.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
# The stack names that the profiles name, and no other rule text names.
STACKS = ["FastAPI", "Python", "Next.js", "NestJS", "Swift", "iOS", "Kotlin", "Android"]
# A bullet of `## Sources` in a stack profile, and its short name.
SOURCE_ENTRY = re.compile(r"- (.+?): \[.+?\]\((https://\S+)\)")


def git(repo: Path, *args: str, date: str | None = None) -> str:
    """Run git in `repo` and return its output.

    With `date`, a commit or tag gets it as its author and committer date.
    """
    env = None
    if date is not None:
        env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    return subprocess.run(  # noqa: S603 - runs git on a test repo.
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],  # noqa: S607 - git from the PATH, as CI and the hooks run it.
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def run_python(  # noqa: PLR0913 - one argument per option of `subprocess.run`.
    script: Path,
    *args: str,
    flags: tuple[str, ...] = (),
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    input: str | None = None,  # noqa: A002 - the name of the `subprocess.run` option.
    check: bool = False,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a Python script with this Python, and return its result as text.

    `flags` go to Python before the script path. `env` is the whole environment,
    and `input` the stdin text, as in `subprocess.run`.
    """
    return subprocess.run(  # noqa: S603 - runs a repo script or a test fixture.
        [sys.executable, *flags, str(script), *args],
        cwd=cwd,
        env=env,
        input=input,
        check=check,
        timeout=timeout,
        capture_output=True,
        text=True,
    )


def origin_clone(tmp_path: Path, branch: str, name: str = "repo") -> tuple[Path, Path]:
    """Return a bare `origin` with an empty `branch`, and a clone of it on `branch`."""
    origin = tmp_path / f"{name}.git"
    git(tmp_path, "init", "-q", "--bare", "-b", branch, str(origin))
    repo = tmp_path / name
    git(tmp_path, "clone", "-q", str(origin), str(repo))
    git(repo, "checkout", "-q", "-b", branch)
    return origin, repo


def write_file(root: Path, path: str | Path, text: str | bytes = "x\n") -> Path:
    """Write `text` to `path` under `root`, with its folders, and return the file.

    Bytes are written as they are, and text as UTF-8.
    """
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        target.write_bytes(text)
    else:
        target.write_text(text, encoding="utf-8")
    return target


type Files = Mapping[str, str | bytes] | Mapping[Path, str | bytes]


def write_files(root: Path, files: Files) -> None:
    """Write each file of `files` under `root`."""
    for path, text in files.items():
        write_file(root, path, text)


def commit_all(repo: Path, message: str) -> str:
    """Commit every change in `repo`, and return the new SHA."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def commit_files(repo: Path, files: Files, message: str) -> str:
    """Write `files` into `repo`, commit every change, and return the new SHA."""
    write_files(repo, files)
    return commit_all(repo, message)


def load_script(path: Path) -> ModuleType:
    """Load a standalone script as a module, with its folder on the import path.

    A script imports its sibling scripts by name, as it does when it runs.
    """
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(path.stem, path)
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
    return module


def adr(name: str) -> str:
    """Return the text of the ADR whose file name starts with `name`."""
    return next((ROOT / "docs" / "adr").glob(f"{name}-*.md")).read_text("utf-8")


def review_rubric() -> str:
    """Return the text of the audit's Review rubric."""
    return (SKILLS / "audit" / "rubrics" / "review.md").read_text(encoding="utf-8")


def unjudged() -> tuple[str, ...]:
    """Return `UNJUDGED` of the audit's `patterns.py`: the values with no trend."""
    script = load_script(SKILLS / "audit" / "scripts" / "patterns.py")
    return tuple(str(name) for name in script.UNJUDGED)


def in_order(text: str, parts: tuple[str, ...] | list[str]) -> bool:
    """Return whether each part is in `text`, in this order."""
    positions = [text.find(part) for part in parts]
    return -1 not in positions and positions == sorted(positions)


def list_items(text: str) -> list[str]:
    """Return the text of each top-level `- ` bullet line of `text`, in order."""
    return [line[2:] for line in text.splitlines() if line.startswith("- ")]


def skill(name: str) -> str:
    """Return the text of a skill's `SKILL.md`."""
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def findings() -> str:
    """Return the text of `rules/findings.md`."""
    return (RULES / "findings.md").read_text(encoding="utf-8")


def spec_review() -> str:
    """Return the text of `rules/spec-review.md`."""
    return (RULES / "spec-review.md").read_text(encoding="utf-8")


def models() -> str:
    """Return the text of `rules/models.md`."""
    return MODELS.read_text(encoding="utf-8")


def audit_step(name: str) -> str:
    """Return the numbered step of `craft:audit` whose bold name is `name`.

    Pass the name without its dot. The step ends at the next numbered step.
    """
    return numbered_step(skill("audit"), f"{name}.")


def build_review() -> str:
    """Return the `## Build review` section of `findings.md`."""
    return section(findings(), "Build review")


def layout() -> str:
    """Return `### Layout` of `## Build review` in `findings.md`."""
    return subsection(build_review(), "Layout")


def follow_up_review() -> str:
    """Return `## Follow-up review` of `findings.md`."""
    return section(findings(), "Follow-up review")


def finding_check() -> str:
    """Return `## Finding check` of `findings.md`."""
    return section(findings(), "Finding check")


def section(text: str, heading: str) -> str:
    """Return the body of the `## <heading>` section of `text`."""
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def subsection(text: str, heading: str) -> str:
    """Return the body of the `### <heading>` subsection of `text`."""
    rest = text.split(f"### {heading}\n", 1)[1]
    end = re.search(r"\n#{2,3} ", rest)
    return rest[: end.start()] if end else rest


def after(text: str, marker: str, until: str | None = None) -> str:
    """Return the part of `text` after the first `marker`, up to `until` if given."""
    rest = text.split(marker, 1)[1]
    return rest if until is None else rest.split(until, 1)[0]


def intro(text: str) -> str:
    """Return the text of a skill or rule file before its first `## ` section."""
    return text.split("\n## ", 1)[0]


def item(text: str, name: str) -> str:
    """Return the numbered item or bullet whose bold name is `name`.

    It ends at the next numbered item or bullet that starts with a bold name, at
    any indent, or at the next `## ` section. Use it for an indented item, or for
    a part with no bold sub-items.
    """
    rest = text.split(f"**{name}**", 1)[1].split("\n## ", 1)[0]
    end = re.search(r"\n\s*(?:\d+\.|-) \*\*", rest)
    return rest[: end.start()] if end else rest


def bullet(text: str, name: str) -> str:
    """Return the top-level bullet of `text` whose bold name is `name`.

    It ends at the next top-level `- ` line, or at the next blank line.
    """
    return text.split(f"- **{name}**", 1)[1].split("\n- ", 1)[0].split("\n\n", 1)[0]


def table_row(text: str, key: str) -> str:
    """Return the table row of `text` whose first cell is `key`."""
    return next(line for line in text.splitlines() if line.startswith(f"| {key} |"))


def table(output: str) -> list[dict[str, str]]:
    """Return the data rows of a printed Markdown table, keyed by column."""
    lines = [line for line in output.splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in lines[0].strip("|").split("|")]
    return [
        dict(zip(names, (c.strip() for c in line.strip("|").split("|")), strict=True))
        for line in lines[2:]
    ]


# The skills of the **Flow** table that run outside the ticket flow.
OUTSIDE_FLOW = ("craft:audit", "craft:review scope=codebase")


def flow_steps() -> list[str]:
    """Return the step skills of the **Flow** table in `craft:rules`, in order.

    Each step is named once, and the skills outside the ticket flow are left out.
    """
    names = [row["Skill"].strip("`") for row in table(section(skill("rules"), "Flow"))]
    steps = [n for n in names if n.startswith("craft:") and n not in OUTSIDE_FLOW]
    return list(dict.fromkeys(steps))


def engineering_rules() -> str:
    """Return the **Engineering rules** section of `craft:rules`."""
    return section(skill("rules"), "Engineering rules")


def numbered_step(text: str, name: str) -> str:
    """Return the top-level numbered step whose bold name is `name`.

    It ends at the next numbered line that is not indented, or at the next `## `
    section, so it holds the step's bold sub-items.
    """
    rest = text.split(f"**{name}**", 1)[1].split("\n## ", 1)[0]
    end = re.search(r"\n\d+\. ", rest)
    return rest[: end.start()] if end else rest


def one_shot() -> str:
    """Return the One-shot section of `craft:next`."""
    return section(skill("next"), "One-shot")


def rules_one_shot() -> str:
    """Return the One-shot mode section of `craft:rules`."""
    return section(skill("rules"), "One-shot mode")


def codebase_scope() -> str:
    """Return `## Codebase scope` of `craft:review`."""
    return section(skill("review"), "Codebase scope")


def codebase_scope_step(name: str) -> str:
    """Return the numbered step of `## Codebase scope` whose bold name is `name`."""
    return item(codebase_scope(), name)


def codebase_review() -> str:
    """Return `## Codebase review` of `findings.md`."""
    return section(findings(), "Codebase review")


def before_steps(text: str) -> str:
    """Return the part of `text` before its first top-level numbered step."""
    return text.split("\n1. ", 1)[0]


def spec_one_shot_step(name: str) -> str:
    """Return the numbered item `name` of the One-shot loop of `craft:spec`."""
    return item(section(skill("spec"), "One-shot"), name)


def plan_review_step() -> str:
    """Return step 9 of `craft:plan`: the task and what follows it."""
    return numbered_step(skill("plan"), "Review in a fresh agent.")


def ripple_check() -> str:
    """Return the **Ripple check** section of `findings.md`."""
    return section(findings(), "Ripple check")


def build_fix() -> str:
    """Return the **Fix** section of `craft:build`."""
    return section(skill("build"), "Fix")


def rules_bullet(name: str) -> str:
    """Return the `- **<name>.**` bullet of `craft:rules`, for `name` without its dot.

    It ends as `item` ends: at the next numbered item or bullet with a bold name.
    """
    return item(skill("rules"), f"{name}.")


def frontmatter(path: Path) -> dict[str, Any]:
    """Return the YAML frontmatter of a markdown file."""
    match = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    assert match, f"{path} has no frontmatter"
    return yaml.safe_load(match.group(1))


def limit_problems(meta: dict[str, Any]) -> list[str]:
    """Return what breaks the limits of an eval case: one run, turns, and time."""
    problems = [] if meta.get("runs") == 1 else ["runs is not 1"]
    for key in ("max_turns", "timeout_seconds"):
        value = meta.get(key)
        if key not in meta:
            problems.append(f"no {key}")
        elif type(value) is not int or value <= 0:
            problems.append(f"{key} is not a positive integer")
    return problems


def quoted_task(text: str) -> str:
    """Return the quoted task in `text`: its `>` lines, joined into one line."""
    lines = (line.strip() for line in text.splitlines())
    return " ".join(line[1:].strip() for line in lines if line.startswith(">"))


def before_task(text: str) -> str:
    """Return `text` without its quoted task: the lines that do not start with `>`."""
    lines = text.splitlines()
    return "\n".join(line for line in lines if not line.strip().startswith(">"))


def reviewer_task() -> str:
    """Return the quoted task that `craft:review` step 3 gives the fresh reviewer."""
    return quoted_task(numbered_step(skill("review"), "Review in a fresh agent."))


def glossary_row(term: str) -> str:
    """Return the row of `term` in `GLOSSARY.md`."""
    return table_row(GLOSSARY.read_text(encoding="utf-8"), term)


def grader_passes(case: str, grader: str, message: str) -> bool:
    """Return whether regex grader `grader` of smoke case `case` passes on `message`.

    The CLI runs each `regex` grader's pattern on the last message; this does
    the same with Python `re`.
    """
    path = EVALS / case / "graders" / f"{grader}.md"
    meta = frontmatter(path)
    assert meta["type"] == "regex"
    assert meta["target"] == "last_message"
    pattern = FRONTMATTER.sub("", path.read_text(encoding="utf-8")).strip()
    flags = re.IGNORECASE if "i" in meta.get("flags", "") else 0
    flags |= re.DOTALL if "s" in meta.get("flags", "") else 0
    found = re.search(pattern, message, flags) is not None
    return not found if meta.get("match") == "not_contains" else found


def bullet_names(text: str) -> list[str]:
    """Return the bold names of the top-level bullets of `text`, in order."""
    return [match.group(1) for match in RULE_NAME.finditer(text)]


def shared_rule_names() -> list[str]:
    """Return the bold names of the rules in `engineering.md`, in order."""
    return bullet_names(section(SHARED.read_text(encoding="utf-8"), "Rules"))


def has_profile_sections(text: str) -> bool:
    """Return whether `text` holds each section of a stack profile, in order."""
    return in_order(text, [f"\n## {name}\n" for name in PROFILE_SECTIONS])


def text_of(path: Path) -> str:
    """Return the text of a profile file."""
    return path.read_text(encoding="utf-8")


def profile_rule(path: Path, name: str) -> str:
    """Return the text of one rule of a profile after its bold name."""
    return bullet(text_of(path), name).strip()


def source_entries(text: str) -> list[tuple[str, str]]:
    """Return the short name and the URL of each `## Sources` bullet of a profile."""
    lines = section(text, "Sources").splitlines()
    matches = (SOURCE_ENTRY.fullmatch(line) for line in lines)
    return [(m.group(1), m.group(2)) for m in matches if m]


def source_names(text: str) -> list[str]:
    """Return the short names that `## Sources` of a profile lists."""
    return [name for name, _ in source_entries(text)]


def metrics_notes(path: Path) -> str:
    """Return the text of `## Metrics` below its table."""
    lines = section(text_of(path), "Metrics").splitlines()
    return "\n".join(line for line in lines if not line.startswith("|"))


# The `docs/adr/0009` note on an audit's reviewer case ticket and proposal ticket.
REVIEWER_CASE_NOTE = (
    "note: The acceptance criteria name no findings. The examples stay in the "
    "`## Evidence` section of this ticket, which links the audit report. The PR "
    "(its title, its body, every comment, and every commit), the branch name, and "
    "every repo file, tests and fixtures too, quote only craft's skill text and "
    "summary numbers."
)


# The fixtures of the `scores.py` tests. Every fixture is synthetic: the
# projects, tickets, and results are made up (`docs/adr/0009`).

type Json = dict[str, object]

SCORES = AUDIT_SCRIPTS / "scores.py"
ROUNDS = "Findings rounds: Rounds until PASS"
BLOCKING = "Findings rounds: Blocking per round"
BLIND_SPOTS = "Blind spots"
NO_RUBRIC = "No rubric"
ESCAPE_PHASES = ("plan", "spec", "build", "review")


def review_checks(
    read: str = "pass", criteria: str = "pass", design: str = "fail"
) -> dict[str, str]:
    """Return the per-ticket check results of the Review rubric."""
    return {
        "Read in context": read,
        "Criteria evidence": criteria,
        "Design and maintainability": design,
    }


def judged(
    version: str,
    results: dict[str, str] | None = None,
    rounds: float | None = 1,
    blocking: float = 0,
) -> Json:
    """Return one ticket's results for the Review rubric."""
    values = {
        "Rounds until PASS": rounds,
        "Blocking per round": None if rounds is None else blocking,
    }
    return {
        "craft_version": version,
        "checks": review_checks() if results is None else results,
        "measures": {"Findings rounds": values},
    }


def audit_ticket(number: int, review: Json | str, project: str = "Demo") -> Json:
    """Return one audited ticket."""
    return {
        "project": project,
        "ticket": f"CRAFT-{number}",
        "pr": number,
        "rubrics": {"review": review},
    }


def per_version(rubric: str, version: str, result: str) -> Json:
    """Return the Process logic result of one rubric at one craft version."""
    return {
        "rubric": rubric,
        "craft_version": version,
        "item": "Process logic",
        "result": result,
    }


def searched(
    number: int,
    version: str = "2.9.2",
    *,
    spec: bool = True,
    **versions: str,
) -> Json:
    """Return one searched ticket, at one craft version in every phase."""
    return {
        "ticket": f"CRAFT-{number}",
        "pr": number,
        "spec": spec,
        "versions": {phase: versions.get(phase, version) for phase in ESCAPE_PHASES},
    }


def trace(number: int, phase: str = "review", answer: str = "escape") -> Json:
    """Return one trace of a fix PR candidate."""
    found: Json = {
        "ticket": f"CRAFT-{number}",
        "source": f"vanoostrum/demo#{number + 100}",
        "answer": answer,
    }
    if answer == "escape":
        found["phase"] = phase
    else:
        found["reason"] = "planned change"
    return found


def escapes_key(tickets: list[Json], traces: list[Json]) -> Json:
    """Return the `escapes` key of `audit.json`."""
    return {"searched": tickets, "traces": traces}


def run_scores(  # noqa: PLR0913 - each argument is one part of the fixture.
    tmp_path: Path,
    tickets: list[Json],
    *,
    per_version: list[Json] | None = None,
    previous: str | None = None,
    rubrics: list[str] | None = None,
    rubrics_dir: Path | None = None,
    escapes: Json | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `scores.py` on an audit file and an optional previous report."""
    audit = tmp_path / "audit.json"
    content: Json = {
        "rubrics": rubrics or ["review"],
        "tickets": tickets,
        "per_version": per_version or [],
    }
    if escapes is not None:
        content["escapes"] = escapes
    audit.write_text(json.dumps(content), encoding="utf-8")
    args = [] if rubrics_dir is None else ["--rubrics", str(rubrics_dir)]
    args.append(str(audit))
    if previous is not None:
        old = tmp_path / "previous.md"
        old.write_text(previous, encoding="utf-8")
        args.append(str(old))
    return run_python(SCORES, *args)


def scores_output(tmp_path: Path, tickets: list[Json], **kwargs: Any) -> str:  # noqa: ANN401 - passed on to `run_scores`.
    """Run `scores.py`, check that it passed, and return its output."""
    result = run_scores(tmp_path, tickets, **kwargs)
    assert result.returncode == 0, result.stderr
    return result.stdout


def score_row(
    output: str, version: str, item: str, rubric: str = "Review"
) -> dict[str, str]:
    """Return the `## Scores` row of one rubric, craft version, and item."""
    rows = [
        r
        for r in table(output)
        if (r["Rubric"], r["Craft version"], r["Item"]) == (rubric, version, item)
    ]
    assert len(rows) == 1, (version, item, output)
    return rows[0]


# The fixtures of the `labels.py` and `rounds.py` tests.

# The footer that ends a review comment.
FOOTER = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"


def comments_file(tmp_path: Path, *bodies: str) -> Path:
    """Write `comments.json` with one `created_at` per body, in order; return it."""
    path = tmp_path / "comments.json"
    comments = [
        {"body": body, "created_at": f"2026-11-20T10:{i:02d}:00Z"}
        for i, body in enumerate(bodies)
    ]
    path.write_text(json.dumps(comments), encoding="utf-8")
    return path
