# Reviewer set

The reviewer set scores the build review, `craft:review`, before each release that changes the reviewer (`docs/adr/0015`). An escape case holds a synthetic PR with a bug that the review must block. A clean case holds a synthetic PR that meets its spec, which the review must pass with 0 blocking findings.

Each case is a folder here, with `prompt.md` and `graders/*.md`. The set has no cases yet: each case comes from a reviewer case ticket.

The case format, the watched paths, how to run a case, and the case table are in [**Reviewer cases** of the `verify` skill](../../../.claude/skills/verify/SKILL.md#reviewer-cases).
