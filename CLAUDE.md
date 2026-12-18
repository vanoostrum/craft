# CLAUDE.md

**Craft** is a Claude Code plugin that plans Linear tickets, and then builds, reviews, and merges each ticket in its own ticket run. This repo builds craft with craft.

## Project

| Path | What |
|---|---|
| `plugins/craft/` | The plugin: step skills, hooks, and scripts. This is the product. |
| `plugins/craft/cli/` | The `craft` CLI: `craft.py` and its modules, Python 3.12 with the standard library only. A skill runs `python3 <craft>/cli/craft.py <command>` (`docs/adr/0018`). |
| `.claude-plugin/marketplace.json` | The marketplace that projects install craft and pstack from. |
| `plugins/craft/evals/` | The smoke suite: `claude plugin eval` cases that run the plugin in a real session. |
| `plugins/craft/reviewer-evals/` | The reviewer set: `claude plugin eval` cases that score `craft:review`. The CI job `reviewer-cases` runs them before a release (`docs/adr/0015`). |
| `tests/` | pytest tests on the `craft` CLI, the hooks, and the scripts, and the audit's tests. `tests/wording_guard.py` fails a test that reads skill wording. |
| `docs/adr/` | Decisions about how craft is built and released. |
| `.github/workflows/ci.yml` | CI: the `checks` job, the `metrics` job, which prints the metric report on each pull request, the `reviewer-cases` job for the reviewer set (`docs/adr/0015`), and the `evals` job for the smoke suite, which is off (`docs/adr/0014`). |
| `.github/workflows/release.yml` | Tags `main` as `v<version>` from `plugin.json` on each push. A release runs from the owner's "release" message with the `release` skill. |
| `.github/scripts/` | The scripts that the workflows run: `evals_gate.py` and `eval_scores.py` for the `evals` job, `reviewer_cases.py` for the `reviewer-cases` job, and `release_tag.py` for `release.yml`. The shared modules are `ci_helpers.py`, with the helpers of the CI scripts, and `reviewer_section.py`, with the format of the `## Reviewer cases` section. |
| `.claude/skills/` | The repo's own skills: `project-verify` runs the checks, `verify` runs the smoke suite, and `release` releases craft. A skill's scripts are in its `scripts/` folder. |
| `package.json` | The one Node dev dependency: jscpd, which measures `duplication` for the metric report. `npm ci` installs it. |

- Python 3.12, managed with **uv**. Add dependencies with `uv add`, never `pip`.
- Lint with **ruff**, format with **ruff format**, type-check with **ty**, check `plugins/craft/skills/rules/scripts/gallery-shot` with **shellcheck**, and test with **pytest**. All must pass.
- Run the checks with the `project-verify` skill, as the `checks` job does. Run the smoke suite with the `verify` skill; no CI job runs it now.
- Write tests first.
- **Test seams.** A pytest test checks the behavior of the `craft` CLI, the hooks, and the scripts. No test reads skill wording: a test fails when it reads a `.md` file in a skill folder, apart from the tests that `tests/wording_guard.py` exempts. An eval case checks how a step behaves when Claude runs it. Do not check in an eval what a pytest test already checks.
- The agents run the account plugin, not this checkout. The account marketplace syncs from `main`, so `main` holds only releases. PRs target `dev`, and a merge reaches the projects only through a release (`docs/adr/0004`). When craft itself is broken, the owner fixes it by hand, outside craft (`docs/adr/0002`).
- **Unknown skills.** If a skill is unknown, read `.claude/skills/<name>/SKILL.md` and follow it.

## Craft

The `craft:*` skills hold the steps, and `craft:rules` holds the rules for every step. They read the values below.

@.claude/craft.md

Every code change goes through craft. Start with `craft:plan`, for one ticket or a bigger piece of work. Never edit code outside a craft step.
