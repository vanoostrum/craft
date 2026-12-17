---
name: plan
description: Craft step 0. Turn a brief from craft:brainstorm or craft:setup, a project spec, or a set of features for a working app, into short Linear tickets and a rough gallery, ask every open question in one message at the plan gate, then create the tickets and start a ticket run for each ready one. Use for new work, a feature of one or two tickets too.
model: opus
argument-hint: "<brief, spec, file, or link> [design-variants=<n>] [platforms=<list>] [mode=<gated|one-shot>] [note=<text, file, or link>]..."
---

# craft:plan

Load the `craft:rules` skill first, and follow it. Then load `craft:bstack` with the Skill tool, before any pstack skill. Then read the engineering rules, as **Engineering rules** in `craft:rules` says, and `domain-docs.md` from `craft:rules`.

This step decides how the work is broken up, what the main screens look like, and each ticket's intent and acceptance criteria. It runs `craft:design` in ticket mode for each ticket that adds or changes a screen.

## When to use it

- A new project starts from a spec.
- A working app gets a set of new features, for example after the MVP.

A feature that fits in one or two tickets runs this step too, with one or two tickets.

## Input

One of:

- a brief from `craft:brainstorm`: a link to a Linear document titled `Brief: <name>`;
- an environment brief from `craft:setup`: a link to `Brief: Dev environment` or `Brief: Staging and production`;
- a project spec or a feature description from the owner, as text, a file, or a link;
- the key of a plan ticket that stopped in **After approval**: resume as **After approval** says.

Optional steering arguments follow it, as Steering in `craft:rules` describes. A brief's `Steering` section counts as arguments; arguments given here replace its values. Every plan stops at its gate, whatever `mode` says. `craft:design` reads `design-variants` and `platforms` from the plan ticket's `## Steering`.

An idea that is not yet clear, with no answer yet to what it is for and why, starts at `craft:brainstorm` instead.

## Ticket format

A ticket has a title and a body with two sections, in this order. `## Intent` holds one to three sentences on what changes, for whom, and why. `## Acceptance criteria` holds a numbered list. Each criterion is testable and observable, such as "Asking for the version returns the version from the package metadata". For a `ui` ticket, each screen state cites its gallery page. The body has no other `## ` heading. Consumes, Produces, and the decisions stay in the plan document, and the Decision log holds the answers.

## Steps

`<craft>` is the plugin root, two folders above this skill's base directory, and `craft <command>` means `python3 <craft>/cli/craft.py <command>`. Pass each free-text value of a `craft` call through a shell variable that a quoted heredoc fills, and every other value in double quotes. A body with more than one line goes as `--body-file -`, with a quoted heredoc on stdin.

1. **Plan ticket.** Use the Linear project from the config; for a brief of a project with no `.claude/craft.md` yet, use the Linear project that holds the brief. For other input in a project with no `.claude/craft.md`, start at `craft:setup dev` instead. Create a plan ticket in it, titled `Plan: <name>`, with the input in its description (for a brief, its link) and the steering arguments under `## Steering`. Move it to **Specifying**. Tell the owner the key. Gate comments go on this ticket, and the tickets of the plan become its sub-issues.
2. **Read what exists.** For an increment, read the code, `GLOSSARY.md`, `docs/adr/`, `design/`, and the open tickets in the Linear project first. For a new project, read whatever the repo already has. Read the files and links in the notes under `## Steering`.
3. **Questions.** Ask the owner nothing before the gate, apart from design rounds. Collect each question over the bar, as **Question bar** in `domain-docs.md` says, and each conflict with an engineering rule, as **Rule conflicts** there says. Decide the rest yourself, as **Agent and default decisions** there says. For a brief, ask only what it left open, and do not reopen its Intent, Goals, Directions, or Decisions.
   - If the code or the slicing conflicts with a section of the brief, make it a question, and name the brief section.
   - For an increment, ask only about the new scope and its effect on the existing app: migrations, flows that change, and what must keep working.
   - For an environment brief, the questions are technical, and the brief already settles most of them. Ask only what its **Open for the plan** lists, and what the builder check could not settle.
4. **Slice the work** into vertical tickets. Each ticket delivers something a client can see and test on its own.
   - **Size.** Split a slice only where the owner could reject one part at the gate and approve the other. If the owner would only judge two parts together, they are one ticket. Fold setup, configuration, and docs into the ticket that needs them; they are never a ticket of their own. An environment brief is the exception, as **Environment tickets** says.
   - **Environment tickets.** For an environment brief, the client of each ticket is the owner and the agents that build the project, and the setup is the deliverable. A ticket is done when someone can see it work in the places the brief names, such as "a fresh cloud agent runs the tests and they pass". Every other ticket of the plan Consumes what the first one Produces, so the first one blocks it:
     - For `Brief: Dev environment`, the first ticket is a **walking skeleton**: the smallest app with every part, running locally, on a cloud agent, and in CI. It adds the required checks, the verify skill, and the app driver skill, and replaces their `none yet` values in `.claude/craft.md`. Its verify skill and CI also print the metric report, as **Metric report** in `craft:rules` says, with the tools that the brief's **Metric tools** names. It adds a test that each `## In CLAUDE.md` link in `docs/engineering.md` points at the `CLAUDE.md` line that holds its rule, and it updates the links when it changes `CLAUDE.md`.
     - For `Brief: Staging and production`, the first ticket is a **deploy skeleton**: one small change that reaches staging and production along the brief's **Promotion**, and is rolled back along its **Rollback**.
     - Items under **Owner first** and **Owner after** in the brief's **Owner checklist** are not tickets: list each one under **Up front**, with the ticket that needs it.
     - Write each `(ADR)` decision of the brief to `docs/adr/` in step 6.
   - **Interfaces.** For each ticket, name what it **Consumes** from earlier tickets, and what it **Produces** for later tickets: the routes, models, events, glossary terms, or screens that another ticket builds on, by their exact names. Set a "blocked by" relation only where a ticket's Consumes names what another ticket Produces. Then as many ticket runs as possible run in parallel.
   - **Fields.** Give each ticket a title, its text in the **Ticket format**, its Consumes and Produces, a Linear priority, and a milestone. A milestone is a set of tickets that gives the owner something to try in the app. Mark each ticket that adds or changes a screen as `ui`. Put the tickets in build order.
5. **Design pass.** If any planned ticket is `ui`, run `craft:design` in project mode with the main flows first, the plan ticket key, and the brief's **Look** section, if there is one. It reads `design-variants`, `platforms`, and the notes from the plan ticket's `## Steering`, and settles the platforms. With a **Look**, it freezes the look that the brainstorm settled, and draws only the main-flow screens that the Look does not cover. Without one, it sets the visual identity if there is none, and draws one rough page per main flow. For an increment, it extends the existing gallery and lists each existing page that changes. Add a ticket for each missing screen that it finds, and repeat this step for the new flows. Then run `craft:design` in ticket mode for each `ui` ticket, with its row and its text from the plan document. Each design round is its own chat message, and every round comes before the one question message. The gallery pages go on the plan PR.
6. **Commit** the plan-wide terms, ADRs, and project rule changes as **Who writes** in `domain-docs.md` says. For a `Brief: Dev environment` in a repo without `.claude/craft.md`, also write `.claude/craft.md` from the brief's **Craft wiring**, with `none yet` for the required checks, the verify skill, and the app driver skill, and its `Stacks` row as **Craft wiring** gives it. Add the `CLAUDE.md` lines from the brief's **Craft wiring**, word for word: the `@.claude/craft.md` import, the unknown-skill line, the craft-only rule, and the test seam line, unless `CLAUDE.md` already has a test seam line. Write `docs/engineering.md` from its **Project rules**, unless the repo has one, in the format of **Engineering rules** in `craft:rules`, with each `Source:` the path of the ADR that this PR writes for the decision. The file has no `## Lessons` section, and a `## Metrics` table only when the brief sets a project threshold. Under `## In CLAUDE.md`, link each rule line as `../CLAUDE.md?plain=1#L<n>`, with the bold names **Test seams.**, **Unknown skills.**, and **Every change through craft.** If the brief has no **Stacks** item, write `| Stacks | none |` and no `docs/engineering.md`. If the repo has a `docs/engineering.md`, or the brief has no **Stacks** item, say so in the PR body. Commit them next to the gallery commits from step 5, with the `Craft-Issue` trailer. Push the branch, and open a PR against the base branch with `craft pr <plan key> --body-file -`. Its body has a one-line summary, the plan ticket link, and the plan. It has no acceptance criteria or app evidence.
7. **Write the plan** as a Linear document in the Linear project, titled `Plan: <name>`, and link it from the plan ticket description. Use the `craft:clear-technical-prose` skill:
   - **Goal:** one or two sentences.
   - **Scope** and **Out of scope.**
   - **Constraints:** hard values that every ticket must keep, such as version floors, limits, platforms, and naming or copy rules. Copy them word for word from the input or the brief. Do not paraphrase them.
   - **Decisions:** the decisions of the plan, one line each, each marked `(agent)` or `(default)`. Include the platforms from `design/README.md`, if the design pass ran.
   - **Tickets:** a table in build order, with title, intent, priority, milestone, `ui` yes or no, blocked by, consumes, produces, and gallery pages.
   - **Ticket texts:** each ticket's `## Intent` and `## Acceptance criteria`, as `craft ticket create` gets them.
   - **Questions over the bar:** the numbered questions, each with its options and a recommended answer.
   - **Changed pages:** for an increment, each existing gallery page that changes, and how.
   - **Risks:** only if there are any.
   - **Up front:** from step 8.
8. **Up front.** Find what only the owner can do, and what costs money, and write it under **Up front** in the plan document.
   - **Owner checklist:** every **Before the plan**, **Owner first**, and **Owner after** item of the brief, and every other action that a ticket needs from the owner, such as an account, an API key, a secret in the cloud environment, a network host, a Linear state, or a repository setting. For each item: the ticket, where the owner does it, and the value to use. Check each one you can, and mark it done or open.
   - **Paid services:** every external service that a ticket uses and that costs money, or can start to cost money, such as a host past its free plan, a database, an email or SMS service, or an AI API. For each one: the ticket, the plan, the price, the free limits, and what makes the cost grow. Read the current price on the provider's pricing page, and write the date you read it. Follow `preferences.md` from `craft:setup`. Say if a choice leaves the plan the owner is on, such as a commercial use on a Hobby plan. If no service costs money, write `none`.
9. **Review in a fresh agent.** Start a subagent on the `plan reviewer` model from `models.md` from `craft:rules`, so the review is not biased by having written the plan. Give it only the plan ticket key and the PR number, and this task. The first review of the plan is a full review. For a follow-up review, also give it the previous review and the fix summaries since it: the latest review comment on the PR, and the fix summary comments after it.

   > Load the `craft:bstack` skill first. Follow `findings.md` from `craft:rules`: a full review, or a follow-up review if you got the previous review. Read the input, the plan document that the Linear ticket links, and the PR diff. Check that:
   > - every flow and requirement in the input is covered by a ticket, and nothing out of scope is in a ticket;
   > - each ticket is a vertical slice that a client can see and test on its own;
   > - each ticket is split only where the owner could reject one part and approve the other, and no ticket is only setup, configuration, or docs, unless the input is an environment brief;
   > - for a `Brief: Dev environment`, the first ticket is a walking skeleton, and every other ticket Consumes what it Produces, each ticket says how an agent in a fresh cloud session sees it work, and the PR writes `.claude/craft.md` with the `Stacks` row of **Craft wiring**, and `docs/engineering.md`, each one if the repo had none; the walking skeleton makes its verify skill and CI print the metric report;
   > - for a `Brief: Staging and production`, the first ticket is a deploy skeleton that reaches production and is rolled back, and every other ticket Consumes what it Produces;
   > - each item of the brief's **Owner checklist** under **Owner first** or **Owner after** is under **Up front**, with the ticket that needs it;
   > - the "blocked by" relations have no cycles, and the build order respects them;
   > - each name in a ticket's Consumes is in the Produces of an earlier ticket, spelled the same, and each name in a Produces is consumed by a later ticket or is visible to a client;
   > - the Constraints are word for word as in the input or the brief;
   > - each ticket that adds or changes a screen has the `ui` label and a gallery page, and no main flow is missing a screen;
   > - the gallery pages follow the gallery rules in `gallery.md` from `craft:rules`. Open their screenshots on the Linear ticket;
   > - the decisions agree with `GLOSSARY.md` and `docs/adr/`;
   > - the plan follows the notes under `## Steering` on the plan ticket;
   > - **Up front** names every owner action and every paid service that a ticket needs, with a price and the date it was read;
   > - each ticket text follows **Ticket format** in `craft:plan`;
   > - each ticket is blocked by exactly the tickets whose Produces it Consumes;
   > - each question under **Questions over the bar** is over the bar of `domain-docs.md`, each conflict with an engineering rule is a question with its three options, and each other decision is marked `(agent)` or `(default)`;
   > - for an increment, every existing page and flow that changes is listed.
   >
   > Report every finding at once, blocking or non-blocking, as `findings.md` says, each with the ticket or file it concerns. Give each non-blocking finding its tag, as **Non-blocking tags** in `findings.md` says. A check above that fails is a blocking finding, unless `findings.md` names it as non-blocking. Write the review with the `craft:clear-technical-prose` skill. End with the verdict line, with the counts, such as `PASS — 0 blocking, 2 non-blocking`.

   Post the review as a PR comment. If it ends in FAIL, fix each blocking finding in the plan, the tickets, or the gallery, in the step that it belongs to, and follow **Ripple check** in `findings.md`: post the fix summary as a PR comment. From the third failed review on, step back first, as **Step back** in `findings.md` says. A fix also fixes each `fix` finding. Then run a follow-up review. That counts as a failed attempt. After the first PASS with `fix` findings in a gate cycle, fix them and run one follow-up review, as **Ripple check** in `findings.md` says. The round's follow-up review is not a failed attempt. Put each `ask` and `decide` finding into the one question message as a numbered question, with its recommended answer. A fix after the owner's reply at the plan gate runs as item 1 of **After approval** says.
10. **Gate.** Run `craft log read decision --ticket "<Linear project>" --kind "merge approval"` and `craft log read decision --kind overturned`. A `merge approval` entry is in force when no later `overturned` entry names its `#<n>`. When none is in force, the message carries the filled standing merge approval sentence, ready to copy. Every plan stops at its gate. Post the one question message as `craft comment <plan key> Gate plan --body-file -`, and send the same text in chat. It holds the ticket table, the PR link, the review link, the numbered questions, each with its options and a recommended answer, the filled standing merge approval sentence when no `merge approval` entry is in force, **Up front**, the step back lines that **At the gate** in `findings.md` lists, and "Reply approve with your answers. A bare approve takes each recommended answer." Stop.

## Escalation

After 5 failed attempts (review or CI), follow Retries in `craft:rules`.

## Merge approval

Build threads merge on their own only with the owner's own words that name the merges and their target (`docs/adr/0007`). The standing merge approval sentence gives them those words:

Standing approval: craft may squash-merge each pull request for a ticket of Linear project `<project>` into `<base>` of `<owner/repo>` once its fresh review passes and its required checks are green, in any thread, without asking me again. Tickets at a hard gate wait for me.

`<project>`, `<base>`, and `<owner/repo>` are `Linear project`, `Base branch`, and `GitHub repo` from the config.

A reply with the filled sentence, word for word, is the merge approval and approves the gate. Post `craft comment <plan key> Approved "plan (merge approval in chat, message <message id>)"`. After the tickets exist, run `craft log decision --ticket "<Linear project>" --kind "merge approval" --decision "<message id>"`. A bare "approve" or 👍 approves the plan with no merge approval: post `craft comment <plan key> Approved "plan (in chat)"` or `"plan (👍 in chat)"`, go on, and ask once for the sentence in the end message. When the sentence arrives later in this thread, run that `craft log decision` call then. A reply with the filled sentence and answers gives the merge approval, and its answers count as item 1 of **After approval** says. A sentence that names another project, repo, or base branch is not the merge approval: say what differs, and wait for the right one.

## After approval

1. Apply the answers: a question with no answer takes its recommended answer. Write them into the plan document and the PR. Post a fix summary on the PR, and run one follow-up review, as step 9 says. When it ends in FAIL, fix and review again, each as a failed attempt, and after 5 follow **Retries** in `craft:rules`. When it passes with new non-blocking findings, fix each `fix` finding in the same fix, with no further review. A `decide` finding takes its recommended answer, logged as an `agent` entry in item 4. An `ask` finding goes into a new one question message, which is a new gate. Feedback that is not a listed option runs **Ripple check** in `findings.md` and a follow-up review, and posts a new one question message.
2. Merge the plan PR: wait for the required checks with **Wait for CI** in `craft:build`. Check that each required check is green on the head with `gh api repos/<repo>/commits/<head sha>/check-runs`. Then run `gh api -X PUT repos/<repo>/pulls/<n>/merge -f merge_method=squash -f sha=<head sha> -f commit_title="<PR title> (#<n>)" -f commit_message="Craft-Issue: <plan key>"`. The owner's gate reply approves this merge, so it does not go through `craft merge`. When GitHub or a permission check refuses it, try no other way: run `craft comment <plan key> plan escalated "needs the owner's go-ahead (refused)"`, ask the owner in chat to reply "merge" in this thread, with the PR link, and stop. After the owner's "merge", check the required checks and merge once more, then go on. Check that the branch is gone, as **After the merge** in `craft:build` says. The commits of item 1 and of its follow-up fixes may come after `🤖 Gate: plan`. Any other commit after the gate needs approval again.
3. Create the milestones, each named `<plan name>: <milestone>`. Create each ticket with `craft ticket create --title "<title>" --body-file - --parent "<plan key>"`, with `--blocked-by`, `--label ui`, `--milestone`, and `--priority` where they apply, blockers first, in build order. Each ticket stays in **Backlog** until item 5. File each rule change ticket as **Rule change ticket** in `craft:rules` says.
4. Log each answer and decision with `craft log decision`: one `answer` entry per answer, with `--ticket` the key of the ticket it concerns, or the plan key for a plan-wide answer; one `agent` entry per `(agent)` or `(default)` decision; and the merge approval, as **Merge approval** says. Confidence is how sure the plan was of its recommendation, and stakes is how much a wrong answer would cost. A rule exception is an `answer` entry whose decision starts with `(exception: <rule name>)`. Before each call, replace each `·` in a field with `,`, and join the lines of a field with a space.
5. Move each ticket to **Todo** with `craft state "<key>" Todo`, in build order.
6. Run `craft comment <plan key> plan success "<n> tickets under <plan document link>"` and `craft state <plan key> Done`.
7. Run `craft next`. For each printed key that is a sub-issue of the plan ticket, start a ticket run: in a claude.ai project, ask the coordinator for a new thread with the prompt `Run craft:build on <key>.` Ask it also to attach the owner's merge approval message to the thread, by the message id of the `merge approval` entry in force, when there is one. Start nothing for any other printed key. Outside a claude.ai project, list the keys and the prompt in the end message.
8. Tell the owner in chat in one line, with the runs started.

When a `craft log decision`, `craft ticket create`, or `craft state` call fails, run it once more. When it fails again, stop, leave the plan ticket in **Specifying**, and tell the owner the command and the CLI message. A rerun is the owner's "go on" in this thread, or `craft:plan` with the plan ticket key. It resumes **After approval** at the item that failed, and does not apply the answers or merge again. It first runs `craft log read decision --ticket "<key>"` for the plan key, each ticket key, and the Linear project, and skips each entry that the log already holds.
