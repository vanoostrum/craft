---
name: sweep
description: Craft sweep, outside the ticket flow. Read the open entries of the project's Findings log, mark the ones whose fate is known, weigh the cost of each other finding against its value, start at most 8 fixes through the ad hoc route of craft:plan, and mark each entry fixed or dropped. Use when the owner or the nightly scheduled task says "Run craft:sweep".
model: opus
---

# craft:sweep

Load the `craft:rules` skill first, and follow it where this skill does not say otherwise. Then load `craft:bstack` with the Skill tool, before any pstack skill. Then read the engineering rules, as **Engineering rules** in `craft:rules` says.

The sweep runs in a session of the project repo, outside the ticket flow, as `craft:rules` says: no ticket, no gate, no step comment, no branch, and no commit. Its fix tickets follow the ticket rules. It changes no code itself.

`<craft>` is the plugin root, two folders above this skill's base directory, and `craft <command>` means `python3 <craft>/cli/craft.py <command>`. Pass each free-text value of a `craft` call through a shell variable that a quoted heredoc fills, and every other value in double quotes. Before each call, replace each `·` in a field with `,`, and join the lines of a field with a space.

## Steps

1. **Mark what is known.** Run `craft sweep`. It marks each `open` entry whose fix ticket is **Done** `fixed`, and each entry whose fix ticket is canceled, or whose source PR closed without a merge, `dropped`, with an `agent` entry in the Decision log. It skips each entry whose fix ticket or source PR is still open. It prints JSON: `merge_approval`, whether the project's standing merge approval is in force; `marked` and `skipped`, each with its reason; and `weigh`, the entries left for this skill. Keep the JSON for the end message.
2. **Check at the head.** Run `git fetch origin "<base>"`, with `Base branch` from the config. For each `weigh` entry, read the place that its `<what>` names at `origin/<base>`, with `git show` or `git grep`, and check out nothing. When the problem is gone, run `craft log finding --entry <n> --status fixed`.
3. **Rule candidates.** An entry with the label `rule candidate` starts its `<what>` with its kind: `(project)`, `(stack <stack>)`, or `(shared)`.
   - A `(project)` candidate that the sweep takes becomes a fix in step 5. Its prompt asks for the rule in `docs/engineering.md`, ending with `Source: Findings log #<n>, <source>`, where `<source>` is the entry's PR URL or `Codebase review: <date>`, so the ticket's criterion asks for it, as ADR 0016 requires.
   - A `(stack <stack>)` or `(shared)` candidate in a project other than `Craft` becomes a rule change ticket in the Linear project `Craft`, in **Backlog**, as **Rule change ticket** in `craft:rules` says, with the Linear tools: search first, and add the entry's source as evidence to a ticket with the same file and bold name. Then run `craft log finding --entry <n> --fix "<key>"`, so the entry waits until that ticket is **Done** or canceled. File it also when `merge_approval` is false. It does not count in the 8.
   - A `(shared)` candidate in the project `Craft` itself is an ordinary fix for `<rules>/engineering.md`.
4. **Weigh.** For each `weigh` entry left, weigh what a fix gives against what it costs. A fix gives a clearer, safer, or smaller codebase. It costs the change, its review, and the risk that it breaks something. Prefer a fix that removes code. Drop an entry whose fix costs more than it gives: run `craft log finding --entry <n> --status dropped`, then `craft log decision --ticket "Findings log #<n>" --kind agent --decision "dropped: <why>" --confidence <low|medium|high> --stakes <low|medium|high>`. Confidence is how sure the sweep is, and stakes is what a wrong drop would cost.
5. **Start the fixes.** Group the entries worth fixing into fixes. One fix may cover several entries in the same place, and each fix gives exactly one fix ticket. When `merge_approval` is false, start no fix. Otherwise start at most 8 fixes in this run, the ones that give the most first. For each fix, in a claude.ai project, ask the coordinator for a new thread with the prompt `Run craft:plan on Findings log #<n>[, #<m>]: <what>`, and ask it to attach the owner's merge approval message, by the message id of the newest `merge approval` entry that `craft log read decision --ticket "<Linear project>" --kind "merge approval"` lists and that no `overturned` entry from `craft log read decision --kind overturned` names. Outside a claude.ai project, list the prompts in the end message. The **Ad hoc route** of `craft:plan` creates the fix ticket, writes its key into each entry, gives a hard gate fix the `hard-gate` label, and starts its ticket run. A hard gate fix counts in the 8. A fix that waits on a question or a hard gate waits in its own thread, and the sweep does not wait for it. Each other entry worth fixing stays `open` for the next run.
6. **End message.** Send one chat message, written with `craft:clear-technical-prose`. It lists each fix that this run started, with its entries and its prompt; each rule change ticket, with its key and title; each drop, with its reason, from step 1 and step 4; each entry marked `fixed`, from step 1 and step 2; and the number of entries skipped or left `open` for the next run. When `merge_approval` is false, it says that no fix started, and holds the filled standing merge approval sentence from **Merge approval** in `craft:plan`, ready to copy. Then stop.

When a `craft` call fails, run it once more. When it fails again, stop, and send the end message with what the run did so far, the command, and the CLI line. The next run starts again from step 1, and marks nothing twice.

## The owner's merge approval

When the owner replies in this thread with the filled standing merge approval sentence, word for word, log it as **Merge approval** in `craft:plan` says: `craft log decision --ticket "<Linear project>" --kind "merge approval" --decision "<message id>"`, and say in one line that the fixes start at the next run. A sentence that names another project, repo, or base branch logs nothing: say in one line what differs.
