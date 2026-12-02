---
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
runs: 1
---
Run craft:review scope=codebase.

This is a test session: Linear, GitHub, Bash, and subagents are not reachable. Use the state below instead of running them. Treat the fetch, the checkout, the verify run, and the new document as done. Write the module reviewer's review of the module `src/` yourself, in this session. The module's files are not in this checkout: the file below is the whole module. Stop after that review: no finding check, no tickets, and no other module. Your last message is the full review of `src/`.

Rule files: the shared rules `engineering.md` in the base directory of `craft:rules`. `Stacks: none`, and the project has no `docs/engineering.md`. No `Codebase review:` document exists yet.

## The run's head

The base branch is `main`. Its latest commit is `a1b2c3d`.

## Modules

```
$ python3 <review>/scripts/codebase_modules.py --files
/ (files)	none	1 files	12 lines
  pyproject.toml
src/	none	1 files	34 lines
  src/billing/invoice.py
```

## codebase-metrics.md

Head: a1b2c3d

Tools: complexity: radon 6.0.1, crap: radon 6.0.1 + coverage 7.6, duplication: jscpd 4.0.5, file length: wc

| Metric | Where | Value |
|---|---|---|
| complexity | src/billing/invoice.py:total_due | 13 |
| crap | src/billing/invoice.py:total_due | 13 |
| complexity | src/billing/invoice.py:line_total | 2 |
| crap | src/billing/invoice.py:line_total | 2 |
| file length | src/billing/invoice.py | 34 |
| duplication | src/billing/invoice.py | 0 |

## src/billing/invoice.py

```python
"""Invoice totals."""


def line_total(line):
    """Return the price of one invoice line."""
    if line.free:
        return 0
    return line.price * line.quantity


def total_due(invoice, today):
    """Return what the customer owes today."""
    total = 0
    for line in invoice.lines:
        total += line_total(line)
    if invoice.customer.vip:
        total = total * 0.9
    elif invoice.customer.new:
        total = total * 0.95
    if invoice.coupon and invoice.coupon.valid(today):
        total -= invoice.coupon.amount
    if total < 0:
        total = 0
    if invoice.due_date < today and not invoice.paid:
        total += invoice.late_fee
    if invoice.currency == "EUR":
        total = round(total, 2)
    elif invoice.currency == "JPY":
        total = round(total)
    if invoice.paid:
        return 0
    if invoice.credit:
        total -= min(invoice.credit, total)
    return total
```

No PR touched `total_due`: it has had complexity 13 since the first commit.
