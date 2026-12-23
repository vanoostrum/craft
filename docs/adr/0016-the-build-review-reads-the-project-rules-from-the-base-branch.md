# The build review reads the project rules from the base branch

Changed by CRAFT-134: the reviewer and the finding checker also read the ADRs in `docs/adr/` as the base branch holds them.

The fresh reviewer and the finding checker read `docs/engineering.md` and `CLAUDE.md` as the latest commit of the base branch holds them, not as the PR branch holds them. A PR that changes the project rules gets a blocking `spec` finding, unless the ticket's acceptance criteria ask for the change.

A build writes the code and could also weaken or delete the rule that the code breaks, in the same PR. A reviewer that read the PR branch copy would then pass the code. The shared rules and the profiles are safe already: they come from the released plugin. Claude Code's own code review reads its `REVIEW.md` from the base branch for the same reason.

This narrows `docs/adr/0011`, which says that review checks the code against the same text that build follows: for a PR that changes the project rules, the review reads the base text.

We chose the base branch over the merge base, because the code lands on the base branch as it is now. We rejected reading the PR branch copy and flagging only the change, because the code would still be judged against the weakened rule. A PR that changes the rules on purpose is judged against the old rules, and its new rules hold from the next PR on.
