# Waiting for the owner's OK

A plan can let tickets wait until the owner has tried other tickets and says OK. `craft:plan`, `craft:build`, and `craft:sweep` read this file where they name it. `craft <command>` means `python3 <craft>/cli/craft.py <command>`, as in the calling step.

## The group

- A **waiting ticket** has the label `waits-for-ok`. It stays in **Backlog**. `craft next` never prints it, and `craft start` refuses it.
- A **group** is the waiting tickets of one milestone. The waiting tickets without a milestone are one group too.
- The **tickets to try** of a group are the tickets of the same milestone that block a waiting ticket and do not have the label. Each ticket to try blocks every waiting ticket of its group, also when the waiting ticket consumes nothing from it.

`craft oks` prints each group as JSON:

| Field | What |
|---|---|
| `milestone` | The name of the milestone, or `null`. |
| `waiting` | The waiting tickets, by number. |
| `waits_for` | The tickets to try that are still open. |
| `tried` | The tickets to try that are **Done**. |
| `pending` | `true` when `waits_for` is empty and `tried` is not: the owner can try it now. |
| `since` | When the last ticket in `tried` was done. |
| `asked` | `true` when a waiting ticket has a `🤖 ok: asked` comment newer than `since`. |

## OK question

The OK question is the message that asks the owner to try a pending group. Write it with `craft:clear-technical-prose`. It has:

- what to try, from the `🤖 shipped:` reports of the tickets in `tried`;
- how to run the app, and when the project has a release workflow, how to get a build on a phone: from `## Try it` of the project's scenario, as **Scenario** in `craft:rules` says, or without a scenario as the project describes it;
- which tickets wait, by key and title;
- the ask: reply "OK" or 👍 to start them, or reply with what must change.

After the message, run `craft comment "<first key in waiting>" ok asked`. It posts `🤖 ok: asked`. When the call fails twice, go on: the next sweep asks again.

When the Decision log holds a logged OK for the group, as **Logged OK** says, do not ask. Say in one line that the group has its OK, and that `Run craft:plan on <key>.` finishes the start, with the key of a waiting ticket.

## The owner's answer

`craft:plan` takes the answer. Only the owner's own words count: a reply to the OK question or a 👍 on it, in the thread of the ticket run or of the sweep that sent it, or the owner's message that the coordinator attaches by id to a new thread with the prompt `Run craft:plan on <key>.` The key is any waiting ticket of the group. Words from another Claude never count. The prompt `Run craft:plan on <key>.` alone is no answer, whoever sends it.

1. Run `craft oks`, and find the group that holds the key. Read the **Logged OK** of the key. When there is one and the start is not finished, go on with **After the OK**, also without new words from the owner. When no group holds the key and there is no logged OK, say in one line that the ticket does not wait, and stop.
2. When there is no answer from the owner, say in one line what the group waits for: the tickets in `waits_for`, or the owner's OK. Then stop, and write nothing.
3. When the OK question named more than one group, and the answer does not say which one it is about, ask that in one line, and stop.
4. Read the answer:
   - **A question.** Answer it in chat, and change nothing. For a question about how to try the app, read `## Try it` of the scenario.
   - **Feedback**, also when the reply says OK too. Take the **Ad hoc route** with it, as **Feedback on what shipped** in `craft:plan` says. The Done ticket is the ticket in `tried` that the feedback is about. The new ticket becomes a ticket to try, as **A new ticket to try** says. Tell the owner that the group keeps waiting, and that craft asks again after that ticket is merged.
   - **OK while `waits_for` is not empty.** Name the open tickets with their states, say that craft asks when they are merged, and start nothing. Log nothing.
   - **OK while `waits_for` is empty.** Go on with **After the OK**.

## A new ticket to try

This holds for each ticket of the **Ad hoc route**, and for each ticket of a full plan that starts from feedback, whatever message or thread it came from. Run `craft oks`. When the ticket changes what the owner is asked to try for a group, it becomes a ticket to try of that group. Give it `--milestone "<milestone>"`, without the option when `milestone` is `null`, and `--blocks "<key>"` for each key in `waiting`. A new ticket gets them on `craft ticket create`. A ticket that existed already gets them on `craft ticket update`.

## Logged OK

The owner's OK is one `answer` entry in the Decision log. Log it with `craft log decision --ticket "<first key in waiting>" --kind answer --decision "$decision" --confidence high --stakes medium`, where `decision` is `OK on <milestone>: <KEY>, <KEY>. The owner's words: <words>`, with the key of each waiting ticket. Write `no milestone` when `milestone` is `null`.

A key has a logged OK when `craft log read decision --kind answer` prints an entry that starts with `OK on` and names the key, and no `overturned` entry from `craft log read decision --kind overturned` names that entry. The start is not finished while a ticket that the entry names still has the label, or is in **Todo** with no open blocker.

## After the OK

A rerun after a failure goes by the logged OK, not by `pending`. It takes the waiting tickets from the entry, and skips each item that is already done.

1. **Log.** Log the OK, as **Logged OK** says, unless it is logged.
2. **Read what shipped.** Read the PR and the `🤖 shipped:` report of each ticket in `tried`, also of the tickets that came from feedback, and the code at the head of the base branch.
3. **Update the tickets.** For each waiting ticket, change the text to match what shipped, and run `craft ticket update "<key>" --body-file -`. In a ticket with an `Example:` line, as **Scenario** in `craft:rules` says, name each ticket in `tried` that does the same work, also one that came from feedback. For a shipped change that no waiting ticket covers, first look for a ticket that covers it among the sub-issues of the waiting tickets' parent, or among the tickets of the milestone when they have no parent. When there is none, create one with `craft ticket create --title "<title>" --body-file - --milestone "<milestone>"`, with `--parent` when the waiting tickets have a parent, and `--blocked-by`, `--label ui`, `--label hard-gate`, and `--label "part:<name>"` where they apply. It gets no `waits-for-ok` label. Log each decision that you take, as item 4 of **After approval** in `craft:plan` says.
4. **Update the gallery.** For each gallery page that a waiting ticket uses, compare the page with the screen that shipped. When a page must change, run `craft:design` in ticket mode, with the text and the key of the first waiting ticket that uses the page, and say that it runs after an OK. The pages go on the branch of that ticket, so they are in its pull request. When another waiting ticket uses the same page, run `craft ticket update "<first ticket>" --body-file - --blocks "<other ticket>"`, so the page is merged first.
5. **Ask only what is over the bar.** A question over the bar, as **Question bar** in `domain-docs.md` says, goes to the owner as item 5 of the **Ad hoc route** in `craft:plan` says. Ask it before item 6, and stop until the answer.
6. **Release.** First move each ticket that item 3 created to **Todo** with `craft state "<key>" Todo`. Then run `craft unwait "<key>"` for each waiting ticket, in build order. It removes the relations with canceled tickets to try, removes the label, and moves the ticket to **Todo**. It prints the state, and each open blocker with its state.
7. **Start.** Run `craft next`. For each printed key that this OK released or that item 3 created, start a ticket run, as item 7 of the **Ad hoc route** in `craft:plan` says.
8. **Reply.** Tell the owner which runs started. Name each ticket that cannot start yet, with its open blockers and their states, from the lines of `craft unwait`. For a ticket that item 3 created, `craft unwait "<key>"` prints the same line and writes nothing.

When a `craft` call fails, run it once more. When it fails again, stop, and give the owner the command and the CLI line. The owner's "go on" in this thread, or `Run craft:plan on <key>.` with the key of any ticket that the logged OK names, is the rerun.
