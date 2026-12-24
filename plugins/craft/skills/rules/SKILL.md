---
name: rules
description: The rules of craft for every step. Load it first in every craft step. It holds the project config, the flow, the gates, Linear comments, notes, retries, models, and git naming.
---

# craft:rules

Craft takes a Linear ticket from plan to merge for the owner. The owner approves the plan at the plan gate. Then a ticket run builds, reviews, and merges each ticket on its own, under the standing merge approval. The `craft:*` skills hold the steps. They are generic, and they read the project's values from `.claude/craft.md`.

## Terms

| Term | Meaning |
|---|---|
| craft | This plugin. It runs the work for the owner. |
| the project | The repository that installs craft: the repository this session works in. |
| the owner | The human who owns the project. |
| gate | A point where work stops for the owner's approval: the plan gate. |
| retry | Another try after a step fails. |
| note | A standing note: a bullet under `## Standing notes` in `.claude/craft.md`, for every ticket. |

## Files of the project and of craft

Read `.claude/craft.md` in the project first. It holds these keys:

| Key | What |
|---|---|
| Linear team | The Linear team key, such as `CRAFT`. One team holds the tickets of all of the owner's projects. |
| Linear project | The Linear project of this project, such as `LibRag`. Its documents hold the briefs and plans, and its tickets are the project's backlog. |
| GitHub repo | `<owner>/<repo>`. |
| Base branch | The branch that PRs target. |
| Required CI checks | The checks that must be green before a merge. |
| Verify skill | The project skill that installs, lints, type-checks, and tests, as the required checks do. |
| App driver skill | The project skill that launches the app, drives each entry point, and saves evidence and screenshots. |
| Parts | Optional: the parts of a project with several codebases in its repository, as **Parts** below says. |
| Scenario | Optional: the kind of setup that the project has, as **Scenario** below says. |

A project new to craft has no `.claude/craft.md` yet. `craft:setup` asks the owner for the Linear team, the Linear project, and the GitHub repo, and `craft:plan` takes all values from the **Craft wiring** of the `Brief: Dev environment`, and writes `.claude/craft.md` with its `Stacks` row, and `docs/engineering.md`, in its PR.

A project set up before craft 2.3 has no `Linear project` key. Before any step reads the project's tickets, ask the owner which Linear project holds this project, or offer to create one named after it with `linear_team.py` from `craft:setup`. Write the key into `.claude/craft.md` on the step's branch, or, for a step without a branch, in a small PR of its own. Until then, use every open ticket of the Linear team. Tickets of this project that sit in other Linear projects of the team move into it when the owner agrees.

A key with the value `none yet` waits for the ticket that creates it, such as the walking skeleton from a `Brief: Dev environment`. That ticket reads the new values from its own branch, and its own build, review, and merge use them: it proves its verify skill, its app driver skill, and its checks on its own PR. Any other step that needs a `none yet` value skips that work and says so in its step comment.

Its `## Standing notes` section holds notes for every ticket. Every step reads them before it starts, and follows the notes that concern it. It reads a file or link in a note when the note concerns its work.

These paths and names are fixed in every project:

| What | Where |
|---|---|
| Glossary | `GLOSSARY.md` |
| ADRs | `docs/adr/` |
| Design gallery | `design/`: `design/README.md` holds `Current stage` and `Platforms`; `design/gallery.css` and `design/pages/` hold the pages. |
| UI label | The Linear label `ui`, on tickets that add or change a screen. |
| Part label | The Linear label `part:<name>`, on a ticket that changes one part, as **Parts** below says. |
| Hard gate label | The Linear label `hard-gate`, on a ticket whose merge waits for the owner's own words that name its PR, as **Hard gate** in `craft:build` says. A ticket is a hard gate when it sets up or changes staging, production, or the release path, or starts a release itself, such as a release workflow or a store upload. It is also one when it adds an external service, or a plan of one, that costs money or can start to cost money, as **Paid services** in `craft:plan` says. It is also one when it removes, renames, or retypes stored data, or drops data. An ordinary feature merge that continuous deploy ships is not a hard gate, and neither is an additive schema change, such as a new table, column, entity, or optional attribute. |
| Waiting label | The Linear label `waits-for-ok`, on a ticket that waits until the owner has tried other tickets and says OK, as `waiting.md` says. `craft:plan` sets it, and `craft unwait` removes it. No other step starts, moves, or changes such a ticket. |
| Engineering rules | Three layers, as **Engineering rules** below says: `<rules>/engineering.md`, `<rules>/profiles/<stack>.md` for each profile that `Stacks` names, and `docs/engineering.md`. `CLAUDE.md` keeps the commands and the test seam rule: where tests connect to the code. |

Craft's own files sit next to this skill, in its base directory. The steps write that directory as `<rules>`:

| File | What |
|---|---|
| `models.md` | The model for each step, each subagent, and each pstack role. |
| `domain-docs.md` | How craft asks the owner the right questions, and how a step keeps `GLOSSARY.md` and `docs/adr/`. |
| `findings.md` | The rules of every fresh review and every fix: the full review, blocking and non-blocking findings, the follow-up review, and the ripple check. |
| `waiting.md` | The tickets that wait for the owner's OK: the group, the OK question, the owner's answer, and the start after the OK. |
| `gallery.md` | The gallery rules: platforms, page rules, who changes the gallery, and the rollout stages. |
| `scripts/gallery-shot` | Takes a screenshot of a gallery page for one platform. |
| `engineering.md` | The shared rules: the engineering rules for every project. |
| `scenarios/` | The scenario files, one `<name>.md` per kind of project setup. |
| `profiles/` | The stack profiles, one `<stack>.md` per stack, and the template `_template.md`. |

A project skill is a skill in the project's `.claude/skills/`, such as the verify skill. If the Skill tool does not know it, read `.claude/skills/<name>/SKILL.md` and follow it.

## pstack

Load `craft:bstack` with the Skill tool before any `pstack:` skill. A hook blocks pstack skills until it is loaded. Where bstack differs from pstack, including pstack's session-start instruction to use `pstack:poteto-mode`, bstack wins. If no `pstack:` skill is available, stop and tell the owner to enable `pstack@craft`.

## Engineering rules

The engineering rules are the written rules that a project's code must follow. They come in three layers. The project rules win over the profile, and the profile wins over the shared rules (`docs/adr/0011`).

| Layer | File |
|---|---|
| Shared rules | `<rules>/engineering.md`, for every project. |
| Stack profile | `<rules>/profiles/<stack>.md`, for each profile that `Stacks` names. |
| Project rules | `docs/engineering.md` in the project. |

- **Stacks.** The key `Stacks` in `.claude/craft.md` names the profile of each path of the repo, as one table row `| Stacks | <list> |`. `<list>` is `none`, or comma-separated pairs `` `<path>` → `<profile>` ``, such as `` `/` → `python-fastapi`, `web/` → `nextjs` ``. A path is relative to the repo root and ends with `/`, and `/` is the whole repo. A missing key reads as `none`. A step reads every profile that `Stacks` names. A file follows the profile of the longest path that holds it. A file in `profiles/` whose name starts with `_` is a template, and `Stacks` never names it.
- **Rule format.** Each rule in every layer is one bullet that starts with a bold name, such as `**Catch narrowly.**`. A finding names a rule by its file and its bold name, such as `engineering.md` **Catch narrowly.**
- **`docs/engineering.md` format.** The file has, in this order:
  - a `# Engineering rules` title;
  - one line that says the project rules win over the profile and the shared rules, and that a decision an ADR in `docs/adr/` records is not repeated in the file;
  - `## <topic>` sections of rule bullets. The file holds no rule that only restates an ADR: the ADRs are the one place for their decisions, and the reviews check the code against them. Each bullet ends with `Source:` and the code path, the `CLAUDE.md` line, the Findings log entry, or the lesson behind it. A rule from a rule candidate ends with `Source: Findings log #<n>, <source>`, where `<source>` is the entry's PR URL or `Codebase review: <date>`. A rule from a craft 2 lesson keeps `Source: lesson, <PR URL>`. A rule that overrides a rule of another layer ends with `Replaces: <file> **<name>**`;
  - an optional `## Metrics` table `| Metric | Threshold |`, just before `## In CLAUDE.md`, with a threshold that replaces the one of the profile and of `engineering.md` for this project, as **Metric report** says;
  - last, a section `## In CLAUDE.md`: one bullet per rule that `CLAUDE.md` holds, such as the test seam rule, with its bold name and a link to its line in `CLAUDE.md`, and no copy of its text.
- **Read the rules.** `craft:plan` and `craft:build` read the rules right after they load `craft:bstack`, before their first numbered step. Read each rule file with the Read tool, in full. First read `<rules>/engineering.md`: it holds for every project, so read it before anything else, also when `.claude/craft.md` is missing. Then read `Stacks` in `.claude/craft.md`, each profile that `Stacks` names, and `docs/engineering.md`. `craft:review` gives the fresh reviewer the absolute path of each of these files, with `<rules>` written out as the base directory of `craft:rules`, because the subagent does not know `<rules>`, and with `docs/engineering.md` as the base branch holds it, as **Copy the base rules** in `craft:review` says.
- **Skips.** Do not ask the owner about a missing rule file. Skip it, go on, and name each skip in the step comment:
  - no `Stacks` key, `none`, or no `.claude/craft.md`: `Stacks: none`;
  - a profile that `Stacks` names, without a file: `profile <stack> missing`;
  - no `docs/engineering.md`: `no docs/engineering.md`.
- **Metric report.** The project's verify skill and CI print it. It measures the metrics of `## Metrics` in `<rules>/engineering.md` at the merge base of the PR branch with the base branch, and at the head, so the build review can judge what the PR changes. It adds no required check (`docs/adr/0012`). Each project's verify skill makes its own report, because project CI does not have the craft plugin. Its PR form, which the build review reads, has:
  - a line `Head: <commit sha>` with the commit it measured;
  - a line `Tools: <metric>: <tool and version>, ...`;
  - a table `| Metric | Where | Base | Head |`, with one row per touched function and metric, and per touched file and metric. `Where` is `<path>` for a file metric and `<path>:<function>` for a function metric. `Base` is the value at the merge base, or `—` when the function or file is new;
  - below the table, one line `Not measured: <metric> — <reason>` per metric that the project cannot measure, such as `crap` without coverage.

  Its codebase form, for the codebase review, has the same `Head:`, `Tools:`, and `Not measured:` lines, and a table `| Metric | Where | Value |` with one row per function and metric, and per file and metric, of the whole repo at the head. Each form holds no thresholds: the reviewer takes them from the rule files, so a release that changes a threshold needs no change in any project.

  Touched: a function is touched when the PR adds it or changes a line in it. A file is touched when the PR adds or changes it. A renamed or moved file takes its base value from the old path, through git's rename detection, and a renamed function from its old name, where the tool can tell. Only where it cannot tell does a renamed function count as new. A deleted function or file has no row.

  Crossing: the head value is over the threshold, and the base value is at or under it, or `—`. A value equal to the threshold is not over it. A function or file that is already over at the base gives no metric finding, also when the PR makes it worse: that excess is for the codebase review. A function that the diff shows moved from another file or name with its body unchanged is no crossing, also when the report shows it as new. The threshold of a file or function comes from the first layer that sets it: `docs/engineering.md`, then the profile of the file's longest `Stacks` path, then `engineering.md`. A profile's `shared` keeps the threshold of `engineering.md`.
- **Rule exception.** The owner can let a ticket break one rule, by option 2 of **Rule conflicts** in `domain-docs.md`. It is an `answer` entry for that ticket in the Decision log, whose decision starts with `(exception: <rule name>)`. An exception entry on a plan ticket counts for each of its sub-issues. In a build review, a break of that rule is no finding. A codebase review applies no exception.

## Parts

A project can have several codebases in its one repository, such as an iOS app, an Android app, and a backend. Each one is a part (`docs/adr/0023`).

- **The `Parts` row.** The optional key `Parts` in `.claude/craft.md` names the parts, as one table row `| Parts | <list> |`. `<list>` is `none`, or comma-separated pairs `` `<path>` → `<name>` ``, such as `` `ios/` → `ios` (ios), `web/` → `web` (desktop, mobile), `services/api/` → `api` ``. The words in brackets are the platforms of the part's app, by their names in `gallery.md`. A part with no screens has no brackets. A path is relative to the repo root, does not start with `/`, and ends with `/`. A name has only lowercase letters, digits, and `-`. Each path and each name comes once. A missing key reads as `none`. `craft config` prints the parts. A `craft` command that reads the config stops on a malformed row, and names the problem.
- **Shared path.** A path that no part holds, such as an API definition or a CI workflow. When the base branch moved, `craft merge` asks for no base merge if neither the PR nor the base branch changed a shared path, and they changed no part in common (`docs/adr/0024`).
- **Part label.** A ticket that changes one part has the label `part:<name>`, also when it changes a shared path with it. A ticket has at most one part. A ticket that changes only shared paths, or the whole repo, such as a walking skeleton, has no part label. Set the label with `craft ticket create --label "part:<name>"`, or on an existing ticket with `craft label "<key>" "part:<name>"`. Both refuse a name that `Parts` does not hold, and a second part.
- **Ticket platforms.** The platforms on which a `ui` ticket is designed, built, and reviewed: the platforms of the ticket's part, or all of `Platforms` in `design/README.md` for a ticket without a part label. The design step after the owner's OK also draws the other platforms that a page covers, as **Ticket mode after an OK** in `craft:design` says; the build and the review stay on the ticket platforms. A `ui` ticket never has the label of a part without platforms.

## Scenario

A scenario is a file that describes one kind of project setup: its parts, their build order, and what setup must settle (`docs/adr/0023`). The steps read it, and hold no scenario detail themselves. So a new kind of setup needs one new file in `<rules>/scenarios/`, and no change to a step.

- **The `Scenario` row.** The optional key `Scenario` in `.claude/craft.md` names the project's scenario, as one table row `| Scenario | <name> |`. The file is `<rules>/scenarios/<name>.md`. Without the row, or with `none`, the project has no scenario, and each step skips what it says about one.
- **The sections.** Each scenario file has these sections, in this order. A step reads its sections with the Read tool.

  | Section | What | Read by |
  |---|---|---|
  | The first paragraph | Which projects the scenario fits. | `craft:setup` |
  | `## Parts` | The folder, the name, and the platforms of each part. | `craft:setup`, `craft:plan` |
  | `## Order` | The leading part, the following parts, the order in which the parts are built, and which tickets wait for the owner's OK. | `craft:plan` |
  | `## Setup` | What the dev environment must settle and hold. | `craft:setup`, `craft:plan` for a `Brief: Dev environment` |
  | `## Build` | What a ticket run reads before it builds a ticket of a part. | `craft:build`, `craft:plan` |
  | `## Try it` | How the owner tries what was merged. | `craft:build`, `craft:sweep`, and `craft:plan`, for the owner's OK, as `waiting.md` says |

- **The example.** A ticket of a following part links the matching tickets of the leading part. The last line of its `## Intent` is `Example: <KEY>, <KEY>`. When no ticket of the leading part does the same work, it has no such line.
- **A missing file.** When the row names a scenario without a file, do not ask the owner. Go on as without a scenario, and write `scenario <name> missing` in the step comment, or in the end message of a step without one.

## Flow

| Step | Skill | Linear state |
|---|---|---|
| Brainstorm an idea into a brief, with a fresh-agent check | `craft:brainstorm` | — |
| Describe the environments into a brief: dev at the start, deploy when the owner asks | `craft:setup` | — |
| Plan new work of three or more tickets, with a fresh-agent review | `craft:plan` | Plan ticket: Specifying |
| Ad hoc route: plan one or two tickets, with one question message when needed | `craft:plan` | The ticket: Backlog, then Todo |
| Design, for the main flows and for each planned ticket that adds or changes a screen | `craft:design` | Plan ticket: Specifying |
| 🚦 The gate: plan | — | Plan ticket: Specifying |
| Ticket run: build, test, review, and merge. It loads `craft:review` for the review. | `craft:build` | Building, In Review, then Done |
| Audit how well craft's phases did their job, weekly | `craft:audit` | — |
| Review the whole repo against the engineering rules, when the owner asks | `craft:review scope=codebase` | — |
| Sweep the Findings log, nightly | `craft:sweep` | — |

`craft:audit` runs outside the ticket flow, weekly or when the owner says "Run craft:audit". It judges the craft process against rubrics, and may read code as evidence, but proposes fixes only to craft, never to the code (`docs/adr/0010`). It has no ticket, no gate, and no step comment, makes no branch and no commit, and keeps its scores and findings in Linear only (`docs/adr/0009`). The rules below about tickets, gates, step comments, Steering, and git do not apply to it.

`craft:review scope=codebase` runs outside the ticket flow, when the owner says "Run craft:review scope=codebase". It reviews the whole repo against the engineering rules, writes the Linear document `Codebase review: <date>`, and writes each finding to the Findings log, but fixes nothing. It has no ticket, no gate, and no step comment, and makes no branch and no commit. The rules below about tickets, gates, step comments, Steering, and git do not apply to it.

`craft:sweep` runs outside the ticket flow, nightly from a scheduled task or when the owner says "Run craft:sweep". It weighs the open entries of the Findings log, starts at most 8 fixes through the **Ad hoc route** of `craft:plan`, one fix ticket each, and marks each entry `fixed` or `dropped`. It has no ticket, no gate, and no step comment, and makes no branch and no commit. The rules below about tickets, gates, step comments, Steering, and git do not apply to it. Its fix tickets follow them.

`craft next` prints every ticket that is ready to build, and a ticket run starts for each one at once, in parallel (`docs/adr/0021`).

When asked to "work on" a ticket, start a ticket run on it with the prompt `Run craft:build on <key>.` Start at `craft:brainstorm` for an idea that is not yet clear: what it is for, for whom, and why. It ends with a brief and starts `craft:plan` on it, or `craft:setup` first for a new project. Start at `craft:setup` to describe the dev environment of a new project or of a project that is new to craft, and later, when the owner asks, staging and production. Start at `craft:plan` for a brief, a project spec, or new work of any size: its **Ad hoc route** takes work of one or two tickets, a ticket without `## Acceptance criteria`, feedback on what shipped, and a sweep fix. When asked to pick up the next ticket, run `craft next`. Start `Run craft:plan on <key>.` for each printed key with `"criteria": false`, and a ticket run for each other key.

## Rules for every step

- **One project's tickets.** The Linear project from the config is what separates this project's tickets from those of the owner's other projects in the shared team. Every ticket craft creates goes into it. Before a step acts on a ticket, check that the ticket is in that Linear project. If it is in another one, stop and tell the owner which project it belongs to: it is built from another repository. A ticket without a project is not picked up until the owner puts it in one. One kind of ticket is the exception: a ticket about a shared or profile rule, such as a rule change ticket from `craft:plan` or `craft:sweep`, or a `Write the <stack> profile` ticket from `craft:setup`, lives in the Linear project `Craft`, whatever project raised it. A step in any project may file it there, or add evidence to it.
- **Rule change ticket.** A rule change ticket is a ticket about one engineering rule, in the Linear team from the config, in **Backlog**, titled `Change <file> rule **<name>**`, where `<file>` is `engineering.md`, `profiles/<stack>.md`, or `docs/engineering.md`. A shared or profile rule's ticket goes into the Linear project `Craft`, as **One project's tickets** says, and a project rule's ticket into the project's own Linear project. A profile rule's ticket has the label `profile`: create the label in the team when it is missing. Another rule's ticket has no label. Its description has the rule's file and bold name, the proposed wording, and the reason and the link that the filing step names. The rule's file and bold name are the dedupe key. Before you file, search the open tickets of the Linear project where the ticket goes. If one has the same file and bold name, add a comment with the link as evidence, and file no second ticket. If that ticket already has the link, add nothing, so a retry adds no second evidence.
- **Linear is the source of truth.** Read the ticket's current state and comments before acting. Do not rely on memory of earlier sessions.
- **Craft comments.** Every comment craft writes in Linear starts with `🤖`. Comments without it are from the owner. Each step adds one comment when it ends: `🤖 <step>: <success|failed|escalated> — <one line>`.
- **Screenshots on a ticket.** A step attaches a screenshot to a Linear ticket by an upload through the Linear connector. An upload that fails does not stop the step. Keep the screenshot in a folder that outlives the session, such as the project files of a claude.ai project. When there is no such folder, leave it in the evidence folder. The step comment then has a body with the line `Screenshots not attached: <reason>. They are in <folder>.` Pass the body to `craft comment` with `--body-file -`. A fix has no step comment, so its fix summary has the line. `craft:design` has none either: it returns the line, and the step comment of the calling step has it.
- **Dependencies.** A ticket with a Linear "blocked by" relation is not built until each ticket that blocks it is Done. `craft next` and `craft start` check this. They also leave out a ticket with the label `waits-for-ok`.
- **Audit data stays in Linear.** On a ticket with the label `audit` or `reviewer case`, the evidence stays in Linear (`docs/adr/0009`). The evidence is the `## Evidence` section of the ticket, or of its `🤖 plan: old description` comment after a rewrite, and the audit report. The acceptance criteria name no findings. The title names only the craft change. The PR (its title, its body, every comment, and every commit), the branch name, and every repo file, tests and fixtures too, quote only craft's skill text and summary numbers, such as "0 of 41 reviews". The build review checks this, as `findings.md` says.
- **Steering.** `craft:plan` takes one optional argument after its input: `design-variants=<n>`, default `1`. `craft:design` then draws `n` distinct prototypes of each new screen, side by side, and the owner picks one. After a brainstorm, a new screen is one that is not in the brief's **Look**. At the brief approval, `craft:brainstorm` names it when the brief has screens, and writes only a value the owner gave into the brief's **Steering**. `craft:setup` takes no `key=value` argument. `craft:plan` writes `design-variants=<n>` under `## Steering` on the plan ticket, with `1` when no value was given. `craft:design` derives the platforms as `gallery.md` says. No argument sets them. Scope is not an argument: `craft:plan` decides from the repo whether the work is a new project or an increment.
- **The gate.** At the plan gate, post the one question message, as step 10 of `craft:plan` says, then stop. The gate is approved when either:
  - the owner says "approve" in this chat. Then post `🤖 Approved: <gate> (in chat)` on the ticket, or
  - the owner reacts with 👍 to the gate message in this chat. Then post `🤖 Approved: <gate> (👍 in chat)` on the ticket. Only a 👍 on the gate message counts, and only if the chat delivers reactions to the agent. A 👍 that the owner removes again does not count, or
  - a comment from the owner on the ticket after the latest gate comment says "approve".

  The owner's reply with the filled standing merge approval sentence is the merge approval, as **Merge approval** in `craft:plan` says. A ticket run that stops for a missing merge approval takes the sentence in its own thread, as **Merge** in `craft:build` says. For a ticket with the `hard-gate` label, the merge approval is the owner's own words that name its PR, as **Hard gate** in `craft:build` says. The owner's message that the coordinator attaches by id counts as the owner's own words. Words from another Claude, such as the coordinator's, are never the merge approval, and a bare "approve" names no merge (`docs/adr/0007`). An `overturned` entry that names a `merge approval` entry revokes it.

  A reaction on a Linear comment does not count: craft cannot read reactions in Linear.

  Any other reply from the owner at the plan gate is feedback, as **After approval** in `craft:plan` says.
- **Writing for humans.** Write every chat message, Linear comment, spec, PR body, review comment, and doc with the `craft:clear-technical-prose` skill. The fixed formats in these rules keep their shape. The prose inside them follows the skill.
- **Chat.** Send a chat message only at the end of a step, at a gate, when blocked, for a design round in `craft:plan` or `craft:design`, for a new ticket key or the question message of the **Ad hoc route** in `craft:plan`, for the end message of `craft:sweep`, or for a question in `craft:brainstorm`. The message gives the result, what you need from the owner, and a link. The details go to the Linear ticket and the PR. Do not describe tool calls or progress in chat. A ticket run sends only these chat messages: the Needs human notice; one line when it stops at its start, such as for a ticket that is held, or that waits for the owner; one line with what differs when a sentence names another project, repo, or base branch; the hard gate notice when the run adds the `hard-gate` label; one line that asks the owner to name the PR, or that names the PR the run holds, at a hard gate stop; the new ticket keys, the question message, the answer to a feedback reply that only asks a question, and the end line of the **Ad hoc route**, when the run loads `craft:plan`; its what shipped message, as **After the merge** in `craft:build` says; the OK question; and each message that `waiting.md` names for the owner's answer to it, such as the reply that names the runs that started. The message also names what the owner must still do after the merge, such as a branch that is not gone, or a Findings log entry that is not marked `fixed`.
- **Needs human notice.** Each time a step moves a ticket to **Needs human**, it tells the owner at once in its thread, with a push notification where the environment has one. The notice names the ticket, what blocks it, what the owner must do and where, and the tickets that wait behind it. It ends with how to resume: "fixed", "merge", or "resume" in this thread, or a new thread with `Run craft:build on <key>.` Any other reply in this thread is feedback, and the run fixes it. For a refused merge, the reply is "merge". For a missing merge approval, the notice holds the PR link and the filled standing merge approval sentence, ready to copy, and the reply is that sentence. For a hard gate stop, the notice holds the PR link and why the ticket is a hard gate, and the reply is the owner's own words that name the PR, such as "merge #<n>". A comment or a state change in Linear does not resume a ticket: craft does not watch Linear.
- **Models.** Each step runs on the model in its `model:` header, and each subagent on the model in `models.md`. Read `models.md` now.
- **Subagents.** Run verify, CI polling, and log reading in a subagent, on the model from `models.md`. The subagent returns pass or fail. For a fail it returns the error and the file. Do not paste tool output into chat.
- **Retries.** A step gets at most 5 failed attempts. A failed attempt is a check that fails after the step thinks its work is done: the app driver or a red required check in a ticket run, a FAIL of the posted review in `craft:review`, or a FAIL from the fresh reviewer in `craft:plan`. A red test or verify while the step is still working is not a failed attempt. A review that stopped on a script or Findings log failure is not one, and neither is a base merge that the run repeats because the base moved. A `craft merge` refusal is no failed attempt: it stops the run, as **Merge** in `craft:build` says. A hard gate stop is no failed attempt either, and neither is a fix that the owner asks for at it. In a ticket run, at each failure, run `craft attempts <key>`: it prints `n`, the failures so far. When `n` is under 4, comment `🤖 build: retry <n+1> of 4 — <reason>` with `craft comment`, and try again. When `n` is 4, this failure is the fifth: move the ticket to **Needs human**, comment what was tried and what blocks, and send the Needs human notice. From the third failed review of the same plan or PR on, the fix steps back first, as **Step back** in `findings.md` says. The count starts again after a `🤖 build: escalated — spec approach` or a `🤖 resume:` comment.
- **GitHub.** Use the session's built-in GitHub connection; no extra token is needed. Use `gh api` with REST endpoints only. The cloud sandbox blocks GitHub's GraphQL API, so `gh pr ...` commands fail there. A ticket run opens its PR with `craft pr`, and merges with `craft merge`.
- **Git.** Branch `<team lowercase>-<num>/<slug>`, e.g. `abc-12/version-endpoint`: `craft start` creates or checks it out for a ticket run. PR title `[<TEAM>-<num>] <title>`: `craft pr` sets it. Every commit ends with the trailer `Craft-Issue: <TEAM>-<num>`. Never push to the base branch. Never commit secrets.
