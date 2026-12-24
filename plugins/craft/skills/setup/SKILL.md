---
name: setup
description: Craft step that describes a project's environments with the owner, and writes them into a brief for craft:plan. Mode dev covers running locally, cloud agents, and CI, and connects the project to craft. Mode deploy covers staging and production, once v1 works. Use at the start of a new project, to bring an existing project into craft, or when the owner wants staging and production.
model: opus
argument-hint: "[dev|deploy] [<product brief or link>]"
---

# craft:setup

Load the `craft:rules` skill first, and follow it. Then load `craft:bstack` with the Skill tool, before any pstack skill.

This step works out with the owner where the project runs, and writes it into a brief. `craft:plan` turns the brief into tickets, and a ticket run builds, reviews, and merges each ticket like any other. This step does not build the environment, and it does not commit to the repo.

It has two modes:

| Mode | When | Covers | Brief |
|---|---|---|---|
| `dev` (default) | At the start of a new project, after `craft:brainstorm`, or to bring an existing project into craft. | Running locally, on cloud agents, and in CI, and the craft wiring: the values of `.claude/craft.md`, the stack profiles and first project rules, the required checks, the verify skill, and the app driver skill. | `Brief: Dev environment` |
| `deploy` | When the owner asks for it, once the app should reach real users. | Staging, production, and how a change gets from one to the other. | `Brief: Staging and production` |

The brief is a snapshot, as in `craft:brainstorm`. After the plan gate, the ADRs, the code, `.claude/craft.md`, and the tickets are the truth.

## Input

The mode, and optionally the link to the product brief from `craft:brainstorm`. A `note=` in the input is not an argument: say in one line that a standing note goes under `## Standing notes` in `.claude/craft.md`, and go on.

Next to this skill, in its base directory:

| File | What |
|---|---|
| `parts.md` | A checklist per part of a project: what to settle for local, cloud agent, CI, and deploy. |
| `preferences.md` | The owner's standing preferences, such as the hosting provider. Follow them unless a part cannot use them, and say so when you depart from one. |

## Steps

1. **Read what exists.** Read the product brief, the repo (code, `CLAUDE.md`, `.claude/`, CI workflows, lock files, Docker or compose files), `docs/adr/`, and `GLOSSARY.md`. Read `parts.md` and `preferences.md`. For `deploy`, also read the `Brief: Dev environment` document and the ADRs it led to. In a cloud session, read the environment documentation about setup scripts, network access, and secrets, so the cloud agent answers are what the platform offers today. Do not ask the owner what these already answer.
2. **Where craft works.** Only for `dev` in a repo without `.claude/craft.md`. That file is missing here by design: `craft:plan` writes it from this brief. Ask the owner for the GitHub repo first. Take the Linear team key and the Linear project from the product brief, if it names them. Otherwise ask the owner: the team that holds the owner's other craft projects, if there is one, and a new project named after the product. Use them in place of `.claude/craft.md` for the rest of this step. Then run `python3 <setup>/scripts/linear_team.py <TEAM KEY> <team name> <project name>`, where `<setup>` is this skill's base directory. It creates the Linear team, or completes an existing one, with the craft states and the `ui` label, and creates the Linear project in it if it is missing. A second run changes nothing. It needs the Linear API key: in a cloud session, a network secret for `api.linear.app` in the cloud environment (header `Authorization`, the key without `Bearer`); in a terminal, `LINEAR_API_KEY`. If it fails, such as for a missing key or a plan limit on teams, put its message and the fix on the owner checklist. A team shared by several projects is the normal case: each project is a Linear project in it. If Linear's plan limits refuse a new team, offer to use an existing team of the owner's as the shared team.
3. **Name the parts.** A project is a set of parts, not one type: web frontend, mobile app, backend API, storage, background jobs, external services. Say back which parts you see, from the brief and the repo, and what each part is for. Ask the owner what is wrong or missing. A part that is not in `parts.md` gets the same questions as the others: how does it run locally, on a cloud agent, and in CI, or, for `deploy`, in staging and production?

   For `dev`, also match the project to a scenario, as **Scenario** in `craft:rules` says. List `<rules>/scenarios/`, where `<rules>` is the base directory of `craft:rules`, and read the first paragraph of each file. When one fits, say which one and why, and ask the owner to confirm it. After the owner confirms, read its `## Parts` and `## Setup`, and take the folders and the names of the parts from it. When none fits, or the owner says no, the project has no scenario.

   For `dev`, for each part, also name its folder in the repo and its stack profile: list `<rules>/profiles/`, leave out the files whose name starts with `_`, and match each part to a profile by its first paragraph. Of a profile, read only its first paragraph and its `## Metrics` section: the table and the lines below it. Plan, build, and review read its rules.
4. **The conversation.** Go through the checklist of each part in `parts.md`, for this mode. For `dev` with a scenario, also go through its `## Setup`. Follow what it settles, and settle what it leaves open. Ask one question at a time, in chat.
   - This step is about technical matters, unlike `craft:brainstorm`. Still, decide what is cheap to change later yourself, and say so in one line. Ask the owner only about what is costly to undo, such as the stack, the database, the hosting provider, or a mobile build service, and about what only the owner knows: accounts, plans, budgets, and services they already use.
   - Give each question a recommended answer, with its trade-off, and follow `preferences.md` in it.
   - Check each choice against every place at once. A database that runs locally but not on a cloud agent, or a check that needs a secret CI does not have, is a wrong answer.
   - For `dev`, keep the later deploy in mind. If a dev choice limits the deploy, such as a database the preferred host does not offer, say so now.
   - For `deploy`, settle how a merge to the base branch reaches production. Craft merges every ticket to the base branch, so either each merge deploys to production, or a merge deploys to staging and a separate, owner-approved step promotes it. Settle the rollback too.
5. **Owner checklist.** List what only the owner can do, because no agent has the access. For each item, say where the owner does it and what value to use. Sort the items by when they are needed:
   - **Before the plan:** the GitHub repo with at least one commit on the base branch, a Linear team or project that `linear_team.py` could not make in step 2, the cloud environment's network access and secrets, and the accounts and plans the first ticket uses. For `dev`, also the craft-only rule from step 6, which the owner pastes into the instructions of the claude.ai project where the agents work. The coordinator and every project thread read the project instructions, also before they read `CLAUDE.md`, so a request in chat goes to craft instead of straight to the code. Only the owner can set the project instructions.
   - **Owner first:** items that one ticket needs before it is built, such as a secret for an external service. `craft:plan` copies each to that ticket.
   - **Owner after:** items that can only be done after a ticket is merged, such as making the walking skeleton's checks required on the base branch. For `dev`, also a nightly scheduled task in the claude.ai project with the prompt `Run craft:sweep`, unless the project has one. It fixes open findings, and it reminds the owner of tickets that wait for their OK.
6. **Write the brief.** Write the brief as a Linear document in the Linear project from step 2, or from `.claude/craft.md`, titled `Brief: Dev environment` or `Brief: Staging and production`, with the `craft:clear-technical-prose` skill:
   - **Intent:** who uses this environment and what for. For `dev`, the users are the owner and the agents that build the project.
   - **Parts:** each part and what it is for.
   - **Places:** for `dev`, a section each for **Local**, **Cloud agents**, and **CI**. For `deploy`, a section each for **Staging**, **Production**, **Promotion** (how a merge reaches each one, and who approves it), and **Rollback**. In each, how every part runs there, and how you know it works. For `dev` with a scenario, these sections also hold everything that its `## Setup` asks for.
   - **Craft wiring:** for `dev`, every value for `.claude/craft.md`: the Linear team, the Linear project, the GitHub repo, the base branch, and the required checks, verify skill, and app driver skill that the walking skeleton adds. Also what the verify skill and the app driver skill must do for each part. Also the lines that `craft:plan` adds to the project's `CLAUDE.md`: the `@.claude/craft.md` import, this line for the project's own skills in project threads:

     > If a skill is unknown, read `.claude/skills/<name>/SKILL.md` and follow it.

     and the craft-only rule, word for word:

     > Every code change goes through craft. Start with `craft:plan`, for one ticket or a bigger piece of work. Never edit code outside a craft step.

     For a project with several codebases in its repository, also the `Parts` row for `.claude/craft.md`, in the format of **Parts** in `craft:rules`. It holds only a codebase with its own folder. Storage, background jobs, and external services from the **Parts** section of this brief are not in it, unless one is such a codebase. With a scenario, also the row `| Scenario | <name> |`.

     Also these four items, for the engineering rules of the project:

     - **Stacks:** the row `| Stacks | <list> |` for `.claude/craft.md`, in the format of **Engineering rules** in `craft:rules`. Map `/` only when one profile covers every part. Otherwise map the folder of each part with a profile. When that part sits at the repo root and another part has no profile, map its top-level folders, never `/`. No `Stacks` path may hold the folder of a part without a profile: where a top-level folder holds both, map its subfolders. When `Stacks` does not map `/`, say in the brief that files right at the repo root follow no profile: only the shared rules and `docs/engineering.md`. Write `none` when no part has a profile. A part whose stack has no profile is not in `Stacks`. Say so in the brief. **After approval** files its profile ticket.
     - **Metric tools:** for each `Stacks` path, the tool and the command of each metric, copied from the `## Metrics` table of its profile. For a part without a profile, choose a tool and a command for each metric of `## Metrics` in `<rules>/engineering.md`, and write `Not measured: <metric> — <reason>` for a metric the stack cannot measure. A `crap` tool counts a file that no test loads as 0% covered.
     - **Project rules:** the first rules for `docs/engineering.md`, as rule bullets under `## <topic>` headings, in its format in `craft:rules`. An `(ADR)` decision is no rule: its ADR in `docs/adr/` holds it, and the reviews check the code against the ADRs. A first rule comes from the code or from `CLAUDE.md`, with `Source:` the code path or the `CLAUDE.md` line. In a repo with code, name the conventions that the code shows.
     - **Test seam:** the `CLAUDE.md` line that says where the tests of each part connect to the code, from **CI**. It starts with `**Test seams.**`. If `CLAUDE.md` already has a test seam line, name that line instead.

     For `deploy`, the checks the deploy adds, where the app driver runs against staging, and the changes to `.claude/craft.md`.
   - **Constraints:** hard values, word for word as the owner gave them, such as versions, regions, plan limits, and budgets.
   - **Decisions:** each decision from the conversation, one line each. Mark the ones you took yourself `(agent)`. Mark the lasting ones `(ADR)`: `craft:plan` writes them to `docs/adr/`.
   - **Owner checklist:** from step 5, under its three headings.
   - **Product brief:** only for `dev`. The link to the product brief, if there is one. The walking skeleton's ticket run starts its plan after its merge.
   - **Later:** for `dev`, what the deploy will need that the dev setup must not block. For `deploy`, what waits for more users or a bigger plan.
   - **Open for the plan:** what the plan must still settle.
7. **Builder check.** Start a subagent on the `brief reviewer` model from `models.md` from `craft:rules`. Give it only the link to the brief, and this task:

   > Load the `craft:bstack` skill first. You will plan this environment into tickets and build them as an agent in a fresh cloud session, and you cannot talk to the person who wrote the brief. Read it. List only the questions you would still need answered: places where you would have to guess, and a wrong guess would matter, such as a part with no way to run in one of the places, a secret or account nobody named, or a check that cannot pass in CI. For each, give the question and why the answer changes the plan. Rank them by importance. If nothing important is left, say "nothing important left".

   Sort its questions as `craft:brainstorm` does: answered already, minor (decide it yourself and mark it `(agent)`), or the owner's. Ask the owner's questions in one message, most important first, and update the brief.
8. **Check the owner's first items.** Check each **Before the plan** item that you can, such as `gh api repos/<repo>/branches/<base>` for the base branch, and the team's states and labels in Linear. Mark each one done or still open in the brief.

## Approval

Ask the owner in chat to approve the brief, with its link, by 👍 on the message or a reply "approve". List the **Before the plan** items that are still open: the owner does them before the plan starts.

Setup takes no `key=value` argument. A reply with one, such as `design-variants=`, `mode=`, `platforms=`, or `note=`, is not an approval: say that setup takes no `key=value` argument, and ask again. Any other reply is feedback: go back to the step it belongs to. There is no gate and no Linear comment here, because there is no ticket yet. The plan gate is the first formal gate.

## After approval

For each part that **Craft wiring** says has no profile, file a ticket `Write the <stack> profile` in the Linear team from the brief and the Linear project `Craft`, in **Backlog**, with the label `profile`. Create the label in the team when it is missing. Name in it the project and the folder that wait for the profile. If an open ticket in the Craft project has that title, add a link to the brief there instead.

When the **Before the plan** items are done, start `craft:plan` in a new session on the brief, as **After approval** in `craft:brainstorm` describes, with this prompt: `Run craft:plan on <brief link>.` For `dev`, tell the owner that the product brief, if there is one, gets its own plan when the walking skeleton is merged. Tell the owner in chat in one line.

## Done when

The brief is a Linear document in the project's Linear project, the owner has approved it, and `craft:plan` is started on it.
