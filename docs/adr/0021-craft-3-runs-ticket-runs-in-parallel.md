# Craft 3 runs ticket runs in parallel

Narrowed by `docs/adr/0024`: in a project with parts, a ticket run does not merge the base branch when it moved only in other parts and the PR changes no shared path.

Narrowed by CRAFT-367: a ticket that the owner must try first also blocks each ticket with the label `waits-for-ok` in its milestone, even when that ticket consumes nothing from it.

Changed by CRAFT-326: the owner's own words also clear a hold, as a reply in the run's thread or a new `Run craft:build on <key>.`. The new run first checks with `craft merge` for a merged PR. When there is none, it moves the ticket back to **Todo** and claims it with `craft start`.

The owner wants builds to run in parallel as much as possible (2026-12-16). In craft 3, `craft next` prints every ticket that is ready to build: it is in **Todo**, and every ticket that blocks it is **Done**. A ticket in any other state, such as **Backlog** or **Canceled**, is never printed. A ticket run starts for each one at once, with no limit per project. `craft start` moves a ticket to **Building**, and refuses a ticket that is not in **Todo**, so **Building** is the hold that keeps a second run off it. A hold that a dead run left behind is the owner's to clear, by moving the ticket back to **Todo**. The plan sets a "blocked by" relation only where a ticket consumes what another produces.

Parallel runs touch the same files more often. So before its merge, a ticket run merges the latest base branch into its own branch. When the base moved, it waits for CI on the new head, and the reviewer re-checks the files of the PR's diff that the base merge changed, and each conflict that the run resolved. When the base moves again in that time, the run merges it again, until the base has not moved at merge time; a repeat is not a failed attempt. A conflict that the run cannot settle moves the ticket to **Needs human**, and the other runs go on. After its merge, a run runs `craft next`, so each newly unblocked ticket starts at once.

This reverses the reason of `docs/adr/0017` for one build at a time. We rejected a fixed limit per project, because the owner asked for as much parallel work as possible, and a conflict costs one ticket a **Needs human**, not the whole run.
