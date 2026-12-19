# Engineering rules in three layers, loaded by each step

Narrowed by `docs/adr/0016`: for a PR that changes the project rules, the review reads the base branch copy of `docs/engineering.md`.

Changed by CRAFT-134: a project rule never only restates an ADR, and its `Source:` names the code path, the `CLAUDE.md` line, the Findings log entry, or the lesson behind it. The build and codebase reviews check the code against the ADRs themselves, and name a broken ADR by its file path and title.

Changed by CRAFT-343: a project rule from a rule candidate links its Findings log entry, as `Source: Findings log #<n>, <source>`. A rule from a craft 2 lesson keeps the PR it came from.

The engineering rules are the written rules that the code of a project must follow. They come in three layers:

- the **shared rules**, in the craft plugin at `plugins/craft/skills/rules/engineering.md`, for every project;
- one **stack profile** per stack, in the craft plugin at `plugins/craft/skills/rules/profiles/<stack>.md`: `python-fastapi`, `nextjs`, `nestjs`, `swift-ios`, and `kotlin-android`;
- the **project rules**, in the project's repo at `docs/engineering.md`: the project's own choices, each linked to the ADR, the `CLAUDE.md` line, or the code behind it, or, for a rule from a lesson, the PR it came from.

The project rules win over the profile, and the profile wins over the shared rules. The `Stacks` key in `.claude/craft.md` names the profile of each path of the repo, so a repo with two stacks works now, and a project with more than one repo fits later.

`craft:plan`, `craft:build`, and `craft:review` each read all three layers explicitly, before they write or judge anything. The plan raises a conflict between a ticket and a rule as a question in its one question message, build follows the rules before it writes code, and review checks the code against the same text. No rule is hidden until the review.

A rule earns its place only when it is a choice between valid options that the model cannot guess, or something that agents get wrong although they know better. Well-known practice is named in one line, not restated. The main reader of the code is the next agent.

We chose profiles in the plugin and project choices in the repo (Theo, 2026-11-26, brief "Technical code review"). One fix to a profile reaches every project at the next release, and the audit, which proposes fixes to craft only, can propose profile fixes. We rejected a template copied into each repo at setup, because a lesson from one project never reaches the others and the copies drift apart. We rejected rules written from scratch for each repo, because nothing is reused. We do not use `.claude/rules/`: project threads start Claude Code without repo settings, so the rules would not load by themselves.
