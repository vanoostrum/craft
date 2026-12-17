# Engineering rules

Craft's project rules. The project rules win over the profile and the shared rules (`docs/adr/0011`). Craft has no stack profile: `Stacks` is `none`.

## Skill text

- **One word for a concept.** Use the `GLOSSARY.md` term for a craft concept, and the same term in every skill. Do not add a synonym. Source: `plugins/craft/skills/clear-technical-prose/SKILL.md` (Words), `GLOSSARY.md`.
- **One instruction per sentence.** Each sentence in a step holds one instruction or one idea. Split a step that asks for two actions. Source: `plugins/craft/skills/clear-technical-prose/SKILL.md` (Sentences).
- **Keep fixed formats.** Do not change the shape of a format that a script, a hook, or a test reads, such as a `🤖 <step>:` comment, a gate line, or the review verdict line, unless the same PR changes every reader. Source: `plugins/craft/skills/rules/SKILL.md` (Writing for humans), `plugins/craft/skills/audit/scripts/rounds.py`.
- **Load files explicitly.** A step reads each file it needs with the Read tool, and gives a subagent absolute paths. Skill text never relies on `.claude/settings.json`, `.claude/rules/`, or repo hooks to load in a project thread. Source: `docs/adr/0011-engineering-rules-in-three-layers.md`, `docs/adr/0007-one-shot-merges-run-on-the-owners-merge-approval.md`.
- **Never route around a refusal.** Skill text never tells an agent to retry or work around a refused merge, push, or permission. It stops and asks the owner. Source: `docs/adr/0007-one-shot-merges-run-on-the-owners-merge-approval.md`, `docs/adr/0006-release-prs-auto-merge.md`.
- **Script what needs no judgement.** A fixed list of commands, or a score that needs no AI judge, goes into a script next to its skill, with pytest tests. The skill text keeps the judgement. Source: `docs/adr/0006-release-prs-auto-merge.md`, `docs/adr/0010-the-audit-judges-the-process-with-a-rubric-per-phase.md`.

## Public repo

- **Only craft's own text in the repo.** Repo files, tests, fixtures, and PR text quote only craft's skill text and summary numbers. No code, findings, or transcripts from another project. Source: `docs/adr/0009-audit-data-stays-in-linear.md`.
- **Version each rubric change.** Each change to an audit rubric raises its rubric version. Source: `docs/adr/0010-the-audit-judges-the-process-with-a-rubric-per-phase.md`.

## Hooks, scripts, and CI

- **Test a hook as Claude Code runs it.** A test runs a hook as a subprocess, with its JSON on stdin, as `hooks.json` starts it. Source: `tests/test_require_bstack.py`, `pyproject.toml`.
- **Fix the lint, do not ignore it.** Fix the code that Ruff flags. A needed ignore covers one line and gives its reason. Only `pyproject.toml` may ignore a rule for more than one line. It gives the reason in a comment. It ignores a rule that conflicts with the Ruff formatter or with another selected rule, for the whole repo. It ignores `S101` in `tests/`, because pytest checks with `assert`. Source: `.claude/skills/project-verify/SKILL.md`.
- **No extra tokens.** Workflows and scripts use the built-in `GITHUB_TOKEN` or the session's GitHub connection. No bot user, and no extra token. Source: `docs/adr/0005-release-from-the-owners-message.md`.
- **Keep smoke cases in the repo and in budget.** A smoke case does not reach Linear or GitHub. Each smoke case sets `runs: 1`, a low `max_turns`, and a `timeout_seconds`. Local runs have no cost cap. The `evals` job ran the suite within `--max-cost-usd 1`. The cap comes back with the job. Source: `docs/adr/0001-eval-smoke-suite-is-the-app-driver.md`, `docs/adr/0014-evals-job-is-off.md`.
- **Keep reviewer cases in the repo.** A reviewer case does not reach Linear or GitHub, holds only synthetic code or craft's own text, and uses only free graders. Source: `docs/adr/0015-reviewer-cases-run-before-a-release.md`.
- **Share test helpers in the helper modules.** A helper or path constant that two test files need lives in one helper module of `tests/`. Transcript and hook helpers live in `tests/transcripts.py`: transcript builders and their fixture values, hook runners, hook path constants, the reader of `hooks.json`, the git checkouts that the hooks and the `craft` CLI tests read, the fake `gcloud` and its environment, the readers of its bucket and logs, and the expected values that transcript tests share. The fixtures of the audit script tests live in `tests/audit_fixtures.py`. The fake Linear and its server, which the `craft` CLI tests and the `linear_team.py` tests share, live in `tests/cli_fakes.py`. The fake GitHub and its `gh` shim, which the `craft` CLI tests share, live in `tests/github_fakes.py`. Every other shared helper and path constant lives in `tests/skill_text.py`. No test file keeps its own copy, and no test file imports from another test file. Source: `tests/skill_text.py`.
- **One check per profile fact.** A check that holds for more than one profile, with only the expected data different, is one test parametrized over the profiles, in any test file, never a copy per profile, also not in a profile's own test file. Source: lesson, https://github.com/vanoostrum/craft/pull/77
- **Profile parts through one helper.** Each part of a profile that a test reads, such as a rule, a metrics row, the notes below the metrics table, or the first sentence, is read through one helper in `tests/skill_text.py`, or in `tests/test_profiles.py` when only that file reads it, and no test parses it inline. Source: lesson, https://github.com/vanoostrum/craft/pull/77
- **Skill parts through one helper.** A test reads a step, bullet, item, or section of a skill through a helper in `tests/skill_text.py`, such as `numbered_step`, `item`, `bullet`, or `section`, and never splits skill text inline. Source: lesson, https://github.com/vanoostrum/craft/pull/79
- **One check per doc sentence.** A sentence of a skill or of `GLOSSARY.md` is asserted by one test, and a test in another file does not assert it again. Source: lesson, https://github.com/vanoostrum/craft/pull/80
- **Share audit script helpers.** A helper that two scripts in `plugins/craft/skills/audit/scripts/` need, such as reading a JSON file or parsing a time, lives in one of them, and the others import it and keep no copy. Source: lesson, https://github.com/vanoostrum/craft/pull/81
- **Share release and CI script helpers.** A helper that two scripts in `.github/scripts/` or `.claude/skills/*/scripts/` need, such as reading the last release tag, lives in one of them, and the others import it and keep no copy. Source: lesson, https://github.com/vanoostrum/craft/pull/85
- **One source for a fact in a script and in skill text.** When skill text states a fact that a script also holds, such as a list of paths or the files that a module holds, the script is the one source, and a test fails when the skill text and the script differ in either direction. Source: lesson, https://github.com/vanoostrum/craft/pull/85
- **One helper per text part.** `tests/skill_text.py` holds one helper for each kind of text part, such as a `###` subsection, and a new helper reuses or extends the one that is there. Source: lesson, https://github.com/vanoostrum/craft/pull/86
- **Commit no tool output.** A commit holds no data file that a test or a tool run writes, such as `.coverage.*` files or caches, and the repo's ignore file covers each such file that its checks write. Source: lesson, https://github.com/vanoostrum/craft/pull/92

## In CLAUDE.md

These rules are in `CLAUDE.md`. Each bullet links its line.

- **Use uv.** [CLAUDE.md line 22](../CLAUDE.md?plain=1#L22)
- **All checks pass.** [CLAUDE.md line 23](../CLAUDE.md?plain=1#L23)
- **Run the checks with the skills.** [CLAUDE.md line 24](../CLAUDE.md?plain=1#L24)
- **Tests first.** [CLAUDE.md line 25](../CLAUDE.md?plain=1#L25)
- **Test seams.** [CLAUDE.md line 26](../CLAUDE.md?plain=1#L26)
- **PRs target dev.** [CLAUDE.md line 27](../CLAUDE.md?plain=1#L27)
- **Unknown skills.** [CLAUDE.md line 28](../CLAUDE.md?plain=1#L28)
- **Every change through craft.** [CLAUDE.md line 36](../CLAUDE.md?plain=1#L36)
