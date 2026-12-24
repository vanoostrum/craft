# Craft

A software factory for AI-assisted software engineering.

Craft is a Claude Code plugin that runs software work for the owner. `craft:plan` turns the work into Linear tickets, and the owner approves the plan once, at the plan gate. Then a ticket run builds, tests, reviews, and merges each ticket on its own.

Before the tickets, craft can brainstorm an idea with the owner into a brief (`craft:brainstorm`), describe the project's environments into a brief (`craft:setup`), and plan a brief into tickets (`craft:plan`).

## Terms

The terms that craft uses, such as the project, the owner, and gate, are in **Terms** in `plugins/craft/skills/rules/SKILL.md`.

The steps keep plain names: `craft:brainstorm`, `craft:setup`, `craft:plan`, `craft:design`, `craft:build`, and `craft:review`. `craft:sweep`, `craft:audit`, and `craft:review scope=codebase` run outside the ticket flow. `craft:rules` holds the rules that every step loads first.

## How craft 3 runs

Run `craft:plan` on a brief, a project spec, a sentence, or a ticket. The plan writes tickets with an intent and acceptance criteria. It asks every question that it cannot answer well on its own in one question message. When the project has no standing merge approval yet, that message also holds the standing merge approval sentence, filled in and ready to copy. Your reply with that sentence lets ticket runs merge into the base branch of that repo. Work of one or two tickets takes the ad hoc route: the plan at the size of one or two tickets, with no plan gate, and a question message only when it needs you.

`craft next` prints every ticket in **Todo** whose blockers are **Done**, and a ticket run starts for each one at once, in parallel (`docs/adr/0021`). A ticket run writes tests first, builds, opens the PR, has a fresh agent review it, fixes, and merges when CI is green and the review passes. After each merge, `craft shipped` posts the what shipped report: what changed, screenshots, each decision that the agent took on its own, and each acceptance criterion that it adjusted. Reply to what shipped with feedback: it takes the ad hoc route and becomes a new ticket.

A ticket with the `hard-gate` label waits at its merge until you name its PR in your own words. Craft sets the label on a ticket that sets up or changes staging, production, or the release path, starts a release, adds a paid service, or removes, renames, or retypes stored data. When a ticket needs you, craft moves it to **Needs human** and tells you at once.

A plan can let tickets wait until you have tried other tickets, such as an Android version that waits until you like the iOS version. Each waiting ticket has the label `waits-for-ok`. Craft tells you when there is something to try, and reminds you every night. Your "OK" or 👍 starts the waiting tickets, after craft has updated them to match what shipped. Feedback becomes a new ticket, and craft asks again when it is merged. `craft oks` lists the groups that wait.

Each project has two Linear documents. The `Decision log` holds your answers, each decision that the agent took on its own, and each merge approval. The `Findings log` holds the non-blocking findings and the rule candidates of each review (`docs/adr/0020`). `craft:sweep` runs nightly from a scheduled task: it weighs the open findings and fixes up to 8 of them through the ad hoc route.

## Install

This repository is a plugin marketplace with two plugins: `craft`, and `pstack` pinned to the version that craft is tested with.

Install craft as an account plugin: in claude.ai, add the plugins to your account from GitHub, `vanoostrum/craft`. Project threads load account plugins. Your account runs the craft on `main`, which holds only releases. Work goes into `dev` (`docs/adr/0004`).

To upload transcripts and release metrics to Google Cloud Storage, set `CRAFT_GCS_BUCKET` in the cloud environment, and add a "GCP access token" network secret for `www.googleapis.com`. Allow `storage.googleapis.com` in the environment's network access, but put no secret on it: Linear takes screenshot uploads there at signed URLs, and an added token makes them fail. See `plugins/craft/hooks/upload_transcripts.py`.

In a cloud project thread, Claude Code writes no transcript file. There the upload hook keeps its own record of the session's prompts and Skill calls, and uploads that. Its segments have the step, the ticket, and the times. For their tokens and model, turn on Claude Code's OpenTelemetry export to a receiver that the hook starts in the container at the session's start. Add these variables in the cloud environment's settings, then start a new thread:

```
CLAUDE_CODE_ENABLE_TELEMETRY=1
OTEL_LOGS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/json
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://127.0.0.1:4318/v1/logs
OTEL_LOG_TOOL_DETAILS=1
```

To learn of a missing upload within a day, add a nightly scheduled task in the claude.ai project, with a checkout of a craft project, such as this repo, and this prompt:

> Run `python3 <craft>/cli/craft.py uploads check`, where `<craft>` is the plugin root of the craft account plugin. Tell me only when it exits non-zero: give me its output. When it exits 0, say nothing.

`craft uploads check` checks yesterday, in UTC; `--day YYYY-MM-DD` checks another day. It lists each ticket of the Linear team that got a `🤖 build:` comment that day and has no uploaded `build` segment, and exits 1. It also exits 1 when it cannot read the bucket or Linear, with a line that names which one and why. With none missing, it prints how many ticket runs it checked, and exits 0.

## Set up a project

Run `craft:setup dev` in the project, after `craft:brainstorm` for a new idea. It works out with you how each part of the project runs locally, on cloud agents, and in CI, writes `Brief: Dev environment`, and starts `craft:plan` on the brief. The plan's PR writes `.claude/craft.md` with the `Stacks` row, `docs/engineering.md`, and the test seam line in `CLAUDE.md`, and its first ticket is a walking skeleton that adds the verify skill with the metric report, the app driver skill, and the required checks. When the skeleton is merged, craft plans the product brief. Once v1 works, run `craft:setup deploy` for staging and production. Your hosting preferences are in `plugins/craft/skills/setup/preferences.md`.

When it is done, a project gives craft these things:

1. **`.claude/craft.md`**, imported from `CLAUDE.md` with `@.claude/craft.md`:

   ```markdown
   # Craft config

   | Key | Value |
   |---|---|
   | Linear team | `ABC` |
   | Linear project | `Abc` |
   | GitHub repo | `owner/repo` |
   | Base branch | `main` |
   | Required CI checks | `checks` |
   | Verify skill | `project-verify` |
   | App driver skill | `verify` |
   | Stacks | none |

   ## Standing notes

   Notes that apply to every ticket.
   ```

   A project with several codebases in its repository, such as an iOS app and a backend, also has a `Parts` row. It names each part's folder, its name, and the platforms of its app, such as `` | Parts | `ios/` → `ios` (ios), `services/api/` → `api` | ``. A ticket that changes one part gets the label `part:<name>`, and craft designs, builds, and reviews its screens on that part's platforms only (`docs/adr/0023`). After your OK on a group of tickets that waits, the design step can also update a shared page on its other platforms.

   A **scenario** describes one kind of project setup: its parts, the order in which craft builds them, what setup must settle, and how you try a feature. `craft:setup dev` matches your project to a scenario and asks you to confirm it. The plan then writes the row `| Scenario | <name> |`, next to `Parts`. The one scenario now is `mobile-monorepo`, for an iOS app, an Android app, and a backend in one repository. Craft builds the backend and iOS first, asks you to try each milestone, and builds Android after your OK. A standing note can name another leading part, such as "Android is the leading part." After the OK, a later change to the iOS app that users can see gets an Android ticket at once.

   To use a scenario in a project that craft runs already, run `craft:setup dev` again. To add a scenario, add one file to `plugins/craft/skills/rules/scenarios/`, with the sections that **Scenario** in `plugins/craft/skills/rules/SKILL.md` lists. No step changes.

2. **A verify skill** in `.claude/skills/`: install, lint, type check, and test, as the required CI checks do.
3. **An app driver skill** in `.claude/skills/`: launch the app, drive each entry point, save evidence and screenshots, and clean up, with a feature map.
4. **Engineering rules**: the test seam rule in `CLAUDE.md`, and `docs/engineering.md`, which links it, and this line for the project's own skills in project threads:

   > If a skill is unknown, read `.claude/skills/<name>/SKILL.md` and follow it.

   And this craft-only rule, so that an agent does not change code outside craft. Paste it into the claude.ai project instructions too:

   > Every code change goes through craft. Start with `craft:plan`, for one ticket or a bigger piece of work. Never edit code outside a craft step.

5. **Fixed paths:** `GLOSSARY.md`, `docs/adr/`, and the design gallery in `design/`. `craft:design` creates the gallery on its first run.
6. **A Linear team and a Linear project.** One team holds all of the owner's projects; each project is a Linear project in it, with the briefs and plans as documents and the tickets as its backlog. The team has the states that `STATES` in `plugins/craft/skills/setup/scripts/linear_team.py` lists, and the label `ui`. `craft:setup` creates the team, or completes an existing team, and creates the project, with `plugins/craft/skills/setup/scripts/linear_team.py`. The script needs a Linear personal API key that can create teams. In the cloud environment, allow the host `api.linear.app` and add a network secret for it: header `Authorization`, the key as the value, without `Bearer`. In a terminal, set `LINEAR_API_KEY`. Linear's Free plan allows two teams.
7. **A GitHub repository** with the required checks on the base branch and "Automatically delete head branches" on.

## Upgrade to 3.0

Craft 3.0 replaces the spec step, the spec and merge gates, and one-shot mode with ticket runs (`docs/adr/0019`). The release waits until no craft 2 ticket is in **Specifying**, **Ready to build**, **Building**, or **In Review**. After the release, do this for each project:

1. In the project's `CLAUDE.md` and in its claude.ai project instructions, replace the craft-only line with the one in **Set up a project**, which says to start with `craft:plan`.
2. Give the standing merge approval for the project: send the filled sentence from **Merge approval** in `plugins/craft/skills/plan/SKILL.md`, in reply to the plan's question message, or in the thread of a ticket run that stops for it.
3. Add a nightly scheduled task with the prompt "Run craft:sweep" in the project.
4. In `.claude/craft.md`, replace the sentence under `## Standing notes` that compares a standing note with a `note=` on one ticket with "A note here applies to every ticket." Craft 3 has no `note=` argument.

## Development

- Fix craft here, not in a project.
- Run the checks with the `project-verify` skill in `.claude/skills/`. It runs the same steps as the `checks` CI job.
- Prove a change in a real session with the `verify` skill. It runs the smoke suite in `plugins/craft/evals/`, says how to add and run a reviewer case in `plugins/craft/reviewer-evals/`, and says how to try a step by hand.

`plugins/craft/VENDORED.md` lists the skills that come from other repositories.

## Release

Craft PRs merge into `dev`. A merge to `dev` does not reach the projects. A release does. The owner starts one with a "release" message in a thread, such as "release" or "release 2.7.0". The thread follows the `release` skill in `.claude/skills/release/`, and the message is the owner's approval for both merges of that release (`docs/adr/0005`). Both release PRs use GitHub auto-merge (`docs/adr/0006`). The steps:

1. `release_prep.py status` checks the start: no unmerged hotfix on `main`, and something to release. It lists the PRs since the last tag.
2. `release_prep.py bump` sets `version` in `plugins/craft/.claude-plugin/plugin.json` on a branch from `dev`. The bump PR to `dev` merges with squash auto-merge when its required checks are green. `pyproject.toml` keeps its version.
3. A PR from `dev` to `main` merges with auto-merge as a merge commit when its required checks are green, so that `main` and `dev` keep the same history. The thread waits for the `reviewer-cases` job on that PR before it turns on auto-merge. A case that passed at the last scored release and misses now stops the release until the owner says "release anyway" (`docs/adr/0015`). The account plugin syncs from `main` within seconds.
4. The `release` workflow (`.github/workflows/release.yml`) tags the merge commit on `main` as `v<version>`, from `plugin.json`. Nobody tags by hand. A later merge to `main` at the same version keeps the tag where it is.
5. The thread writes the release note while CI runs, and `release_prep.py wait-tag` waits for the tag in the same turn. Then `release_metrics.py publish` writes the release metrics of each tag that has none yet to the transcript bucket, for Craft Console. The owner checks the account version in a new thread.

Rollback: if a release breaks craft, open a PR to `main` that puts `plugins/craft` back as it is at the last good tag, and merge it. If craft is too broken for that, fix it by hand (`docs/adr/0002-fix-a-broken-craft-by-hand.md`).

Hotfix: branch from `main`, fix and bump `version` on a PR to `main`, and merge it. The `release` workflow tags it. Then merge `main` back into `dev`.
