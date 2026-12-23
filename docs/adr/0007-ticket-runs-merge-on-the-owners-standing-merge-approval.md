# Ticket runs merge on the owner's standing merge approval

Narrowed by `docs/adr/0024`: in a project with parts, a base branch that moved only in parts that the PR does not change counts as not moved, when the PR changes no shared path.

Changed by CRAFT-329: a ticket with the `hard-gate` label does not merge on the standing merge approval. Its merge needs the owner's own message that names the PR, logged as a `merge approval` entry for the ticket. A bare "approve" or 👍 names no PR.

A craft 3 ticket run merges its PR without the owner. Two checks refuse a merge that only another Claude asked for: the project thread's own rule, and the auto mode block on merging a PR that no human approved. Both clear on the owner's own words that name the merge and its target. A bare "approve" clears neither.

So the owner gives one standing merge approval per project: a sentence that names the Linear project, the base branch, and the repo. Craft records its message id as a `merge approval` entry in the Decision log, and the coordinator attaches the message to each ticket run. An `overturned` entry that names the entry revokes it. `craft merge` checks the entry, green required checks on the head, a PASS newer than the head, and a base branch that has not moved, and then squash-merges. When GitHub or the auto mode block refuses the merge, the run stops at once. It tries no other tool, no GitHub auto-merge, and no retry. The ticket goes to **Needs human**, and the owner's "merge" in the run's thread starts one new try. A fix from the owner's other words after a refused merge stops after its review PASS, and waits for the owner's "merge", "fixed", or "resume", or a new thread that the owner starts with `Run craft:build on <key>.`, as the Needs human notice offers.

We rejected an allow rule in `.claude/settings.json`, because a project thread starts one folder above the repos and does not load it, and it would not clear the thread's own rule. We rejected GitHub auto-merge for these merges, because it schedules the same merge that no human approved.

Probes on 2026-11-17, for craft 2's one-shot merge approval: craft#37 (no approval) was refused, and craft#38 (approval attached) merged. Ticket CRAFT-333 probes the standing merge approval in a real app project.
