---
name: design
description: Craft design step. Settle how screens look with the owner in Claude Design, then freeze the result into the gallery in design/. craft:plan runs project mode for the main flows, then ticket mode for each planned ticket with the ui label.
model: opus
---

# craft:design

Load the `craft:rules` skill first, and follow it. Then load `craft:bstack` with the Skill tool, before any pstack skill. Read `gallery.md` from `craft:rules`: it holds the gallery layout, its rules, and the rollout stages. The project's `design/README.md` holds the gallery's state: `Current stage` and `Platforms`.

The goal is to settle the look once, before the build. The owner changes their mind here, on a surface that costs nothing to change. After the gate, the build follows the gallery literally.

## Input

One of:

- **Project mode:** called by `craft:plan`, with the plan's flows, the plan ticket key, and the brief's **Look** section, if the plan came from a brief.
- **Ticket mode:** called by `craft:plan`, after project mode, for each planned ticket with the `ui` label, with the ticket's row and text from the plan document and the plan ticket key. When the same screen has a ticket for more than one part, `craft:plan` calls it once for all of those tickets, with the row and the text of each. The **Ad hoc route** of `craft:plan` calls it with the ticket's text and the ticket's own key. That key then stands for the plan ticket key in this skill: for `## Steering`, the branch, and the screenshots. For the **Ad hoc route**, `design-variants` comes from the `craft:plan` argument, else from `## Steering` on the ticket, such as on a craft 2 ticket, else it is `1`.
- **Ticket mode after an OK:** called as `waiting.md` from `craft:rules` says, when the screens that shipped differ from a page that a waiting ticket uses. The input and the branch are those of the **Ad hoc route**. The shipped screens are the settled look: on each platform with a shipped screen, change the page to match that screen. On each other platform that the page covers, make the same change to the structure, the flow, and the copy, and keep what that platform needs. The page splits only where two platforms must differ. Run step 4 with the owner only when a screen needs a new choice, such as a control that a platform does not have.

## Steps

1. **Settle the platforms.** If the project has no `design/README.md`, create it as `gallery.md` describes. Read `Platforms` in `design/README.md`. If it is `not set`, derive it from the project information, as the Platforms section of `gallery.md` describes. Write the result to `design/README.md`. `Platforms` lists every platform of the project, also when a run draws only some of them. The **round platforms** are the platforms that this run draws, in the order of `Platforms`. In ticket mode, they are the ticket platforms, as **Ticket platforms** in `craft:rules` says, of the ticket, or of all tickets of the round. In ticket mode after an OK, they are those platforms and every other platform that a page of the run covers, also when the ticket has the label of one part. In project mode, they are the ticket platforms of each planned ticket that uses the screen. In the first prototype round, name the round platforms and why, in one line, so the owner can correct them.
2. **Check the rollout stage.** Read `Current stage` in `design/README.md`. If a trigger for the next stage is met, follow **Rollout** below before you go on.
3. **Read the gallery.** Read `design/gallery.css` and the pages in `design/pages/`. If there is no `design/gallery.css` yet, this run also sets the visual identity: colours, fonts, spacing, and the primary action. Do that in ticket mode too.
4. **Prototype with the owner.** Iterate in Claude Design: the Artifact tool's Design type, started with `quickstart` and intent `design`. If this session has no Artifact tool, ask the owner to prototype in Claude Design and share the link. Show screens, not descriptions. Ask in chat; this is an exception to the Chat rule in `craft:rules`, like the grill.
   - **Project mode with a Look:** the brainstorm settled the look with the owner. Do not prototype again what the Look covers, and do not reopen its identity or its screens. Take the identity from its **Identity**, and freeze each screen in its **Screens** as it is on the canvas. Draw only the screens that the Look does not cover: one page per main flow of the plan that has no screen yet, in the chosen style. Show only those new screens to the owner, in one round. If the Look covers every main flow, skip the round.
   - **Project mode without a Look:** set the identity if needed, and draw one rough page per main flow of the plan.
   - **Project mode, both cases:** use realistic data. Leave states and edge cases out. Put all flows side by side and look for missing screens. Report each gap to `craft:plan` as a new ticket.
   - **Ticket mode:** start from the existing page for this ticket, if there is one. Settle only what the ticket needs: each state the app can reach, empty and error cases, and the real copy.
   - **Variants.** Read `design-variants` from `## Steering` on the plan ticket. For the **Ad hoc route**, read it as **Ticket mode** says. If it is more than 1, draw that many prototypes of each new screen, and of the identity if this run sets it. In project mode with a Look, a new screen is one that is not in the Look, and the identity is set already. Make them differ in layout or flow, not only in colour. Show them side by side and ask the owner to pick one, or to combine parts of them. Then iterate on that one only. A page that already exists in the gallery is changed in place, without variants.
   - **Platforms.** Draw the variants on the primary platform only, the first of the round platforms. Once the owner has picked one, draw it on each other round platform, and iterate on all of them together. Keep the structure, the flow, and the copy of the chosen variant; change only what the platform needs, such as navigation, layout, and controls. For a native platform, follow its conventions. When the owner asks for a change, make it on every round platform.
   - Stop when the owner says the screens are right. Do not reopen identity decisions in ticket mode unless the owner asks.
5. **Freeze into the gallery.** Write the result as static HTML in `design/pages/`, as `gallery.md` describes. One file per screen state, covering the ticket platforms of each ticket that uses it. Use only `design/gallery.css` for styles. A page that the ticket changes must show the change; a page that it does not touch stays as it is.
6. **Take screenshots.** Run `<rules>/scripts/gallery-shot <page> <platform> <evidence dir>` for each new or changed page, on each round platform, with an evidence folder outside the repo, such as a temporary folder. Open each image and compare it with the prototype. Fix the HTML until they match.
7. **Commit** to the plan ticket's branch with the `Craft-Issue` trailer. Push. Attach the screenshots to the plan ticket. When an upload fails, follow **Screenshots on a ticket** in `craft:rules`. For the **Ad hoc route**, the branch is the ticket's own, named as **Git** in `craft:rules` says, so `craft start` checks it out later. On that branch, after the push, run `craft log decision --ticket "<key>" --kind agent --decision "design pages at <commit sha>: <path>, <path>" --confidence high --stakes low`, with each file in `design/` that the step added or changed, so `craft:review` accepts them. When a later run changes the pages again, log a new entry: the newest one counts.
8. **Return** to the calling step: the round platforms, the list of gallery pages with one line each, any gaps found in project mode, and the `Screenshots not attached:` line when an upload failed.

## Rollout

`gallery.md` lists the stages and the trigger for each. The gallery grows one stage at a time, and only when the trigger is met.

1. Compare the gallery with the trigger of the stage after `Current stage`.
2. Stage 1 is the exception: do its work in this run, and set `Current stage: 1` in the same commit.
3. For a later stage, if the trigger is met, search the Linear project for an open ticket titled `Gallery stage <n>`. If there is none, create it with the work that the stage lists. Do not give it the `ui` label: it changes the gallery's structure, not a screen. Tell the owner in chat in one line, with the link.
4. Go on with this run. The stage ticket goes through craft like any other ticket, and it updates `Current stage`.

## Done when

The gallery pages are committed and pushed, their screenshots are on the Linear ticket or the `Screenshots not attached:` line is returned, and the calling step has the list of pages.
