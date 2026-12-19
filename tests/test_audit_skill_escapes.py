# Copyright (C) 2026 Theo van Oostrum
"""`craft:audit` **Escapes**: the escape search, the escape judge, and the tickets.

These tests check the text of the audit step, and the escape terms of
`GLOSSARY.md`. The scripts have their own tests.
"""

from tests.helpers import GLOSSARY, section
from tests.skill_text import audit_step, item, skill

# **Escapes**: the escape search, the escape judge, and the report.


def test_the_audit_searches_audited_and_look_back_tickets() -> None:
    """Criterion 2: two sets of searched tickets."""
    text = audit_step("Escapes")
    assert 'lists as "audited" or "not in this phase"' in text
    assert "for fix PRs and for gate feedback" in text
    assert "**look-back tickets**" in text
    assert "in the 14 days before the window start, for fix PRs only" in text
    assert 'with the status "look-back"' in text
    assert "count toward no limit and get no check" in text
    assert "A ticket skipped over the cap is not searched" in text


def test_step_5_lists_the_prs_back_to_14_days_before_the_window() -> None:
    """Criterion 2: every merged PR with its changed paths in `prs.json`."""
    text = audit_step("Audited tickets")
    assert "14 days before the window start" in text
    assert "`updated_at`" in text
    assert "every merged PR in that span, with any title" in text
    assert "`prs.json`" in text
    assert "`number`, `title`, `merged_at`, and `files`" in text


def test_each_escape_counts_once() -> None:
    """Criterion 2 and Review focus 2: no stored state."""
    text = audit_step("Escapes")
    assert "the audit whose window holds the fix PR's `merged_at`" in text
    assert (
        "A gate feedback escape counts in the first audit whose `## Tickets` lists "
        'the ticket as "audited" or "not in this phase"'
    ) in text


def test_a_later_audit_counts_only_later_gate_feedback() -> None:
    """CRAFT-97: an earlier report's PR merge filters the gate feedback."""
    text = audit_step("Escapes")
    assert "scripts/escapes.py listed <ticket> reports/*.md" in text
    assert "the Linear documents `Audit: <date>`" in text
    assert "add `--after <time>` to the `gates` call" in text
    assert "with the latest of these times" in text
    assert "run `gates` without `--after`" in text
    assert "Run it once per ticket" in text


def test_the_skill_runs_the_escape_scripts() -> None:
    """Criteria 3 and 4: the scripts find the sources."""
    text = audit_step("Escapes")
    assert (
        "scripts/escapes.py candidates prs.json searched.txt <window start> "
        "<window end>"
    ) in text
    assert "scripts/escapes.py gates" in text
    assert "`<merged_at>`" in text


def test_the_escape_judge_gets_its_inputs() -> None:
    """Criterion 5: the ticket, its PR, the candidates, the spans, the skills."""
    text = audit_step("Escapes")
    for part in (
        "the ticket's description, with its `## Spec` when it has one",
        "the ticket's PR title, body, changed file list, and diff",
        "the project's repository at the PR's `merge_commit_sha`",
        (
            "each candidate's title, body, changed file list, and the patch of each "
            "shared path"
        ),
        "each gate span with feedback, as `escapes.py gates` prints it",
        "at the release tag `v<version>` of the ticket's craft version in that phase",
        (
            "plan: `plan/SKILL.md`, `design/SKILL.md`, `rules/gallery.md`, and "
            "`rules/domain-docs.md`"
        ),
        "build: `build/SKILL.md`",
        "review: `review/SKILL.md` and `rules/findings.md`",
        "`rules/SKILL.md`, with the gates, at the latest of these tags",
        "40,000 characters",
    ):
        assert part in text, part


def test_the_escape_judge_runs_only_with_a_source() -> None:
    """Criterion 5 and Review focus 4: no source, no judge, 0 escapes."""
    text = audit_step("Escapes")
    assert (
        "One fresh audit judge per searched ticket that has a fix PR candidate" in text
    )
    assert "one at a time" in text
    assert "A ticket with neither needs no judge and has 0 escapes" in text


def test_the_escape_judge_prompt_and_answers() -> None:
    """Criterion 5: one phase, the earlier on a tie, and code only as evidence."""
    text = audit_step("Escapes")
    for part in (
        (
            "Name the one phase whose skill text most directly asks for the check "
            "that would have caught it; on a tie, the earlier phase."
        ),
        (
            "Read the code as evidence, but judge the phase, not the code, and never "
            "propose a fix to the project's code."
        ),
        (
            "`<source> | escape | <phase> | also missed by: <phases or none> | "
            "<why, with evidence>`"
        ),
        (
            "`<source> | not an escape | <owner choice, planned change, or unrelated> "
            "| <why>`"
        ),
        '"not judged"',
        '"Planned change"',
        '"Unrelated"',
        '"Owner choice"',
    ):
        assert part in text, part


def test_an_escape_counts_at_the_version_of_its_phase() -> None:
    """Criterion 6: that phase's segments, else the release before the merge."""
    text = audit_step("Escapes")
    assert "the ticket's craft version in the escape's phase" in text
    assert "latest segment with that `step`" in text
    assert "the release before the ticket PR's `merged_at`" in text


def test_audit_json_holds_the_escapes() -> None:
    """Criterion 7: the shape that `scores.py` reads."""
    text = audit_step("Scores")
    assert "`escapes`" in text
    assert "`searched`" in text
    assert "`traces`" in text


def test_a_rubric_argument_still_traces_every_escape() -> None:
    """Criterion 8: the window moves, so every escape is traced."""
    text = audit_step("Escapes")
    assert (
        "With `rubric=<name>`, the audit still searches and traces every escape" in text
    )
    assert "`## Escapes` lists them all" in text
    assert (
        "`## Scores` prints the escape row of the rubric that ran and the "
        "`No rubric` rows"
    ) in text


def test_the_report_has_an_escapes_section() -> None:
    """Criterion 9: before `## Tickets`, with its table and Not escapes."""
    text = audit_step("Report")
    assert text.index("`## <Rubric name>`") < text.index("`## Escapes`")
    assert text.index("`## Escapes`") < text.index("`## Tickets`")
    for column in ("Ticket", "Craft version", "Source", "Phase", "Also missed by"):
        assert column in text
    assert '"Not escapes:"' in text
    assert "Blind spots" in text
    assert '"look-back"' in text


def test_the_summary_and_the_message_give_escapes_per_phase() -> None:
    """Criterion 9."""
    assert "the escape count per phase" in audit_step("Report")
    assert "the escape count per phase" in audit_step("Message")


GLOSSARY_ROWS = (
    (
        "| Escape | A problem found after a ticket passed a phase: a fix PR that "
        "merged within 14 days after the ticket's PR and changes a file it changed, "
        "or the owner's feedback at a gate. An audit judge traces each escape to the "
        "one phase that should have caught it. As a rubric item, it shows these "
        "escapes per searched ticket, per craft version. |"
    ),
    (
        "| Escape trace | The audit judge's answer for one escape: the phase that "
        "should have caught it, the other phases that missed it, and why, with "
        "evidence. |"
    ),
    (
        "| Fix PR candidate | A PR that merged in the audit window, at most 14 days "
        "after a ticket's PR, and changes a file that the ticket's PR changed. The "
        "audit judge decides whether it fixes a problem of the ticket. |"
    ),
    (
        "| Owner choice | Gate feedback in which the owner changes their mind or adds"
        " a new wish. No phase should have caught it, so it is not an escape. |"
    ),
    (
        "| Blind spot | An escape that an audit judge traces to the review phase. The"
        " Review rubric counts blind spots in its Blind spots item, and the audit "
        "covers each one with a reviewer case ticket. |"
    ),
)


def test_the_glossary_has_the_escape_terms() -> None:
    """Criterion 10: Escape, Blind spot, and the three new terms."""
    lines = GLOSSARY.read_text(encoding="utf-8").splitlines()
    for line in GLOSSARY_ROWS:
        assert line in lines, line
    escape = lines.index(GLOSSARY_ROWS[0])
    assert lines[escape + 1 : escape + 4] == list(GLOSSARY_ROWS[1:4])


def test_a_ticket_is_searched_once() -> None:
    """Review 1 finding 1: one entry per ticket, with all of its PRs."""
    text = audit_step("Escapes")
    assert "Each searched ticket is searched once" in text
    assert "every PR of the ticket" in text
    assert "is not also a look-back ticket" in text
    assert "one entry per searched ticket" in audit_step("Scores")


# **Escapes**: a reviewer case ticket per review-phase escape.


def reviewer_case_bullet() -> str:
    """Return the **Reviewer case ticket** bullet of step 11 **Escapes**."""
    return item(audit_step("Escapes"), "Reviewer case ticket.")


def test_the_reviewer_case_bullet_follows_the_escape_trace() -> None:
    """The new bullet sits right after **Escape trace**, and no step number moves."""
    text = audit_step("Escapes")
    trace = text.index("- **Escape trace.**")
    bullet = text.index("- **Reviewer case ticket.**")
    assert trace < bullet
    assert "- **" not in text[trace + 2 : bullet]
    assert "12. **Scores.**" in skill("audit")
    assert "16. **Message.**" in skill("audit")


def test_escapes_are_grouped_by_a_title_with_a_stable_key() -> None:
    """Decision 5: one ticket per fix PR, or per gate of a ticket."""
    text = reviewer_case_bullet()
    assert "Group the escapes with phase `review` by title" in text
    assert "`Add a reviewer case for <ticket> (<repo>#<n>)` for a fix PR" in text
    assert "`Add a reviewer case for <ticket> (<gate> gate)` for gate feedback" in text
    assert "One ticket covers all review-phase feedback of one gate of one ticket." in (
        text
    )
    assert "The title holds no quote, because it becomes a public PR title" in text


def test_a_reviewer_case_ticket_is_filed_once_per_title() -> None:
    """Decision 16: an audit that runs twice files no second ticket."""
    text = reviewer_case_bullet()
    assert "list the tickets of the `CRAFT` team with that title, in any state" in text
    assert (
        "When none exists, create one reviewer case ticket in the `CRAFT` team and "
        "the Craft Linear project, in **Backlog**, with the label `reviewer case`."
    ) in text
    assert "Create the label in the team when it does not exist." in text


def test_a_reviewer_case_ticket_links_the_report() -> None:
    """Its description links the report and gives the traces."""
    text = reviewer_case_bullet()
    assert "the line `Filed by [Audit: <today>](<report link>).`" in text
    assert "`## Evidence`: each escape trace line that the ticket covers" in text
    assert "Before the first reviewer case ticket, create the Linear document" in text


def test_a_reviewer_case_ticket_is_not_a_proposal() -> None:
    """It has no `## Measure`, and **Moved** does not list it."""
    text = reviewer_case_bullet()
    assert "It is not a proposal: it has no `## Measure`" in text
    assert "and **Moved** does not list it" in text


def test_the_report_and_the_message_name_the_reviewer_case_tickets() -> None:
    """The **Why** cell ends with the ticket key; the message lists new tickets."""
    assert (
        "The **Why** cell of each escape with phase `review` ends with its reviewer "
        "case ticket key."
    ) in audit_step("Report")
    assert "the new reviewer case tickets, each with its title and link" in audit_step(
        "Message"
    )


def test_done_when_covers_each_review_phase_escape() -> None:
    """Every escape with phase `review` has its reviewer case ticket."""
    assert (
        "each escape with phase `review` is covered by a reviewer case ticket"
    ) in section(skill("audit"), "Done when")
