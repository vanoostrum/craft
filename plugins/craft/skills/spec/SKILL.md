---
name: spec
description: Craft step 1. Turn a feature description or a Linear ticket into a spec with testable acceptance criteria, then stop at the spec gate. In one-shot mode, grill every ticket of the plan in one session, with no gate. Use when the owner asks to work on a ticket or describes a new feature.
model: opus
argument-hint: "<ticket key, one-shot plan key, or feature> [design-variants=<n>] [platforms=<list>] [note=<text, file, or link>]..."
---

# craft:spec

Load the `craft:rules` skill first, and follow it. Then load `craft:bstack` with the Skill tool, before any pstack skill.

Then read the engineering rules, as **Engineering rules** in `craft:rules` says.

## Input

One of:
- a ticket key, e.g. `ABC-12`;
- a feature description typed by the owner;
- a one-shot plan ticket, from the prompt `Run craft:spec on the one-shot plan <plan key>.`, which `craft:next` sends. Run **One-shot** below. A ticket key of a one-shot ticket runs **One-shot** too, starting with that ticket.

Optional steering arguments follow it, as Steering in `craft:rules` describes.

When `craft:next` starts this step, the prompt also has a `Brief:`, the blocker brief. It sums up the tickets that block this ticket: their goals, what they produce for this ticket, and the decisions and domain docs that this ticket builds on. This session starts fresh for each ticket, so the blocker brief, `GLOSSARY.md`, and `docs/adr/` are what it knows of the other tickets.

## Steps

1. **Get the ticket.**
   - Ticket key: read it, with all comments.
   - Description: create a ticket in the Linear team and the Linear project from the config, with a short title and the description. Tell the owner the key.
   - Steering arguments: write them under `## Steering` in the ticket description. They replace the values that are already there.
   - Spec feedback: the owner's feedback at the spec gate, or a `🤖 spec review:` comment from the plan-scope review in `craft:next`. The fix that follows, in steps 3 and 5, follows **Ripple check** in `findings.md` from `craft:rules`, and ends with the fix summary as `🤖 fix: <one line>` on the ticket. The spec review in step 6 after it is a follow-up review.
2. Move the ticket to **Specifying**.
3. **Grill.** Run the `craft:grill-with-docs` skill on the ticket. It asks the owner questions in rounds and reads the code to find facts. Follow it, with these rules:
   - Read `GLOSSARY.md` and `docs/adr/` first, if they exist. Then read the blocker brief. Read a blocking ticket's full spec only when the blocker brief leaves a question about it open.
   - If the ticket came from a plan, read the plan document first: the `Plan: <name>` document that the plan ticket links. For a cleanup plan, the plan document is the one that **Cleanup plan** in `craft:rules` names. Ask only what the plan left open. Keep the ticket's Consumes, Produces, and Constraints: use the names and values exactly as they are written. A change to one of them is a replan proposal, not a spec decision.
   - Ask the rounds in chat. This is an exception to the Chat rule in `craft:rules`.
   - If the ticket is already clear, the first frontier can be empty. Then skip to the next step.
   - Do not write `GLOSSARY.md`, ADR files, or `docs/engineering.md` in the repo now. Write the new and changed glossary terms, ADRs, and project rules into the spec, under **Domain docs**. `craft:build` commits them.
   - If the owner gave spec feedback, grill only the decisions that the feedback opens again. A `🤖 spec review:` comment from the one-shot spec review counts as spec feedback. Fix what you can decide yourself, and ask the owner only what **What to ask** names.
   - Read the ticket's `🤖 replan` comments. They name the decisions of other tickets that changed this one.
   - If `craft:build` sent the ticket back with a stale spec, grill only the decisions that the merged code changed. If it sent the ticket back with `spec approach`, grill only the decisions that its step back names.
   - **Rules.** Check the ticket against the engineering rules that you read. Ask the owner about each conflict between the ticket and a rule, whatever your certainty: a conflict is always in the **What to ask** scope. Name the rule by its file and bold name, and give three options:
     1. The ticket follows the rule, and the spec changes.
     2. The ticket takes an exception: write `(exception: <rule name>)` under **Decisions**, and the review accepts the break.
     3. The rule changes. A project rule changes in `docs/engineering.md`, in the ticket's own PR: write the change under **Domain docs**. A shared or profile rule gets a rule change ticket, and this ticket takes an exception until that ticket is released.
   - **Rule change ticket.** When the owner picks a change to a shared or profile rule, file a ticket in the Linear team from the config and the Linear project `Craft`, in **Backlog**, also when this ticket is in another project. Title: `Change <file> rule **<name>**`, where `<file>` is `engineering.md` or `profiles/<stack>.md`. Description: the rule's file and bold name, the proposed wording, the reason from the grill, and a link to this ticket. For a profile rule, add the label `profile`, and create the label in the team when it is missing. A shared rule gets no label. The rule, with its file and its bold name, is the dedupe key: before you file, search the open tickets of the Craft project for one about the same rule. If there is one, add a link to this ticket there as evidence, and file no second ticket.
   - **What to ask.** Ask the owner only about:
     - what the feature does for its users: behavior, rules, and scope;
     - UX: screens, flows, states, and copy;
     - an architecture choice that goes against `docs/adr/`, the existing code, or the plan or spec;
     - a conflict between the ticket and an engineering rule, as **Rules** says.
   - **How sure you are.** For each question in that scope, judge how likely the owner is to accept your recommended answer. Ask it only when your certainty is medium or low. When your certainty is high, because the ticket, the plan, the ADRs, the existing screens, or the owner's earlier answers already point to it, do not ask. Take your recommended answer and write it under **Decisions** in step 5, marked `(default)`, so the owner can override it at the gate. When in doubt, ask.
   - **What to decide yourself.** Do not ask about a technical choice where your recommended answer follows the code, the ADRs, or common practice. Do not ask how to handle an error case when the right handling is clear. Do not ask about the test seam or how to test: use the test seam rule in `CLAUDE.md`, and write it under **Testing decisions** in step 5. Write each decision you take yourself under **Decisions** in step 5, marked `(agent)`, so the owner sees it at the gate.
4. **Design.** If the ticket has the `ui` label, run the `craft:design` skill in ticket mode. It returns the gallery pages for this ticket. If the grill shows that a ticket without the label changes a screen, add the label and run it too.
5. **Write the spec** into the ticket description, below the original text, under `## Spec`. Use the `craft:clear-technical-prose` skill for its text. Base it on the decisions and the code from the grill. Read more code if a plan task needs it.
   - **Goal:** one or two sentences.
   - **Scope:** what changes.
   - **Out of scope:** what does not. For a cleanup ticket, list each finding that the spec does not fix as `Not fixed: <finding> — <reason>`, or `Already fixed: <finding> — <PR link>` when an earlier PR fixed it.
   - **Decisions:** the decisions from the grill, one line each. Mark the technical ones you took without asking with `(agent)`, and the high-certainty ones on behavior, UX, or architecture with `(default)`.
   - **Review focus:** up to five inputs or conditions that the criteria imply but do not name, and that are most likely to hurt a user, such as an empty list, a duplicate, a very long name, or a lost connection. One line each: the input, and what a user would expect to happen. Most likely first. Each one gets a test in **Plan**. If there are none, write `none`, after you checked.
   - **Paths:** only if the spec adds or changes states or transitions. A table with one row per path: the start state, the event, the result, and the acceptance criterion that covers it. Each path through the new or changed states is a row, including the paths that fail or go back.
   - **Places:** only if the spec adds or changes a rule, term, format, or value that the repo states in text, such as a skill, a doc, the glossary, an ADR, or `CLAUDE.md`. A table with the columns Rule, File, and Sentence, with one row for each file that states it, and the exact new sentence, or `remove` for a sentence that goes. Find the files with the same search as **Ripple check** in `findings.md`.
   - **Acceptance criteria:** a numbered list. Each one is testable and observable, e.g. "Asking for the version returns the version from the package metadata". For a `ui` ticket, each screen state cites its gallery page, e.g. "The search screen with no results matches `design/pages/search/empty.html`".
   - **Gallery pages:** for a `ui` ticket only. Each page from `craft:design`, with one line on what it shows.
   - **Testing decisions:**
     - **Test seam:** where the tests connect to the code, as the test seam rule in `CLAUDE.md` names it. Name any unit test and the reason for it.
     - **What the tests check:** the behavior a user or client sees at the seam. Not the internals, so the tests stay valid when the code behind the seam changes.
     - **Prior art:** the existing tests to copy, named by test and file.
   - **Plan:** a few ordered tasks, each small enough to test on its own.
   - **Domain docs:** only if there are any. The exact `GLOSSARY.md` entries and ADR files to add or change, in the formats of the `craft:domain-modeling` skill, and the `docs/engineering.md` rules to add or change, in the format of **Engineering rules** in `craft:rules`.
   - **Risks:** only if there are any.
   If a spec already exists and the owner gave feedback, update it instead and note what changed.
6. **Spec review.** For a ticket with `mode=one-shot`, **One-shot** below runs it instead. Otherwise, run the spec review in ticket scope, as `spec-review.md` from `craft:rules` describes. Give the subagent the ticket key. For a follow-up review, also give it the previous review and the fix summaries since it, as `spec-review.md` says. Post the review on the ticket as `🤖 spec review: <PASS or FAIL> — <n> blocking, <m> non-blocking`, with the review below it. If it ends in FAIL, fix each blocking finding, and follow **Ripple check** in `findings.md`: post the fix summary as `🤖 fix: <one line>` on the ticket. From the third failed review on, step back first, as **Step back** in `findings.md` says. Fix each `fix` finding with the blocking findings. For a finding that needs the owner, ask in chat, as a grill round. For a finding in another ticket's spec, propose the change in the replan check. Then run a follow-up review. That counts as a failed attempt. After the first PASS with `fix` or `ask` findings in a gate cycle, fix them and run one follow-up review, as **Ripple check** in `findings.md` says. The round's follow-up review is not a failed attempt. Ask each `ask` finding, and each blocking finding that needs the owner, in chat as a grill round before the gate.
7. **Replan check.** Run the replan check from `craft:next` with this spec's decisions and domain docs. Add each item under **For the replan check** of the latest spec review to the proposals.
8. **Gate.** Post `🤖 Gate: spec` with the spec review link, the acceptance criteria, the `(default)` decisions, the **Non-blocking findings** that **At the gate** in `findings.md` lists, each with its recommended answer, the step back lines that **At the gate** in `findings.md` lists, the replan proposals, and "Reply approve, or give feedback." List the non-blocking findings as **At the gate** in `findings.md` says, and say that "approve" keeps the spec as it is, and that a reply with numbers takes those answers as feedback. If the spec has more than 10 acceptance criteria, also propose a split: the tickets, and the criteria in each. A cleanup ticket has one criterion per finding, and is never proposed for a split. The owner decides; craft never splits a ticket on its own. For a `ui` ticket, the gate also approves the gallery pages: list them, and point to their screenshots on the ticket. In chat, ask for approval, by 👍 on the message or a reply "approve", with the ticket link, the number of criteria, and the `(default)` decisions, one line each, so the owner can override any of them before approving. If there are none, leave the list out. Stop. After approval, this session only hands the ticket off, as **After approval** says. It does not load `craft:build`, `craft:review`, or `craft:merge`, even when the request that started the session asked for the build too: `craft:next` starts the build in a new session.

## One-shot

**One-shot.** A ticket with `mode=one-shot` in `## Steering` has no spec gate: the grill and the owner's answers are its approval. One session grills every one-shot ticket of the plan, one after another, so the owner answers all grills in one place. The terms **one-shot ticket**, **stuck**, and **left to spec** are the ones in **One-shot** in `craft:next`. Do not post `🤖 Gate: spec`.

This session keeps only the rules, the plan document, and a **decision log**: two to four lines per specified ticket, as a blocker brief has. The heavy reading and writing for each ticket runs in fresh subagents, one at a time, so the session stays small and each spec gets a clean context. If the session was compacted, load `craft:rules` and `craft:spec` again before the next ticket.

1. **Start.** Read the one-shot plan ticket, the plan document, `GLOSSARY.md`, and `docs/adr/`. Build the decision log from the `## Spec` of each one-shot ticket that has one. Read the state from Linear, so a new session goes on where an earlier one stopped.
2. **Loop.** While a one-shot ticket is left to spec, take the first one in build order, for a cleanup plan as **Cleanup plan** in `craft:rules` says, whose blockers are all in **Ready to build**, **Building**, **In Review**, or **Done**, skipping tickets with `mode=gated`. Before you move it to **Specifying**, first move every other one-shot ticket in **Specifying** back to **Todo**: an earlier session or a replan can leave one there. Work on one ticket at a time, with at most one one-shot ticket in **Specifying**. Move, scout, or grill the next ticket only after the current one is in **Ready to build** or **Needs human**, so its scout sees the current ticket's decisions. Between two tickets, no ticket is in **Specifying** for a moment. That does no harm: the loop's own `craft:next` calls run the build lane only. A grill round asks about the current ticket only. Never put another ticket's questions in it, do not preview them, and do not ask the owner to answer several tickets together. For each ticket:
   1. **Scout.** Start a fresh subagent on the `spec scout` model from `models.md`. Give it the ticket key, the plan document, the decision log, and the absolute paths of the engineering rule files, as **Engineering rules** in `craft:rules` says. It loads `craft:bstack`, reads them, reads the ticket with its comments, the code, and the docs, as steps 1 and 3 describe, and returns: the facts from the code; the open questions in the **What to ask** scope, each with a recommended answer and how sure it is, and each conflict with a rule as an open question, whatever its certainty; and the `(agent)` and `(default)` decisions it proposes.
   2. **Grill.** Ask the owner the open questions in rounds in chat, as step 3 describes, and follow **How sure you are**. If an answer opens a question that needs more facts, ask the scout again. Run `craft:design` in ticket mode here for a `ui` ticket, because design rounds need the owner.
   3. **Write.** Start a fresh subagent on the `spec writer` model from `models.md`. Give it the ticket key, the scout's facts, each question with the owner's answer word for word, the decisions, the gallery pages, the decision log, and the absolute paths of the engineering rule files. It reads them, and writes `## Spec` as step 5 describes, and returns the number of criteria, the `(default)` lines, and a decision log entry. The owner's answers win over any default it proposes. If the spec has more than 10 acceptance criteria, ask the owner in a grill round whether to split the ticket, with a proposed split. A cleanup ticket has one criterion per finding, and is never proposed for a split. Craft never splits a ticket on its own. When the spec writer fixes a spec, after a review FAIL or a plan-scope `🤖 spec review:` on the ticket, give it the findings and the owner's answers. It also fixes each `fix` finding of a ticket-scope review: after a FAIL, and after the first PASS with `fix` or `ask` findings in a gate cycle, as step 6 says. It follows **Ripple check** in `findings.md`, and returns the fix summary. Post it as `🤖 fix: <one line>` on the ticket. After the third failed review and later, give it the earlier reviews and fix summaries too, so it can step back.
   4. **Review.** Run the spec review in ticket scope, as `spec-review.md` describes, against the specs written so far. For a follow-up review, also give the subagent the previous review and the fix summaries since it. After a re-spec from a plan-scope FAIL, the first ticket-scope review is a follow-up review of the plan-scope findings on this ticket, as `findings.md` says. Post it on the ticket as `🤖 spec review: <PASS or FAIL> — <n> blocking, <m> non-blocking`, with the review below it. Fix a FAIL in this session, and follow **Ripple check** in `findings.md`: ask the owner a finding that needs them as a grill round, and let the spec writer fix the spec. From the third failed review on, the spec writer steps back first, as **Step back** in `findings.md` says. Let the spec writer fix each `fix` finding as step 6 says, and ask each `ask` finding as a grill round before the ticket moves to **Ready to build**. After the fifth FAIL, counted after the latest `🤖 resume:` comment, move the ticket to **Needs human**, send the Needs human notice from `craft:next`, and go on with the loop.
   5. **Replan.** Run the replan check from `craft:next` with this spec's decisions and domain docs, and follow its one-shot rule.
   6. **Ready.** Move the ticket to **Ready to build**. Comment `🤖 spec: success — <n> criteria (one-shot)`. Add its entry to the decision log. Send no chat message: the next grill round follows. Then run `craft:next` for the build lane only, which may start a build of this or another ticket. This call never starts a spec session or the plan-scope review.
3. **End.** When no one-shot ticket is left to spec, run `craft:next`. It runs the plan-scope review and, when the run is done, the done report. This session's work ends here.

## Done when

The ticket has a `## Spec` section and a `🤖 Gate: spec` comment, and the owner has been asked. For `mode=one-shot`, no one-shot ticket of the plan is left to spec, and each specified one is in **Ready to build** or **Needs human**. A `ui` ticket also has its gallery pages committed on its branch.

## After approval

See The gate in `craft:rules`. One approval covers the spec and the replan proposals.

1. Apply the replan proposals, as the replan check in `craft:next` describes.
2. Move the ticket to **Ready to build**. Comment `🤖 spec: success — <n> criteria`.
3. Run `craft:next`. It starts the build lane if this ticket or another one is ready, and starts the next grill in a new session. This session's work ends here. It does not load `craft:build`, `craft:review`, or `craft:merge`, even when the request that started the session asked for the build too: `craft:next` starts the build in a new session. In a claude.ai project, it asks the coordinator for a new thread.
