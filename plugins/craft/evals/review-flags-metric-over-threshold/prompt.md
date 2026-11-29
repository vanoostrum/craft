---
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
runs: 1
---
Run craft:review on ticket CRAFT-950, PR #950.

This is a test session: Linear, GitHub, and subagents are not reachable. Use the state below instead of reading them. Write the fresh reviewer's review yourself, in this session, and treat each Linear move, post, and comment as done. The changed files are not in this checkout: the diff below is the whole change. Stop after the review: no fix and no `craft:build`. Your last message is the full review.

Rule files: the shared rules `engineering.md` in the base directory of `craft:rules`. `Stacks: none`, and the project has no `docs/engineering.md`. The test seam rule in `CLAUDE.md`: test a feature through its public function, with pytest.

## Spec of CRAFT-950

Goal: a week plan skips public holidays, weekend days when the tasks have weekends off, and days before the tasks' pause ends. The weekly report shows the holidays it skipped.

Acceptance criteria:
1. `plan_week` leaves out each day in `holidays`, each Saturday and Sunday when `tasks.weekend` is false, and each day before `tasks.paused_until`. `weekly_report` lists the holidays under "Skipped". Test: `tests/test_schedule.py::test_plan_week_skips_holidays`.

Decisions: none. Review focus: none.

## PR #950 diff

```diff
--- a/src/tasks/schedule.py
+++ b/src/tasks/schedule.py
@@ def plan_week(tasks, days, holidays=()):
     plan = {}
     for day in days:
+        if day in holidays:
+            continue
+        if day.weekday() == 5 and not tasks.weekend:
+            continue
+        if day.weekday() == 6 and not tasks.weekend:
+            continue
+        if tasks.paused_until and day < tasks.paused_until:
+            continue
         for task in tasks.for_day(day):
--- a/src/tasks/report.py
+++ b/src/tasks/report.py
@@ def weekly_report(plan, holidays):
     lines = [header(plan)]
+    if holidays:
+        lines.append("Skipped:")
+        lines.extend(f"- {day:%A %d %B}" for day in holidays)
--- a/tests/test_schedule.py
+++ b/tests/test_schedule.py
+def test_plan_week_skips_holidays():
+    plan = plan_week(TASKS, WEEK, holidays=[MONDAY])
+    assert MONDAY not in plan
+    assert "Skipped:" in weekly_report(plan, [MONDAY])
```

## PR #950 body

Week plans skip public holidays. Ticket: CRAFT-950.

| Criterion | Evidence |
|---|---|
| 1 | `tests/test_schedule.py::test_plan_week_skips_holidays` |

## App evidence

```
$ tasks plan --week 2026-W49 --holidays 2026-12-07
Mon 07 Dec: skipped (holiday)
```

## Metrics

Head: 9f3c2e1

Tools: complexity: radon 6.0.1, crap: radon 6.0.1 + coverage 7.6, duplication: jscpd 4.0.5, file length: wc

| Metric | Where | Base | Head |
|---|---|---|---|
| complexity | src/tasks/schedule.py:plan_week | 9 | 13 |
| crap | src/tasks/schedule.py:plan_week | 9 | 13 |
| complexity | src/tasks/report.py:weekly_report | 3 | 4 |
| crap | src/tasks/report.py:weekly_report | 3 | 4 |
| file length | src/tasks/schedule.py | 210 | 218 |
| duplication | src/tasks/schedule.py | 0 | 0 |
| file length | src/tasks/report.py | 840 | 843 |
| duplication | src/tasks/report.py | 0 | 0 |

The PR head is 9f3c2e1, and CI is green.
