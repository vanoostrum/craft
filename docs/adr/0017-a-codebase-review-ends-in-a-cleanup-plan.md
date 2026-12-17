# A codebase review ends in a cleanup plan

Superseded by `docs/adr/0020`: a codebase review writes each finding to the Findings log, and the sweep fixes the ones worth it. It files no cleanup tickets and makes no cleanup plan.

A codebase review files one cleanup ticket per module, and makes a one-shot plan of them when its document is done. The review document is the plan document, and the owner's merge approval at the end of the review starts the run. The review filed 76 tickets in one project, and each one went through two gates, so the cleanup did not move without the owner.

We rejected a `mode=one-shot` flag on `craft:next` for Backlog tickets, because the review already knows the set, and a second step to start it would wait for the owner again. We rejected a standing approval in `.claude/craft.md`, because a merge needs the owner's own words in chat (`docs/adr/0007`). We kept one build at a time, because module tickets still share helpers, and parallel builds would conflict. We kept the usual one-shot grill and rejected a cleanup mode with no grill, because the grill asks only when it is unsure, and a fix that changes what users see should reach the owner before the merge.
