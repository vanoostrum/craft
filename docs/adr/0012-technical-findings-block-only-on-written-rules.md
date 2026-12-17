# Technical findings block only on written rules

Changed by `docs/adr/0020`: the build review writes each `lens` and `pre-existing` finding to the Findings log, and writes a rule candidate with the label `rule candidate` in place of `lesson`. It posts only its blocking findings. No lesson becomes a proposed rule at the merge gate, and no `pre-existing` finding becomes a cleanup ticket.

Changed by CRAFT-343: the spec review is gone (CRAFT-325 "Plan short tickets with one question message"). The functional part checks the ticket's acceptance criteria and its Decision log entries.

The build review has two parts. The **functional** part checks that the PR does what the spec says. The **technical** part checks the code against the engineering rules (`docs/adr/0011`). One fresh reviewer writes both parts, so it reads the files once.

Each finding of the build review keeps one of the two severities, blocking or non-blocking, and also gets one label:

- `spec`: a functional finding. Blocking or non-blocking, as the blocking list in `findings.md` says, such as an unmet criterion (blocking) or wording (non-blocking).
- `rule`: a written rule is broken, the PR pushes a metric of a function or file that it touches over its threshold, or the PR adds a new duplicate of existing code. The finding names the rule. Blocking.
- `lens`: a judgement call, named by a smell or a principle. Non-blocking.
- `lesson`: a rule candidate, marked `project`, `stack`, or `shared`. It comes from a blocking technical finding, from technical owner feedback at the merge gate, or from a `lens` finding that the owner turns into feedback for the second time for the same kind of problem. The owner approves its wording at the merge gate before it is written.
- `pre-existing`: a bug or security issue in code that the PR did not change or reach. Non-blocking. The build review files it as a cleanup ticket, so it is not the PR's fault and is not lost.

Tools measure complexity, CRAP, duplication, and file length in each project's verify skill and CI, as a metric report that compares the base and the head of the PR. The report adds no required check. The reviewer judges the change: a PR must not push a function or a file that it touches over a threshold. Excess that the PR did not cause is for the codebase review.

The spec review and the plan review keep their form, with no parts and no labels.

We chose to block only on written rules (Theo, 2026-11-26, brief "Technical code review"). Rules grow from the owner's decisions, not from the reviewer's taste. We rejected blocking on every technical finding, because judgement calls vary between runs and add rounds. We rejected a technical part that never blocks, because that is the review of today, and the drift goes on. We rejected a severity scale such as major, minor, and nit: the labels say what kind of finding it is, and blocking says what it does to the review.
