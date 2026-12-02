# Copyright (C) 2026 Theo van Oostrum
"""Setup describes the environments in a brief, and plan turns it into tickets."""

from tests.skill_text import (
    PROFILE_FILES,
    ROOT,
    SKILLS,
    STACKS,
    item,
    numbered_step,
    section,
    skill,
    table_row,
)

BRIEFS = ("Brief: Dev environment", "Brief: Staging and production")


def setup_file(name: str) -> str:
    """Return the text of a file next to the setup skill."""
    return (SKILLS / "setup" / name).read_text(encoding="utf-8")


def test_setup_has_a_dev_and_a_deploy_mode() -> None:
    """Each mode writes its own brief, and plan takes both."""
    text = skill("setup")
    for brief in BRIEFS:
        assert f"`{brief}`" in text
        assert brief in section(skill("plan"), "Input")
    places = numbered_step(text, "Write the brief.")
    for place in ("Local", "Cloud agents", "CI", "Staging", "Production", "Rollback"):
        assert f"**{place}**" in places


def test_setup_has_a_checklist_for_each_part() -> None:
    """The parts checklist covers the kinds of project the owner builds."""
    parts = setup_file("parts.md")
    for part in ("Web frontend", "Mobile app", "Backend API", "Storage"):
        assert f"\n## {part}\n" in parts
    assert "parts.md" in numbered_step(skill("setup"), "Read what exists.")


def test_setup_prefers_vercel_within_the_hobby_plan() -> None:
    """The owner prefers Vercel, and setup reads the Hobby plan limits live."""
    preferences = setup_file("preferences.md")
    assert "Hobby" in preferences
    assert "https://vercel.com/docs/plans/hobby" in preferences
    assert "Preview protection" in preferences
    assert "preferences.md" in numbered_step(skill("setup"), "The conversation.")


def test_setup_does_not_commit() -> None:
    """Setup has no ticket, so plan writes `.claude/craft.md` in its own PR."""
    assert "does not commit" in skill("setup")
    assert ".claude/craft.md" in numbered_step(skill("plan"), "Commit")


def test_owner_items_reach_the_owner_when_needed() -> None:
    """Owner items are sorted by when they are needed, and each step acts on them."""
    assert "Before the plan" in numbered_step(skill("setup"), "Owner checklist.")
    assert "Before the plan" in section(skill("setup"), "Approval")
    assert "Owner first" in section(skill("plan"), "After approval")
    assert "Owner first" in numbered_step(
        skill("build"), "Check that the ticket is ready."
    )
    assert "Owner after" in skill("merge")


def test_setup_hands_the_brief_to_plan() -> None:
    """After approval, `craft:plan` runs with the environment brief in a new session."""
    after = section(skill("setup"), "After approval")
    assert "craft:plan" in after
    assert "new session" in after


def test_brainstorm_starts_setup_for_a_new_project() -> None:
    """A new project describes its dev environment before the product is planned."""
    text = skill("brainstorm")
    assert "craft:setup dev" in section(text, "After approval")
    assert "craft:setup dev" in section(text, "Done when")


def test_plan_starts_an_environment_plan_with_a_skeleton() -> None:
    """Environment tickets serve the developer, and a skeleton ticket comes first."""
    text = skill("plan")
    tickets = numbered_step(text, "Slice the work")
    assert "agents that build the project" in tickets
    for skeleton in ("walking skeleton", "deploy skeleton"):
        assert skeleton in tickets
        assert skeleton in numbered_step(text, "Review in a fresh agent.")


def test_the_walking_skeleton_proves_its_own_values() -> None:
    """The ticket that fills a `none yet` value uses it for its own checks."""
    rules = skill("rules")
    assert "`none yet`" in rules
    assert "its own branch" in rules
    assert "its own branch" in numbered_step(skill("merge"), "Check CI.")


def test_merging_the_walking_skeleton_plans_the_product() -> None:
    """The product brief gets its plan once the dev environment works."""
    merge = numbered_step(skill("merge"), "Next.")
    assert "walking skeleton" in merge
    assert "Product brief" in merge


def test_v1_offers_the_deploy_setup() -> None:
    """The milestone checkpoint offers `craft:setup deploy` at v1."""
    assert "craft:setup deploy" in section(skill("next"), "Milestone checkpoint")


def rules_steering() -> str:
    """Return the Steering rule in `craft:rules`."""
    rules = skill("rules")
    return rules.split("- **Steering.**", 1)[1].split("- **The gate.**", 1)[0]


def test_setup_offers_only_a_note_at_approval() -> None:
    """The environment plan runs gated, so setup asks only for a note."""
    approval = section(skill("setup"), "Approval")
    assert "runs gated" in approval
    assert "`note=` is the only argument setup offers" in approval
    assert "mode=<gated|one-shot>" not in approval


def test_setup_adds_an_approval_note_to_the_brief_notes() -> None:
    """A note given at approval joins the notes already in Steering."""
    after = section(skill("setup"), "After approval")
    assert "added to the notes already in **Steering**" in after
    assert "`Run craft:plan on <brief link>.`" in after


def test_setup_asks_again_for_an_argument_it_does_not_offer() -> None:
    """`mode=` or an unknown value is not an approval."""
    approval = section(skill("setup"), "Approval")
    assert "not an approval" in approval
    assert "ask again" in approval


def test_plan_runs_an_environment_brief_gated() -> None:
    """An environment brief always plans with `mode=gated`, on the plan ticket too."""
    plan_input = section(skill("plan"), "Input")
    assert "always plans with `mode=gated`" in plan_input
    assert "plan ticket's `## Steering`" in plan_input
    assert "ignored `mode=one-shot`" in plan_input


def test_rules_say_what_the_brief_approval_asks() -> None:
    """Brainstorm asks for plan arguments, setup for a note; briefs hold only those."""
    steering = rules_steering()
    assert "take only `note=`" not in steering
    assert "brief approval" in steering
    assert "only the arguments the owner gave" in steering
    mode_row = next(
        line for line in steering.splitlines() if line.strip().startswith("| `mode=")
    )
    assert "environment brief" in mode_row


CRAFT_ONLY_RULE = (
    "Every code change goes through craft. Start with `craft:spec` for a single ticket,"
    " or `craft:plan` for bigger work. Never edit code outside a craft step."
)


def test_setup_puts_the_craft_only_rule_in_the_brief() -> None:
    """The brief carries the rule word for word, so plan can write it to `CLAUDE.md`."""
    wiring = numbered_step(skill("setup"), "Write the brief.")
    assert CRAFT_ONLY_RULE in wiring
    assert "`CLAUDE.md`" in wiring


def test_setup_asks_the_owner_to_paste_the_rule_into_the_project_instructions() -> None:
    """Threads read the claude.ai project instructions, which only the owner sets."""
    checklist = numbered_step(skill("setup"), "Owner checklist.")
    assert "craft-only rule" in checklist
    assert "project instructions" in checklist


def test_plan_writes_the_craft_only_rule_to_claude_md() -> None:
    """Plan writes the rule from the brief when it connects a new project."""
    commit = numbered_step(skill("plan"), "Commit")
    assert "craft-only rule" in commit
    assert "if it is not there yet" not in commit


def test_the_readme_lists_the_craft_only_rule() -> None:
    """A project set up by hand, or upgraded, gets the same rule."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert CRAFT_ONLY_RULE in readme


# CRAFT-115: setup picks the profiles and first project rules, and plan writes them.


def wiring_item(name: str) -> str:
    """Return one bold-named item of **Craft wiring** in `craft:setup`."""
    return item(numbered_step(skill("setup"), "Write the brief."), f"{name}:")


def test_setup_names_each_part_s_profile_from_the_profiles_folder() -> None:
    """Setup lists the profiles at run time and reads only what it needs of one."""
    parts = numbered_step(skill("setup"), "Name the parts.")
    assert "`<rules>/profiles/`" in parts
    assert "base directory of `craft:rules`" in parts
    assert "whose name starts with `_`" in parts
    assert "first paragraph" in parts
    assert "`## Metrics`" in parts


def test_setup_names_no_stack_profile() -> None:
    """A profile that a later release adds is offered with no change to setup."""
    text = skill("setup")
    for name in [path.stem for path in PROFILE_FILES] + STACKS:
        assert name not in text, name


def test_setup_mode_table_names_the_profiles_and_first_rules() -> None:
    """The dev mode's craft wiring covers the profiles and the first project rules."""
    row = table_row(skill("setup"), "`dev` (default)")
    assert "the stack profiles and first project rules" in row


def test_craft_wiring_maps_each_profiled_part_in_stacks() -> None:
    """`/` only for one profile; never a path that holds a part without a profile."""
    stacks = wiring_item("Stacks")
    assert "`| Stacks | <list> |`" in stacks
    assert "**Engineering rules** in `craft:rules`" in stacks
    assert "Map `/` only when one profile covers every part." in stacks
    assert "map its top-level folders, never `/`" in stacks
    assert "map its subfolders" in stacks
    assert "When `Stacks` does not map `/`, say in the brief" in stacks
    root = "files right at the repo root follow no profile: only the shared rules"
    assert f"{root} and `docs/engineering.md`" in stacks
    assert "Write `none` when no part has a profile." in stacks


def test_a_part_without_a_profile_is_left_out_of_stacks() -> None:
    """The brief says which part has no profile, and approval files its ticket."""
    stacks = wiring_item("Stacks")
    assert "has no profile is not in `Stacks`" in stacks
    assert "Say so in the brief." in stacks
    assert "**After approval** files its profile ticket." in stacks


def test_setup_files_a_profile_ticket_after_approval() -> None:
    """The ticket waits in the Craft backlog, and names the project that waits."""
    after = section(skill("setup"), "After approval")
    assert "`Write the <stack> profile`" in after
    assert "Linear team from the brief" in after
    assert "Linear project `Craft`" in after
    assert "**Backlog**" in after
    assert "label `profile`" in after
    assert "Create the label in the team when it is missing." in after
    assert "the project and the folder that wait for the profile" in after
    assert "add a link to the brief there instead" in after


def test_craft_wiring_names_the_metric_tools() -> None:
    """Profiled parts copy their profile's tools; other parts get chosen ones."""
    tools = wiring_item("Metric tools")
    assert "for each `Stacks` path" in tools
    assert "`## Metrics` table of its profile" in tools
    assert "`## Metrics` in `<rules>/engineering.md`" in tools
    assert "`Not measured: <metric> — <reason>`" in tools
    assert "counts a file that no test loads as 0% covered" in tools


def test_craft_wiring_names_the_first_project_rules() -> None:
    """Each `(ADR)` decision on how to write the code is one rule with a source."""
    rules = wiring_item("Project rules")
    assert "`docs/engineering.md`" in rules
    assert "`## <topic>`" in rules
    assert "`(ADR)` decision" in rules
    assert "`Source:`" in rules
    assert "the code path or the ADR" in rules


def test_craft_wiring_names_the_test_seam_line() -> None:
    """The test seam line starts with its bold name, or is the line already there."""
    seam = wiring_item("Test seam")
    assert "`CLAUDE.md`" in seam
    assert "from **CI**" in seam
    assert "`**Test seams.**`" in seam
    assert "already has a test seam line, name that line instead" in seam


def test_plan_writes_the_stacks_row_and_the_test_seam_line() -> None:
    """Step 6 writes the wiring's `Stacks` row, and no second test seam line."""
    commit = numbered_step(skill("plan"), "Commit")
    assert "its `Stacks` row as **Craft wiring** gives it" in commit
    assert "word for word" in commit
    assert "the test seam line, unless `CLAUDE.md` already has a test seam line" in (
        commit
    )


def test_plan_writes_the_first_project_rules() -> None:
    """Step 6 writes `docs/engineering.md` in the fixed format, with linked lines."""
    commit = numbered_step(skill("plan"), "Commit")
    assert "Write `docs/engineering.md` from its **Project rules**" in commit
    assert "unless the repo has one" in commit
    assert "**Engineering rules** in `craft:rules`" in commit
    assert "the path of the ADR that this PR writes" in commit
    assert "no `## Lessons` section" in commit
    assert "`## Metrics` table only when the brief sets a project threshold" in commit
    assert "`../CLAUDE.md?plain=1#L<n>`" in commit
    for name in ("Test seams.", "Unknown skills.", "Every change through craft."):
        assert f"**{name}**" in commit


def test_plan_says_in_the_pr_body_when_it_writes_no_rules() -> None:
    """An old brief, or a repo that keeps its rules file, is named in the PR body."""
    commit = numbered_step(skill("plan"), "Commit")
    assert "If the brief has no **Stacks** item, write `| Stacks | none |`" in commit
    kept = (
        "If the repo has a `docs/engineering.md`, or the brief has no **Stacks** item"
    )
    assert f"{kept}, say so in the PR body" in commit


def walking_skeleton() -> str:
    """Return the walking skeleton bullet of step 4 of `craft:plan`."""
    tickets = numbered_step(skill("plan"), "Slice the work")
    return next(line for line in tickets.splitlines() if "**walking skeleton**" in line)


def test_the_walking_skeleton_prints_the_metric_report() -> None:
    """A new project's first PR bodies carry the metric report."""
    skeleton = walking_skeleton()
    assert "also print the metric report" in skeleton
    assert "**Metric report** in `craft:rules`" in skeleton
    assert "**Metric tools**" in skeleton


def test_the_walking_skeleton_tests_the_claude_md_links() -> None:
    """The skeleton moves `CLAUDE.md` lines, so it tests and updates the links."""
    skeleton = walking_skeleton()
    assert "each `## In CLAUDE.md` link in `docs/engineering.md`" in skeleton
    assert "updates the links when it changes `CLAUDE.md`" in skeleton


def test_the_plan_reviewer_checks_the_rules_files() -> None:
    """The plan review checks the `Stacks` row, the rules file, and the report."""
    review = numbered_step(skill("plan"), "Review in a fresh agent.")
    assert "the `Stacks` row of **Craft wiring**" in review
    assert "`docs/engineering.md`, each one if the repo had none" in review
    assert "print the metric report" in review


def test_rules_say_plan_writes_the_stacks_row_and_the_rules_file() -> None:
    """A project new to craft gets its `Stacks` row and rules from the plan PR."""
    files = section(skill("rules"), "Files of the project and of craft")
    new = next(line for line in files.splitlines() if "A project new to craft" in line)
    assert "with its `Stacks` row, and `docs/engineering.md`, in its PR" in new


def test_profile_tickets_live_in_the_craft_project() -> None:
    """A profile ticket from setup is an exception to one project's tickets."""
    tickets = item(skill("rules"), "One project's tickets.")
    assert "`Write the <stack> profile` ticket from `craft:setup`" in tickets


def test_the_readme_names_the_rules_that_the_plan_writes() -> None:
    """The README's setup section names the `Stacks` row and the rules file."""
    readme = section(
        (ROOT / "README.md").read_text(encoding="utf-8"), "Set up a project"
    )
    assert "with the `Stacks` row, `docs/engineering.md`, and the test seam line" in (
        readme
    )
    assert "the verify skill with the metric report" in readme
    assert "| Stacks | none |" in readme
    assert "`docs/engineering.md`, which links it" in readme
