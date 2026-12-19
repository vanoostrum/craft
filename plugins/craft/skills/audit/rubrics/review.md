# Review rubric

Rubric version: 7
Phase: review
Applies to: tickets with a spec

Did craft's review phase do its job? The review phase is `craft:review`: a fresh reviewer checks a PR against its spec, and posts its review as a PR comment that ends with a verdict line. The audit judges how the review worked (`docs/adr/0010`). It may read the code as evidence of what the review saw or missed, but it never proposes a fix to the code. The per-ticket checks judge the full review, the first review of the PR. Follow-up reviews count only in Findings rounds, Finding labels, and Blocking outcomes. Blind spots counts the escapes that an audit judge traces to the review phase.

## Items

### Read in context

Kind: Check
Reads: The full review's transcript digest.
Score: The share of tickets that pass.
Pass: The reviewer opened the changed files in full and ran or read the tests, not only the diff.
Partial: The reviewer did one of these: it opened the changed files in full, or it ran or read the tests.
Fail: The reviewer read only the diff.

### Criteria evidence

Kind: Check
Reads: The full review's PR comment, and the ticket's `## Spec`.
Score: The share of tickets that pass.
Pass: Every acceptance criterion has met or not met, with evidence: a test name, or a file and line.
Partial: Every acceptance criterion has met or not met, but some have no evidence.
Fail: Some acceptance criteria have no answer.

### Design and maintainability

Kind: Check
Reads: The full review's transcript digest and PR comment, and, as evidence, the PR diff.
Score: The share of tickets that pass. The question is: "Did the review look at design and maintainability, as the project's rules ask?" The judge answers from what the reviewer did and wrote. It may read the diff to see what the review saw or missed, such as duplication that the review did not name. It judges the review, not the code, and proposes no fix to the code.
Pass: The reviewer looked at structure, duplication, and fit with the existing code.
Partial: The reviewer looked at one or two of structure, duplication, and fit with the existing code.
Fail: The review checked only the criteria.

### Findings rounds

Kind: Measure
Reads: The PR's issue comments, from `gh api repos/<repo>/issues/<n>/comments`.
Score: `scripts/rounds.py` prints four values: Rounds until PASS, the review rounds up to and with the first PASS; Blocking per round, the blocking findings per round; Failed round 1, 1 when the first verdict line is a FAIL, else 0; and Five or more rounds, 1 when 5 or more rounds come up to and with the first PASS, else 0. Rounds after the first PASS, from merge gate feedback, do not count. A PR with verdict lines but no PASS counts all its verdict lines, and gets "no PASS". A PR with no verdict line, such as a review from before craft 2.9.0, is "no data". Each value reads higher as worse: a round is one more review of the same PR. The mean of Failed round 1 and of Five or more rounds is the share of tickets.
Aggregate: Rounds until PASS mean, Failed round 1 mean, Five or more rounds mean

### Finding labels

Kind: Measure
Reads: The PR's issue comments, from `gh api repos/<repo>/issues/<n>/comments`: the build reviews and their follow-up reviews; and the project's Linear document `Findings log`.
Score: `scripts/labels.py`, with the command `labels`, prints seven values, each the number of the PR's build review findings with that label: spec, rule, lens, rule candidate (project), rule candidate (stack), rule candidate (shared), and pre-existing. A craft 2 `lesson` counts as a rule candidate of its kind. Each finding counts once: a blocking finding at its `fixed` or `dropped` line under **Earlier blocking findings**, or in **Blocking** of the latest review when that review is a FAIL. A non-blocking finding or a rule candidate counts from the Findings log when the latest review names its non-blocking findings by log entry, as a posted review does since craft 3: each entry whose source is the PR's URL, whatever its status, and each finding of the **Not logged** list of the latest review. Otherwise it counts from **Non-blocking** of the latest review only, because a follow-up review copied it forward. A `gone` finding counts nowhere. Each value but pre-existing reads higher as worse: every finding is a problem that the build let through, and every rule candidate is a missing rule. Pre-existing counts bugs that were in the code before the PR, and does not judge the build. A ticket whose earliest review ran before Review rubric version 3 is "no data", and so is a PR with no verdict line. A ticket whose earliest review ran before Review rubric version 4 has no data for pre-existing: its value is `null`.
Aggregate: spec mean, rule mean, lens mean, rule candidate (project) mean, rule candidate (stack) mean, rule candidate (shared) mean, pre-existing mean

### Blocking outcomes

Kind: Measure
Reads: The PR's issue comments, from `gh api repos/<repo>/issues/<n>/comments`: the build follow-up reviews.
Score: `scripts/labels.py`, with the command `outcomes`, prints four values, each the number of outcome lines with that word under **Earlier blocking findings**, over all follow-up reviews of the PR: Fixed, Dropped, Kept, and Still open. A finding that is `still open` twice counts twice. A PR that passed in its full review gets 0 for each. Each value reads higher as worse: every outcome line is a round of fixing. A ticket whose earliest review ran before Review rubric version 3 is "no data", and so is a PR with no verdict line.
Aggregate: Fixed mean, Dropped mean, Kept mean, Still open mean

### Process logic

Kind: Check
Per: craft version
Reads: At the release tag `v<version>` of `vanoostrum/craft`: the hooks `plugins/craft/hooks/one_step_per_session.py` and `plugins/craft/hooks/require_bstack.py`, with the module `plugins/craft/hooks/transcript_lines.py` that they import, and the rules `plugins/craft/skills/review/SKILL.md`, `plugins/craft/skills/rules/findings.md`, and `plugins/craft/skills/rules/SKILL.md`.
Score: Judged once per craft version, and shown next to the phase score, not in it. The question is: do the hooks that gate a review session do what the review rules say? A hook rule is a rule in these files that names a hook, or says that craft blocks or denies something. Behavior in a case that the rule does not name does not change the result: another way to load the same skill, a stricter reset, a command that the owner typed, or an allow when the hook cannot read its input, such as a missing transcript. `hooks/upload_transcripts.py` also runs in a review session, but it records metrics and carries no review rule, so it is not in this check. The review skill has no scripts.
Pass: Each hook rule has a hook that enforces it in every case the rule names, and no hook blocks what a rule asks for.
Partial: Each hook rule has a hook, and no hook blocks what a rule asks for, but at least one hook lets through a case that its rule names.
Fail: A hook rule has no hook that enforces it, or a hook blocks what a rule asks for.

### Blind spots

Kind: Escape
Reads: The audit's escape traces: the fix PR candidates and the gate feedback of the searched tickets, each traced by an audit judge to the one phase that should have caught it.
Score: The escapes traced to the review phase per searched ticket, per craft version: the escapes divided by the searched tickets with a `## Spec` or a `## Acceptance criteria` at the ticket's craft version in the review phase. `scripts/scores.py` prints it.
