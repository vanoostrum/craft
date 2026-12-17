# Questions and domain docs

How craft asks the owner the right questions, and how a step keeps `GLOSSARY.md` and `docs/adr/`.

## Question bar

Ask the owner only when you have low confidence that the owner takes your recommendation, when the decision has major consequences, or when it is of high importance about what the user sees or experiences. Ask each question with its options and your recommended answer. The plan asks all questions of its tickets in one message.

## Rule conflicts

Ask about each conflict between a ticket and an engineering rule, whatever your confidence. Name the rule by its file and bold name, and give three options.

1. The ticket follows the rule, and the ticket changes.
2. The ticket takes an exception: an `answer` entry for the ticket, whose decision starts with `(exception: <rule name>)`, and the build review accepts the break.
3. The rule changes. A project rule changes in `docs/engineering.md`, in the plan PR, or for the **Ad hoc route** in the ticket's own PR, with a criterion that asks for it. A shared or profile rule gets a rule change ticket, as **Rule change ticket** in `craft:rules` says, and the ticket takes an exception until that ticket is released.

## Agent and default decisions

Do not ask about a technical choice that follows the code, the ADRs, or common practice, about the handling of a clear error case, or about the test seam. Decide it, and mark it `(agent)`. When you are highly confident that the owner accepts your answer on behavior, UX, or architecture, take it, and mark it `(default)`. The plan lists both under **Decisions**, so the owner can overrule them at the gate.

## Glossary

Add a term to `GLOSSARY.md` only when it is specific to the project. Write one row in the file's format, or in a `| Term | Meaning |` table for a new file. The meaning says what the term is, in one or two sentences, with no implementation details. Name the other words for it that the project avoids.

## ADRs

Write an ADR only when all three hold: the decision is hard to reverse, it would surprise a reader without context, and it came from a real trade-off. Write it to `docs/adr/<nnnn>-<slug>.md`, one number above the highest. It has a `# <short title>` and one paragraph: the context, the decision, and why. Add the rejected options only when they are worth remembering. When a later decision changes an ADR, add a first line `Superseded by <ADR or ticket>: <what changed>`, or `Narrowed by` for a partial change.

## Who writes

The plan writes the terms, ADRs, and project rule changes that several tickets share, in the plan PR. A build writes the terms and ADRs that only its own ticket needs, in its own PR. The **Ad hoc route** of `craft:plan` has no plan PR, so its ticket's build writes them in its own PR.
