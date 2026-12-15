# Craft 3 replaces craft 2 on dev and reaches main in one release

The agents run the released craft from `main` (`docs/adr/0004`). Craft 3 replaces craft 2 in place on `dev`, one ticket at a time, and each ticket deletes the craft 2 skill text and tests that it replaces. Craft 2 stays on `main` and keeps serving the projects until the release of craft 3.0.0. That release is one merge of `dev` into `main`, so one revert of it, from the tag `v2.12.1`, restores craft 2.

No craft 2 release comes from `dev` while craft 3 is on it. A fix to craft 2 in that time is a hand fix on a branch from the latest 2.x tag (`docs/adr/0002`).

Before the release, one real app ticket runs through craft 3 from a checkout of `dev`: the agent runs the CLI and reads the skills from the checkout. The release waits until no ticket of any project is in **Specifying**, **Ready to build**, **Building**, or **In Review** under craft 2. A ticket in **Todo** or **Backlog** that craft 2 planned needs no migration: craft 3 plans it at the size of one ticket before its build.

Until the owner says that craft 3 stays, craft 3 adds only what craft 2 ignores, such as Linear documents and labels. It changes nothing that craft 2 reads, such as `.claude/craft.md`, the Linear states, or the comment formats.

We rejected craft 3 as a second plugin next to craft 2, because the account marketplace syncs from `main`, and a second plugin would reach `main` before it is proven. We rejected new skill names next to the old ones on `dev`, because both need the names `craft:plan` and `craft:build`.
