---
name: project-verify
description: How to install, lint, format-check, type-check, shellcheck, and test the craft repo, as the `checks` CI job does, and print its metric report, as the `metrics` job does. Use before every commit, and to reproduce a red `checks` job.
---

# project-verify

Run these commands from the repo root, in this order. All but the last are the steps of the `checks` job in `.github/workflows/ci.yml`, in the same order. The last one is the `Metric report` step of the `metrics` job.

```bash
uv sync --frozen
npm ci
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run shellcheck plugins/craft/skills/rules/scripts/gallery-shot
uv run pytest
uv run python .claude/skills/project-verify/scripts/metric_report.py
```

Run each one, also after one fails, so you see every failure in one pass. All must pass.

## Metric report

The step `Metric report` prints the metric report, as **Metric report** in `craft:rules` says. It prints the PR form against the merge base of `origin/dev` and `HEAD`, so fetch `dev` first when `origin/dev` may be old. `--base <ref>` takes another base, and `--codebase` prints the codebase form of the whole repo.

- It measures the tracked `*.py` files: `complexity` with radon, `crap` with radon and the pytest line coverage from coverage.py, `duplication` with jscpd, and `file length` as the line count.
- `crap` and `duplication` skip `tests/`. Skill text, JSON, YAML, and `gallery-shot` are not measured.
- It runs pytest at the merge base and at the head, so it takes a few minutes.
- A value never fails the verify. A tool that cannot run gives a `Not measured:` line. Only a crash of the script fails the step.
- When `Head:` ends with `-dirty`, the report measured uncommitted changes. Commit them. Then run it again before the report goes into the PR.

## Report

- When all pass, say so.
- When one fails, name the step that failed, such as `Ruff format`. Give its error and the file. Do not report a pass while a step is red.
- Return the text of the metric report in full, with the pass or fail.

## Fixes

- Formatting: `uv run ruff format .`.
- Safe lint fixes: `uv run ruff check --fix .`.
- Ruff runs with `select = ["ALL"]`. Fix the code rather than adding an ignore. A needed ignore covers one line and gives its reason. Only `pyproject.toml` may ignore a rule for more than one line. It gives the reason in a comment. It ignores a rule that conflicts with the Ruff formatter or with another selected rule, for the whole repo. It ignores `S101` in `tests/`, because pytest checks with `assert`.
- shellcheck comes from the `shellcheck-py` dev dependency, so no system shellcheck is needed.
- Add dependencies with `uv add` or `uv add --dev`. Commit `uv.lock`.
- jscpd is the one Node dev dependency, at an exact version in `package.json`. Change it with `npm install --save-dev --save-exact jscpd@<version>`. Commit `package-lock.json`.

## Notes

- The `evals` CI job is off (`docs/adr/0014`). The app driver skill `verify` runs the smoke suite locally.
- Follow the test seam rule in `CLAUDE.md`: pytest checks the `craft` CLI, the hooks, and the scripts, and reads no skill wording; a smoke case checks what Claude does with the plugin.
