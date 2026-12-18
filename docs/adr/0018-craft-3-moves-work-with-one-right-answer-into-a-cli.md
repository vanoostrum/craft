# Craft 3 moves work with one right answer into a CLI

Changed by CRAFT-332: tests check what the `craft` CLI, the hooks, and the scripts do. No test reads skill wording, apart from the audit's tests and the guards that `tests/wording_guard.py` exempts, and a test fails when one does.

Craft 2 holds about 47,000 words of skill text, and nearly all of its 1,380 tests check that a skill holds a certain sentence. Text that tells an agent how to move a ticket, name a branch, count retries, or decide a merge has one right answer, so a machine can do it and a test can check it. Craft 3 moves that work into a `craft` CLI, and keeps skill text for judgement only.

The CLI is Python 3.12 with the standard library only, in `plugins/craft/cli/`. A skill runs it as `python3 <craft>/cli/craft.py <command>`, where `<craft>` is the plugin root, two folders above the skill's base directory. It talks to Linear over its GraphQL API, as `linear_team.py` does, and to GitHub with `gh api` and REST only. Its tests run it as a subprocess against a fake Linear server and a fake `gh`, and check what it prints and sends.

We rejected a Node CLI, because craft's checks, scripts, and hooks are Python with uv, and a second toolchain costs more than it gives. We rejected third-party packages, because a project thread runs the account plugin with no install step. We rejected a CLI in its own repository, because the plugin and the CLI must release together, in one tag.
