# Craft

A software factory for AI-assisted software engineering.

Craft is a Claude Code plugin that runs software work for the owner. It takes a Linear ticket through **spec → build → test → review → merge**, and stops at a gate for the owner's approval: after the spec, and before the merge.

Before the tickets, craft can brainstorm an idea with the owner into a brief (`craft:brainstorm`), describe the project's environments into a brief (`craft:setup`), and plan a brief into tickets (`craft:plan`).

## Terms

| Term | Meaning |
|---|---|
| craft | This plugin. It runs the work for the owner. |
| the project | A repository that installs craft. |
| the owner | The human who owns the project. |
| gate | A point where a ticket stops for the owner's approval: the plan gate, the spec gate, and the merge gate. |
| retry | Another try after a step fails. |
| note | A `note=` argument on a ticket. |

The steps keep plain names: `craft:brainstorm`, `craft:setup`, `craft:plan`, `craft:spec`, `craft:design`, `craft:build`, `craft:review`, `craft:merge`, and `craft:next`. `craft:rules` holds the rules that every step loads first.

## One-shot mode

Run `craft:plan <brief> mode=one-shot` to take a whole plan to merged code with one approval: the plan gate. The plan lists up front every action only you can take and every paid service, with its price. After the plan gate, craft grills every ticket with you in one session, one after another, without spec gates: your answers are the approval. A fresh agent reviews each spec, and craft builds, reviews, and merges each ticket as soon as its blockers are merged, while you answer the later grills. When every ticket has a spec, a fresh agent reviews all specs together. The plan gate asks you to reply with a merge approval: one sentence, ready to copy, that lets the build threads merge the plan's PRs. If a ticket needs you, craft tells you at once, and a "fixed" reply puts it back in the run. A merge that needs your go-ahead goes on only when you reply "merge" in its build thread, or, in a terminal, start `claude "Run craft:merge on <key>"`; not with "fixed" or a change in Linear. Craft tells you when it is done. Tickets that set up or change staging or production keep the spec gate and the merge gate, and run after the rest.

## Install

This repository is a plugin marketplace with two plugins: `craft`, and `pstack` pinned to the version that craft is tested with.

Install craft as an account plugin: in claude.ai, add the plugins to your account from GitHub, `vanoostrum/craft`. Project threads load account plugins. Your account runs the craft on `main`, which holds only releases. Work goes into `dev` (`docs/adr/0004`).

To upload transcripts and release metrics to Google Cloud Storage, set `CRAFT_GCS_BUCKET` in the cloud environment, and add a "GCP access token" network secret for `storage.googleapis.com`. See `plugins/craft/hooks/upload_transcripts.py`.

## Set up a project

Run `craft:setup dev` in the project, after `craft:brainstorm` for a new idea. It works out with you how each part of the project runs locally, on cloud agents, and in CI, writes `Brief: Dev environment`, and starts `craft:plan` on the brief. The plan's PR writes `.claude/craft.md` with the `Stacks` row, `docs/engineering.md`, and the test seam line in `CLAUDE.md`, and its first ticket is a walking skeleton that adds the verify skill with the metric report, the app driver skill, and the required checks. When the skeleton is merged, craft plans the product brief. At v1, the milestone checkpoint offers `craft:setup deploy` for staging and production. Your hosting preferences are in `plugins/craft/skills/setup/preferences.md`.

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

2. **A verify skill** in `.claude/skills/`: install, lint, type check, and test, as the required CI checks do.
3. **An app driver skill** in `.claude/skills/`: launch the app, drive each entry point, save evidence and screenshots, and clean up, with a feature map.
4. **Engineering rules**: the test seam rule in `CLAUDE.md`, and `docs/engineering.md`, which links it, and this line for the project's own skills in project threads:

   > If a skill is unknown, read `.claude/skills/<name>/SKILL.md` and follow it.

   And this craft-only rule, so that an agent does not change code outside craft. Paste it into the claude.ai project instructions too:

   > Every code change goes through craft. Start with `craft:spec` for a single ticket, or `craft:plan` for bigger work. Never edit code outside a craft step.

5. **Fixed paths:** `GLOSSARY.md`, `docs/adr/`, and the design gallery in `design/`. `craft:design` creates the gallery on its first run.
6. **A Linear team and a Linear project.** One team holds all of the owner's projects; each project is a Linear project in it, with the briefs and plans as documents and the tickets as its backlog. The team has the states Todo, Specifying, Ready to build, Building, In Review, Done, and Needs human, and the label `ui`. `craft:setup` creates the team, or completes an existing team, and creates the project, with `plugins/craft/skills/setup/scripts/linear_team.py`. The script needs a Linear personal API key that can create teams. In the cloud environment, allow the host `api.linear.app` and add a network secret for it: header `Authorization`, the key as the value, without `Bearer`. In a terminal, set `LINEAR_API_KEY`. Linear's Free plan allows two teams.
7. **A GitHub repository** with the required checks on the base branch and "Automatically delete head branches" on.

## Upgrade to 2.3

Craft 2.3 keeps all projects in one Linear team, with one Linear project per project. Its briefs and plans are documents in that project, and its tickets are the backlog. A plan's tickets are sub-issues of its plan ticket. To upgrade a project:

1. Pick the shared team, and run `linear_team.py <TEAM KEY> <team name> <project name>` from `plugins/craft/skills/setup/scripts/` to complete it and create the project.
2. Move the project's open tickets and briefs into that Linear project.
3. Add `| Linear project | <name> |` to `.claude/craft.md`, and set `Linear team` to the shared team.

A step that finds no `Linear project` key asks the owner for it and adds it.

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
