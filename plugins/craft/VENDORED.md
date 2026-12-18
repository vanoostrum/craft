# Vendored skills

The pstack skills are not vendored: the craft marketplace in `.claude-plugin/marketplace.json` lists the whole pstack plugin from [michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude), pinned to the tag in its `ref`. Its skills carry the `pstack:` prefix. To update it, change the `ref` in `.claude-plugin/marketplace.json`. The `craft:bstack` skill limits pstack's subagent fan-out.

## Adapted ideas

These craft skills are not copies, but they take ideas from other repositories:

| Skill | Ideas from | Commit | License |
|---|---|---|---|
| `brainstorm` | [obra/superpowers](https://github.com/obra/superpowers), `skills/brainstorming/`: open questions first, playback, directions, the builder check | `22f0b463e7a5e579904dd6211a520321035526f7` | MIT, Copyright (c) 2025 Jesse Vincent |
| `plan`, `review` | [obra/superpowers](https://github.com/obra/superpowers), `skills/writing-plans/`: task right-sizing, interfaces between tasks, verbatim constraints, review focus | `22f0b463e7a5e579904dd6211a520321035526f7` | MIT, Copyright (c) 2025 Jesse Vincent |
