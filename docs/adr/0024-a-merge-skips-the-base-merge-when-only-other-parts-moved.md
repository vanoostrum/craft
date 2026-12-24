# A merge skips the base merge when only other parts moved

In a project with parts (`docs/adr/0023`), `craft merge` accepts a PR head that lacks commits of the base branch when two things hold. Every file that the PR changes belongs to a part. Every file that the base branch changed since the merge base belongs to a part that the PR does not change. A path that belongs to no part is a **shared path**, such as the API definition, the CI workflows, and `.claude/craft.md`. A shared path in the PR or in the base branch's change means a base merge, a new CI run, and a follow-up review, as `docs/adr/0021` says. So does a comparison that GitHub cuts off at its limit of 300 files.

Without this rule, each backend merge makes every open app PR repeat its CI and its review, although no file that they read has changed. The skip is safe because a CI job of a part reads only that part's folder and the shared paths. Neither differs between the PR head and the merged result. A job that reads two parts is the exception, so such a job also runs on each push to the base branch.

We rejected asking GitHub for up-to-date branches, because that rule knows no parts and forces the base merge that this rule skips. We rejected taking the part from the ticket's label, because a PR can change more than its ticket names, and the diff cannot be wrong about it.
