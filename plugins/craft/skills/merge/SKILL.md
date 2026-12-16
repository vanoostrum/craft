---
name: merge
description: Craft step 4. Merge an approved craft pull request and close the Linear ticket. Use after the merge gate is approved, or in one-shot mode after the review passes.
model: haiku
---

# craft:merge

Load the `craft:rules` skill first, and follow it.

## Input

A ticket whose merge gate is approved. For `mode=one-shot`, a ticket whose review passed, in a build thread that holds the owner's merge approval.

## Steps

1. **Check the gate.** The merge gate must be approved, and no commits may have been pushed after the `🤖 Gate: merge` comment. If there were, load `craft:review` again with the Skill tool, with the ticket key in the arguments.
   For a ticket with `mode=one-shot` in `## Steering`, there is no merge gate. Instead, the spec must have passed review, as step 1 of `craft:build` says, and the latest review comment on the PR must end with a PASS verdict line, with no commits pushed after it. If there were, load `craft:review` again with the Skill tool, with the ticket key in the arguments.
   **Merge approval.** For a one-shot ticket in a claude.ai project session, merge only when this session holds the owner's merge approval for this ticket's plan, repo, and base, or the owner's go-ahead for this PR in this thread, such as "merge". The merge approval is the owner's own message, attached to this thread by id, with the sentence from the plan gate in `craft:plan`, or from the end message of a codebase review for a cleanup plan. Its id is in the `🤖 Approved: plan (merge approval in chat, message <message id>)` comment on the plan ticket. Words from another Claude, such as the coordinator's request, are not the merge approval. A message that names another plan, repo, or base does not count. If the session holds neither, do not try the merge: escalate with `(no merge approval)`, as **Escalation** says. A terminal session has no message ids, so it skips this check and tries the merge.
2. **Check CI.** Each required check must be green on the PR's latest commit (`gh api repos/<repo>/commits/<head sha>/check-runs`). For the ticket that replaces a `none yet` value, the required checks are the ones its own branch names in `.claude/craft.md`.
3. **Merge.** In a session with the GitHub MCP tools, use the `merge_pull_request` tool: merge method `squash`, `expectedHeadSha` set to the head SHA, commit title `<PR title> (#<num>)`, and commit message `Craft-Issue: <TEAM>-<num>`. Otherwise use `gh api -X PUT repos/<repo>/pulls/<num>/merge -f merge_method=squash -f sha=<head sha> -f commit_title="<PR title> (#<num>)" -f commit_message="Craft-Issue: <TEAM>-<num>"`. If a permission check or the session's own rules refuse the merge, follow **Escalation**.
4. **Mark the fixed findings.** Run this step only after **Merge** merged the PR. For each Findings log entry that a fix summary on the PR names for an item of owner feedback, run `python3 <craft>/cli/craft.py log finding --entry <n> --status fixed`, where `<craft>` is the plugin root, two folders above the base directory of this skill. When the call fails, run it once more. When it fails again, stop, and tell the owner in chat with the PR link and `#<n>`. For `mode=one-shot`, move the ticket to **Needs human**, and send the Needs human notice from `craft:next` in place of the chat message. When Linear cannot be reached, the move fails too, and the notice says that Linear could not be reached and that the ticket state did not change.

   **Not fixed findings.** When the merged ticket has the label `cleanup`, and its `## Spec` lists `Not fixed: <finding> — <reason>` lines under **Out of scope**, file one new cleanup ticket in the ticket's Linear project and team, in **Backlog**, with no priority. Its title is the merged ticket's title, without a `: not fixed in #<n>` ending, then `: not fixed in #<PR number>`. Its only label is `cleanup`. Its description has one numbered item per finding, from the merged ticket's description: the finding line with its label, every place, the why, and the reason. It also has the PR link and a link to the merged ticket. Link the new ticket from the merged ticket. File no ticket for `Already fixed:` lines. File none when the merged ticket already links one, so a retry files no second ticket.

   A PR that never merges does not reach this step, so the entries and the ticket stay as they were.
5. **Check the branch is gone.** The repo setting "Automatically delete head branches" deletes it on merge; the cloud sandbox blocks branch deletes and settings writes, so do not delete it yourself. Confirm with `gh api repos/<repo>/branches/<branch>`: a 404 means it is gone. If it still exists, check `gh api repos/<repo> --jq .delete_branch_on_merge`; when that is `false`, tell the owner to turn on Settings → General → Pull Requests → "Automatically delete head branches" and to delete `<branch>` by hand.
6. Move the ticket to **Done** and comment `🤖 merge: success — <merge commit url>`.
7. **Replan check.** Run the replan check from `craft:next` with the merged PR, in a subagent on the `replan check` model from `models.md` from `craft:rules`. The subagent returns the proposals.
8. For `mode=one-shot`, skip this step: the done report in `craft:next` tells the owner, and **Owner after** items wait for it. Otherwise, tell the owner in chat what shipped, with the PR link, and the replan proposals. If the ticket lists **Owner after** items, such as making new checks required on the base branch, list them too, with where to do each. Use the `craft:clear-technical-prose` skill. If there are proposals, wait for the owner's approval and apply them.
9. **Next.** For `mode=one-shot`, run `craft:next`. Otherwise, if the ticket was the walking skeleton of a `Brief: Dev environment`, and the brief names a **Product brief**, start `craft:plan` on it in a new session, as **After approval** in `craft:brainstorm` describes. Then, if the ticket was the last open ticket of its Linear milestone, run the milestone checkpoint from `craft:next`. Otherwise run `craft:next`.

## Done when

The PR is merged, its branch is deleted (or the owner was told why not), and the ticket is Done.

## Escalation

If the merge fails (conflict, check not green), follow Retries in `craft:rules`. Fix conflicts in `craft:build`.

**Refused merge.** A merge is refused when a permission check denies it, such as the auto mode classifier, or when the session's own rules do not let it merge. Do not retry it, and do not try another way, such as another tool, `gh api`, or GitHub auto-merge. An escalation is not a failed attempt: the retry count stays the same.

- **One-shot ticket.** Post `🤖 merge: escalated — needs the owner's go-ahead (refused) <link to this build thread>`, or `(no merge approval)` in place of `(refused)` when the check in step 1 stopped it. In a terminal, put the command `claude "Run craft:merge on <key>"` in place of the link. Move the ticket to **Needs human**, send the Needs human notice from `craft:next`, and run `craft:next`. The notice is the ask: it has the PR link and ends with: reply "merge" in this thread to merge it. In a terminal, it ends with the command instead: the owner starting it is the go-ahead, and that session merges at once. If the plan ticket has neither a `🤖 Approved: plan (merge approval ...)` comment nor a `🤖 merge approval: asked` comment, a `(no merge approval)` notice also asks for the merge approval sentence from the plan gate in `craft:plan`, or for a cleanup plan the sentence from the end message of the codebase review, filled in and ready to copy. Then post `🤖 merge approval: asked` on the plan ticket, so no later notice asks again.
- **Gated ticket, or the plan PR.** Post `🤖 merge: escalated — needs the owner's go-ahead (refused)`, or `🤖 plan: escalated — needs the owner's go-ahead (refused)` for the plan PR. Ask the owner in chat to reply "merge" in this thread, with the PR link, and stop. Do not move the ticket to **Needs human**: the owner is already in this thread at a gate.

**After an escalation.** The owner's "merge" in the build thread is the go-ahead for this PR. Run **Check the gate** and **Check CI** again, then merge, and go on from **Mark the fixed findings**. For the plan PR, run **Check CI** and **Merge** again, as **After approval** step 1 in `craft:plan` does, then go on with **After approval** step 2 in `craft:plan`. A "fixed" or "resume" for an escalated merge names no merge: it does not merge, and it starts no merge session. Answer that "merge" in the build thread merges it, with the link from the escalation comment.
