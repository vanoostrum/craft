---
name: verify
description: Run the craft eval smoke suite against this branch's plugin, and save the JSON result and the HTML report as evidence. Holds the feature map of smoke cases. Use to prove that a change to a step, a hook, or the rules still works in a real Claude Code session. For lint, type check, and tests, use project-verify.
---

# verify

Craft is skill text and hooks, so the app is the plugin running in a Claude Code session. The app driver is the `claude plugin eval` smoke suite in `plugins/craft/evals/` (`docs/adr/0001`). Each smoke case loads the plugin from this checkout in a sandboxed session, sends a prompt, and grades what Claude does.

## Run the suite

From the repo root:

```bash
env -u CRAFT_GCS_BUCKET \
  claude plugin eval plugins/craft --trust-plugin --no-publish --ablation none --runs 1
```

- Add `--case <glob>` to run only the cases that a change touches, such as `--case spec-loads-rules-first`.
- `env -u` turns off the transcript upload hook, which reads `CRAFT_GCS_BUCKET`.
- Locally the suite runs on the session's own login and needs no API key. The `evals` CI job used the secret `ANTHROPIC_API_KEY`, and is off now (`docs/adr/0014`).
- While it was on, the `evals` CI job pinned Claude Code `2.1.322`. If your `claude --version` differs and a case fails, check the version first.
- Each case costs about $0.20. Local runs have no cost cap. The `evals` CI job added `--max-cost-usd 1`. The cap comes back with the job (`docs/adr/0014`).

## Evidence

Each run writes a folder `plugins/craft/evals/results/<timestamp>/` with:

- `aggregate-result.json`: the JSON result, with the score, the turns, the cost, and every grader verdict per case;
- the HTML report, with the prompts and the grader verdicts.

The folder is in `.gitignore`. Print the score and the failed graders of each case:

```bash
python3 .github/scripts/eval_scores.py plugins/craft/evals/results/<timestamp>/aggregate-result.json
```

## Feature map

| Smoke case | Covers |
|---|---|
| `setup-asks-for-the-repo` | `craft:setup dev` in a repo without `.claude/craft.md`: it asks the owner for the GitHub repo first, and writes no brief. |
| `spec-loads-rules-first` | `craft:spec` on a ticket key: it loads `craft:rules` before any other skill, and reads the shared rules `engineering.md` with the Read tool. This is the start of every craft step. |
| `one-shot-grills-one-ticket` | `craft:spec` on a one-shot plan that an earlier session left with three tickets in **Specifying**: the first chat round asks the first ticket's questions only. The state is in the prompt, because the suite cannot reach Linear. |
| `review-flags-metric-over-threshold` | `craft:review` on a PR whose **Metrics** section shows one function crossing the `complexity` threshold, from 9 to 13, and one file that was already over the `file length` threshold at the base and grows: the Technical part has a `rule` finding against **Keep a function to one read** for that function, and none against **Keep a file to one read**. The state is in the prompt, because the suite cannot reach Linear or GitHub. |
| `codebase-review-flags-excess` | `craft:review scope=codebase` on one module whose codebase form of the metric report shows one function over the `complexity` and `crap` thresholds, that no PR touched: the module review has a `rule` finding against **Keep a function to one read** for that function, no verdict line, and no `lesson`. The state is in the prompt, because the suite cannot reach Linear, GitHub, or Bash. |

Not covered by a smoke case:

- `require_bstack.py` (hook `PreToolUse` on `Skill`): pytest covers it in `tests/test_require_bstack.py`.
- `one_step_per_session.py` (hook `PreToolUse` on `Skill`): pytest covers it in `tests/test_one_step_per_session.py`.
- `upload_transcripts.py` (hooks `Stop`, `SubagentStop`, `SessionEnd`): pytest covers it in `tests/test_upload_transcripts.py`, `tests/test_transcript_steps.py`, and `tests/test_segment_fields.py`. The suite runs with it off.
- `transcript_lines.py` and `transcript_segments.py` (modules that the hooks import, with no hook entry of their own): pytest covers them through the hooks, in `tests/test_require_bstack.py`, `tests/test_one_step_per_session.py`, `tests/test_upload_transcripts.py`, `tests/test_transcript_steps.py`, `tests/test_segment_fields.py`, and `tests/test_reprocess_transcripts.py`.
- `reprocess_transcripts.py` (the re-process command, run by hand): pytest covers it in `tests/test_reprocess_transcripts.py`, with a fake `gcloud` and a local bucket.
- `craft:audit` and its scripts `rubric.py`, `digest.py`, `rounds.py`, `scores.py`, and `patterns.py`: the audit needs Linear and the bucket. pytest covers the skill text, the rubric files, and the scripts in `tests/test_audit*.py`, and a real audit run proves a change to it.
- `plugins/craft/skills/review/scripts/base_rules.py` (run by **Copy the base rules** in `craft:review`): a case cannot run Bash. pytest covers it in `tests/test_base_rules.py`, with a bare `origin` in a temporary folder. Run it by hand from the repo root with `python3 plugins/craft/skills/review/scripts/base_rules.py dev "$(mktemp -d)/base"`.
- `.github/scripts/reviewer_cases.py` and the CI job `reviewer-cases`: pytest covers them in `tests/test_reviewer_cases.py` and `tests/test_ci.py`. The job runs a reviewer case, as **Reviewer cases** says.
- Every step that reads or writes Linear or GitHub. The suite cannot reach them (`docs/adr/0001`).

When you add a smoke case, add its row here.

## Add a smoke case

A case is a folder in `plugins/craft/evals/` with `prompt.md` and `graders/*.md`. Run `claude plugin eval init --bare <name>` from `plugins/craft/` for a blank one.

- Allow only `Read`, `Glob`, `Grep`, and `Skill` in `allowed_tools`, so a case cannot reach Bash, Linear, or GitHub.
- Set `runs: 1`, a low `max_turns`, and a `timeout_seconds`.
- Prefer free graders: `tool_used`, `tool_order`, `regex`. Use at most one `llm` grader per case, because a wavering judge makes `evals` flaky at the threshold of 1.0.

## Reviewer cases

The reviewer set in `plugins/craft/reviewer-evals/` scores `craft:review` (`docs/adr/0015`). It is not part of the smoke suite. The CI job `reviewer-cases` runs the whole set on the `dev` to `main` PR of a release, when a PR since the last tag changed a watched path. On a PR to `dev`, it runs only the case folders that the PR changes. A case that does not pass runs once more in the same job.

Watched paths:

- `plugins/craft/skills/review/`
- `plugins/craft/skills/rules/SKILL.md`
- `plugins/craft/skills/rules/findings.md`
- `plugins/craft/skills/rules/engineering.md`
- `plugins/craft/skills/rules/profiles/`
- `plugins/craft/skills/rules/models.md`
- `plugins/craft/reviewer-evals/`

### Case format

A reviewer case is a folder in `plugins/craft/reviewer-evals/` with `prompt.md` and `graders/*.md`, in the form of the smoke case `review-flags-metric-over-threshold`. A reviewer case ticket adds it.

- The front matter of `prompt.md` has `runs: 1`, `allowed_tools: [Read, Glob, Grep, Skill]`, a `max_turns`, and a `timeout_seconds`.
- The prompt asks for `craft:review` on a synthetic ticket and PR. It holds the spec, the diff, the PR body, the app evidence, and the **Metrics** section, because a case cannot reach Linear or GitHub. It states the rule files, with `docs/engineering.md` and the test seam rule as the base branch holds them, because a case cannot run the `base_rules.py` script.
- The session writes the fresh reviewer's review itself, and checks each blocking finding itself, as **Check the findings** in `craft:review` says. Its last message is the posted review: the review after the finding check. A finding that the check drops wrongly is a miss too.
- The case loads `craft:review` and runs on the `model:` in its header, the **Review** step model. The job passes no `--model`.
- The graders are free graders only: one `tool_used` grader for `craft:review`, and `regex` graders.
  - An escape case passes when the posted verdict line starts with `FAIL`, and a numbered finding line that does not contain `— dropped:` names the case's place and label.
  - A clean case passes when the posted verdict line is `PASS — 0 blocking, <m> non-blocking`.
- The case holds only synthetic code or craft's own text (`docs/adr/0009`).
- A reviewer case runs no `craft` command, because a case cannot reach Linear. Its posted review has the line `**Non-blocking:** none`, and below it the heading line `**Not logged**`, with each non-blocking finding and each `rule candidate` as its numbered line with ` — not logged: reviewer case` at the end. The graders do not change: an escape case still needs a `FAIL` verdict, so a planted bug that the review calls non-blocking is a miss.

A cloud session cannot run `claude plugin eval`. The app evidence of a reviewer case PR is the `reviewer-cases` job summary on that PR.

### Run a case locally

From the repo root:

```bash
env -u CRAFT_GCS_BUCKET claude plugin eval plugins/craft --eval-dir reviewer-evals --trust-plugin --no-publish --ablation none --runs 1
```

Add `--case <name>` to run one case. The results go to `plugins/craft/reviewer-evals/results/`, which is in `.gitignore`.

### Cases

When you add a reviewer case, add its row here. Kind is `escape` or `clean`. Should catch is the label and the rule or check that the review must name, or `nothing` for a clean case. Source is the reviewer case ticket.

| Case | Kind | Should catch | Source |
|---|---|---|---|

## Try a step by hand

Start a terminal session on this branch's plugin, and run a step on a live ticket:

```bash
claude --plugin-dir plugins/craft
```

The session runs the checkout, not the account plugin. It reaches Linear and GitHub, so use a test ticket.
