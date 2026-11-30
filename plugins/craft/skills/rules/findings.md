# Review findings

These rules hold for every fresh review in craft: the build review in `craft:review`, the spec review in `spec-review.md` in ticket scope and in plan scope, and the plan review in `craft:plan`. Every fix step follows **Ripple check** below. **Build review** below holds for the build review only. The brief checks in `craft:brainstorm` and `craft:setup` do not use these rules.

A finding is one problem that a review reports. It is blocking or non-blocking.

## Full review

The first review of a spec, a plan, or a PR is a full review.

- Make one complete pass. Check each acceptance criterion, each line under **Review focus**, each row of the **Paths** table, each row of the **Places** table, and each changed file or spec section. Do not stop at the first problem.
- Report all findings at once, in one review. A problem that you see now and hold back costs the ticket a round.
- Search the repo for what the spec, the plan, or the PR adds or changes. For each rule, term, format, or value, search the glossary, the ADRs, the skills, the code, the tests, the docs, the ticket text, and the other specs. Search without case, and for each way the text can say it. List the places you checked.
- For each finding, check the same pattern in the sibling steps or files that do the same job, and name each place in the same finding.
- List what you checked: each criterion, each Review focus line, each Paths row, and each Places row, and for a PR each changed file, with the result of each one, and the places of the repo search. For a PR in `craft:review`, list each changed file with whether you read it in full. The owner and the follow-up reviewer then see that the pass was complete.

## Blocking and non-blocking findings

**Blocking**
- an acceptance criterion that is not met or cannot be tested;
- a line under **Review focus** without a test;
- a bug that a user or a later step hits on a normal path;
- a contradiction between two specs, or between two places in the text;
- a name that a later ticket consumes that is missing or different;
- a security issue;
- a change outside the scope;
- in the build review only, a broken engineering rule, unless the spec has an exception for it: a `rule` finding;
- in the build review only, a new duplicate of existing code: a `rule` finding;
- in the build review only, a crossing in the metric report, as **Metric report** in `craft:rules` defines it, unless the spec has an exception for its rule: a `rule` finding;
- missing or wrong app evidence;
- for a `ui` ticket, a platform without screenshots, or a difference from the gallery;
- a change to `design/` that is not a polish fix asked at the merge gate.

**Non-blocking**

Report a non-blocking finding only when a builder, a user, or a later step would plausibly get it wrong:
- an edge case that no criterion and no Review focus line names, and that a user or a later step could plausibly hit;
- wording that a builder could plausibly read in two ways;
- a test that would let a plausible bug pass.

When in doubt, a finding is blocking. Say why.

## Non-blocking tags

In the spec review in ticket scope and in the plan review, each non-blocking finding gets one tag:

- `fix`: the fix adds no decision, such as wording, text elsewhere that the spec's or plan's own decisions make wrong, a detail that its decisions already settle, or a place that the **Places** table misses.
- `ask`: a question for the owner, on behavior, UX, or an architecture choice against `docs/adr/`.
- `decide`: the fix would add a decision that the step does not need to take now, such as an edge case; the finding gives a recommended answer.

The build review and the plan-scope review use no tags.

## Verdict

A review is FAIL only when it has at least one blocking finding. A review with only non-blocking findings, or with no findings at all, is PASS.

List the blocking findings under **Blocking**, then the non-blocking findings under **Non-blocking**, numbered across both lists. For each finding, name the ticket, the file, or the spec lines it concerns. The review ends with the verdict line, which names the counts, such as `PASS — 0 blocking, 2 non-blocking` or `FAIL — 1 blocking, 3 non-blocking`. A step that posts the review as a `🤖 spec review:` comment also puts the verdict line in that comment's first line.

A tagged finding names its tag in backticks after its number, such as `` 4. `decide` — <what and where> — <why> — recommended: <answer> ``.

In a ticket-scope spec review, a non-blocking finding about another ticket's spec or goal goes under **For the replan check**, after **Non-blocking**, with no number. It does not count in the verdict line.

## Build review

The build review in `craft:review` has two parts: a **Functional part** and a **Technical part**. Each finding of the build review has exactly one label. The spec review and the plan review have no parts and no labels: their findings follow the lists above, and a broken engineering rule is no finding there.

- The **Functional part** checks the PR against its spec: the criteria, **Review focus**, the **Paths** rows, the **Places** rows, app evidence, the gallery, scope, and bugs. Its findings have the label `spec`. A **Places** row whose meaning the PR does not carry is a blocking `spec` finding. Other wording with the same meaning is no finding.
- The **Technical part** checks the code against the engineering rules: the rule files, the exceptions in the spec, the search for duplicates, the metric report, and the structure and fit of the change. Its findings have the label `rule`, `lens`, or `lesson`.

### Labels

| Label | What | Severity |
|---|---|---|
| `spec` | A finding against the spec. | Blocking or non-blocking, by the lists in **Blocking and non-blocking findings**. |
| `rule` | A broken written rule, or a new duplicate. | Always blocking. |
| `lens` | A judgement call on the structure and fit of the change. | Always non-blocking. |
| `lesson` | A rule candidate, marked `project`, `stack`, or `shared`. | Always non-blocking. |

A finding that fits two labels takes the first of `rule`, `spec`, `lens`: it is one finding, not two. A `lesson` is always a finding of its own, never the label of a merged finding.

- **`rule`.** A `rule` finding names its rule by file and bold name, such as `engineering.md` **Reuse before you write**, or `docs/engineering.md` **<name>**. A break of a rule that the spec allows with `(exception: <rule name>)` under **Decisions** is no finding, and the Technical part names each exception that it applied. A security issue is a `rule` finding when a written rule names it, such as **No secrets in the code**, and a blocking `spec` finding otherwise. A test that breaks the test seam rule is a `rule` finding. It cites the `## In CLAUDE.md` bullet of `docs/engineering.md` by its bold name when that file exists, and otherwise `CLAUDE.md` and the bold name of the line that holds the rule, such as `CLAUDE.md` **Test seams**.
- **New duplicate.** New code in the PR that does the same job as code already in the repo, or as other new code in the same PR. A copy of code already in the repo is a `rule` finding against **Reuse before you write**. A copy of other new code in the same PR is a `rule` finding against **Clean up what you touch**. Each names both places, with file and line. Code with a similar shape that does a different job is at most a `lens` finding.
- **Metric report.** The Technical part judges the report in the **Metrics** section of the PR body, as **Metric report** in `craft:rules` defines it: each crossing in the metric report is a blocking `rule` finding. It names the metric's rule from `## Metrics` in `engineering.md`, the place, the base and head values, and the threshold from the rule files, such as `` 2. `rule` — `engineering.md` **Keep a function to one read**: `src/cli.py:parse_args` complexity 9 → 13, threshold 10 — <why> ``. The reviewer does not measure: it reads the values from the report, and takes each threshold from the rule files it read, in the layer order. A function or file that is already over at the base gives no metric finding. A function that the diff shows moved with its body unchanged is no crossing. A `duplication` crossing and a new duplicate on the same clone are one finding, against the rule that **New duplicate** names. A crossing whose rule has `(exception: <rule name>)` in the spec is no finding. A missing **Metrics** section, or a `Head:` that is not the PR head, is a blocking `spec` finding. `None` and a `Not measured` line give no finding.
- **`lens`.** A `lens` finding names one smell from Fowler's catalogue, or one principle from a work that `engineering.md` names, such as Shotgun Surgery or Ousterhout's deep modules. A finding without such a name is not reported. No style nitpicks: the linters handle style.
- **`lesson`.** A rule candidate, marked `project`, `stack`, or `shared` by the **Kind rule** in **Watched lens feedback** in `craft:rules`, or by **Widest kind** for a lesson from several entries. Give the proposed rule as a bold name and one sentence. Before you name a stack or shared lesson, search the open tickets of the Craft project for a rule change ticket about the same rule, and reuse its bold name, so the dedupe key matches. A `lesson` has three sources:
  - a blocking `rule` finding, when a more specific rule for this project or stack would have stopped the problem. Write at most one per blocking finding, with the source `from <n>`;
  - technical owner feedback at the merge gate that is not about a `lens` finding. Technical feedback is about the code against the rules or its structure, not about what the spec asks. Feedback on a `spec` finding or on the behavior is no lesson. The follow-up review writes the lesson at once, with the source `from feedback <n>, <fix summary link>`;
  - a `lens` feedback item in a fix summary of the same kind of problem as an older entry in **Watched lens feedback** that counts for this project. An older entry is one with the link of another PR. The same kind of problem means the same smell or principle and the same kind of code, as you judge it. The lesson names every older entry of the same kind that counts for this project, and the entry that this fix added, with the source `from feedback <n>, <fix summary link>` and the PR link of each entry. A `lens` feedback item with no such older entry gives no lesson: its own entry is the first time.

  A `lesson` is not a problem in the PR: the build never fixes it, it does not change the verdict, and the owner decides on it at the merge gate, as a proposed rule. It is the one non-blocking finding that can become a rule.

### Layout

1. `### Functional part`: the criteria table, each **Review focus** line, each **Paths** row, each **Places** row, the app evidence, the gallery, the scope, and bugs.
2. `### Technical part`: the rule files read, the exceptions of the spec that it applied, the duplicate search, the `Metric report:` line with the `Head:` of the report it judged, or `Metric report: none`, and the structure and fit. With no technical findings, it says `No technical findings`.
3. **Blocking**, then **Non-blocking**: one list each for the whole review, numbered across both lists.
4. In a follow-up review, **Gone**: one line for each `gone` finding, with its label, its number and a link to the review that holds it, and the reason. A `gone` finding gets no number in the new review.
5. **Files read**.
6. The verdict line, in the form that **Verdict** gives, such as `FAIL — 2 blocking, 3 non-blocking`.

Each finding is one line: its number, its label in backticks, what and where, then why, such as `` 3. `rule` — `engineering.md` **Reuse before you write**: `src/a.py:12` copies `src/b.py:40` — <why> ``. A `lesson` adds `(project)`, `(stack)`, or `(shared)` after its label, and ends with its source, such as `` 4. `lesson` (project) — **<name>**: <one sentence> — from 3 `` or `` 4. `lesson` (stack) — **<name>**: <one sentence> — from feedback 2, <fix summary link>, <PR URL>, <PR URL> ``.

## Follow-up review

Each later review of the same spec, plan, or PR, in the same scope, is a follow-up review. Its inputs are the previous review and the fix summaries since it. It checks:

- each blocking finding of the previous review, and each item of owner feedback in the fix summaries: fixed or not. Accept `noted` for an item on a `lesson`, with the new wording or the word `dropped`;
- the changed text;
- every place that states a changed rule, name, or value. Search for them yourself, in the spec, the other specs, the skills, the code, the tests, and the docs. The fix summary lists the places that the fix changed, but a place that it missed is what this check is for;
- each item under **New decisions** in the fix summaries, as a full review would check it.

A follow-up review does not review unchanged parts again. A blocking problem that it sees outside that scope still counts.

After owner feedback at a gate, report a new non-blocking finding only when it is about the text or the code that the fix changed, and a builder, a user, or a later step would hit it. Report nothing else that is non-blocking. A blocking problem still counts anywhere. This rule does not touch a `lesson` that you write from owner feedback, or a finding or **For the replan check** item that you copy forward.

A spec or plan follow-up review copies forward each open item of the earlier reviews in the same gate cycle: each `decide` finding with its recommended answer, each `fix` finding left after the round for `fix` findings with the recommended answer "fix", and each item under **For the replan check**. It drops one only when a fix fixed it or removed the text that it is about. The latest review then holds every open item for the gate and for the replan check.

When a fix summary disputes a blocking finding, with a reason, decide. If you accept the reason, drop it and say why. If not, it stays blocking. Name each earlier blocking finding as fixed, dropped, or still open, so a finding is never silently lost. Add `(follow-up review)` to the verdict line.

In a build review, each earlier blocking finding keeps its label when you name it fixed, dropped, or still open, and a new finding gets a label. A build follow-up review also copies each earlier `lens` and `lesson` finding forward with its label, as still open, so the latest review holds all of them for the merge gate and the done report. When the fix removed or changed the code that a copied `lens` finding is about, so that it no longer applies, mark it `gone`, with a reason, in the **Gone** list. A copied `lesson` stays open until the merge gate, also after its source finding is fixed, and keeps its source as written: `from <n>` with a link to the review that holds it, or `from feedback <n>, <fix summary link>` with the PR links of its entries. When a `noted` line gives new wording for it, copy it forward with the owner's wording. When a `noted` line says `dropped`, mark it `gone` with the reason `dropped by the owner`: that is the only `gone` lesson. A build follow-up review also writes the new lessons of the owner feedback in the fix summaries, as the `lesson` bullet in `## Build review` says. A `gone` finding is not counted in the verdict line, and the merge gate and the done report leave it out.

After a re-spec from a plan-scope FAIL, the ticket-scope review of that ticket is a follow-up review. Its previous review is the plan-scope review, and the findings it checks are the plan-scope findings on that ticket and any owner feedback. The next plan-scope review is a follow-up review too.

## Ripple check

Every fix step runs it: a fix after a blocking finding, and a fix after owner feedback at a gate. An item of owner feedback counts as a blocking finding here, and in the follow-up review, except feedback on a `lesson`, which steps 1 and 4 note.

1. Fix each blocking finding and each item of owner feedback. A spec fix and a plan fix also fix each `fix` finding of the review. A build fix never fixes a non-blocking finding on its own: it fixes one only when the owner turns it into feedback. Owner feedback on a `lesson` changes no file: a `lesson` is not code to fix. At the merge gate a `lesson` is a proposed rule, and the feedback gives it new wording or drops it.
2. For each rule, name, or value that the fix changes, search every place that states it: the spec, the other specs, the skills, the code, the tests, and the docs. Search without case, and for each way the text can say it. Change each place in the same fix.
3. In a spec fix or a plan fix, for each new decision that the fix adds, list the new states and edge cases that it creates. In a spec fix, add a **Paths** row or an acceptance criterion for each one, or name it under **Out of scope**. In a plan fix, name each one in the plan document, under **Decisions** or **Out of scope**, or leave it to the grill of the ticket it concerns.
4. Post a fix summary: each blocking finding and each item of owner feedback, as fixed, or as disputed, with a reason, and each item on a `lesson` as `noted`, with the new wording or the word `dropped`; and every place that the fix changed. Number each item of owner feedback from 1, so that a `lesson` can name it as `feedback <n>`. A spec fix posts it on the ticket as `🤖 fix: <one line>`, with the list below it. A build fix or a plan fix posts it as a PR comment. A spec or plan fix summary also has a **New decisions** list.

A gate cycle runs from the first spec or plan text, or from owner feedback at a gate, to the next gate, or to **Ready to build** in one-shot mode. An `ask` finding goes to the owner before the gate, and the answer counts as owner feedback. The first spec or plan review in a gate cycle that passes with `fix` or `ask` findings gets one fix, which covers the `fix` findings and the owner's answers, and one follow-up review. That fix and follow-up review are the round for `fix` findings. After the round, a passing review's `fix` findings go to the gate, with the recommended answer "fix", and a fix of `ask` answers covers the answers only. A fix after a FAIL still fixes the `fix` findings of that review.

The follow-up reviewer reads the fix summary, but searches the changed rules itself.

## At the gate

A plan gate or a spec gate lists, under **Non-blocking findings**, each `decide` finding and each `fix` finding of the latest review, each with its recommended answer. As **Follow-up review** says, the latest review holds the open findings of the whole gate cycle. It says that "approve" keeps the spec or plan as it is, and that a reply with numbers takes those answers as feedback. With none, write `**Non-blocking findings:** none`, or leave the list out.

At the merge gate, the non-blocking findings of the build review go into three lists: **Lens findings**, then **Non-blocking findings** for the `spec` findings, then **Proposed rules** for the `lesson` findings. The owner can turn any lens or non-blocking finding into feedback, which the build fixes. A proposed rule is not code to fix: owner feedback on it changes no file.

Each proposed rule is one line: the lesson's number, its kind, the bold name and its sentence, and what approval does: the rule goes into `docs/engineering.md`, and a stack or shared rule also into a rule change ticket. In a project without `docs/engineering.md`, the line says that approval files a rule change ticket instead. Below the list, the gate says: "approve" merges the PR and does for every proposed rule what its line says; to change the wording or to drop a rule, reply with feedback.

A list with no findings says `**Lens findings:** none`, `**Non-blocking findings:** none`, or `**Proposed rules:** none`, or is left out.

In one-shot mode there is no gate. The non-blocking findings stay in the review comment, and the done report in `craft:next` counts them per ticket and lists each `lens` finding and each `lesson`.
