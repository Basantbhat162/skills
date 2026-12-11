---
name: ask-design
description: Run a full design check of a web page or local HTML demo at phone, tablet and computer sizes, and get back only proven problems with screenshots, plus what works and what was not tested. Covers layout (overlap, cut-off text, sticky bars covering content) and function (dead buttons, covered controls, broken form errors, keyboard focus), and re-checks earlier problems after a fix. Find-only, never fixes. Use when the user asks for a design check, UI audit or QA of a page, or to confirm that design problems were fixed. For layout alone use find-position, for behaviour alone use find-function.
argument-hint: "[URL or path to .html] [what to focus on]"
---

# Ask Design

A full check of a page, done the way a careful tester would do it. The user can start it with `/ask-design`, or ask their agent to run a design check. It measures with code, looks at the screenshots, tries every problem again, and reports only what survives. **Find-only:**
- the project is never edited;
- no data is sent;
- nothing is written outside the run folder.

## What this version checks

| Pass | Skill | Status |
|---|---|---|
| Layout and position: overlap, cut-off text, sideways scroll, sticky bars, cards and icons off centre, labels that wrap, rows out of line, content that jumps while loading | `find-position` | available |
| Function: dead or covered controls, keyboard focus, layers left open, form errors | `find-function` | available |
| Checking every finding before it is reported | `disprove` | available, always runs |
| Hover and tap states, consistency (spacing, fonts, colours), AI-looking design, motion | — | **not in this version** |

If the user asks for something only a missing pass covers, say it is not in this version and list it under "Not tested". Do not improvise a check for it.

## Inputs

Read these from the user's message:
- **Target:** a URL, a running dev server, or a path to a `.html` file. If none is given, ask for one: it is the only thing worth asking.
- **Focus:** any problems the user already describes. Each one gets an answer in the report: confirmed, not reproduced, or not tested.
- **Live page:** if the target is a demo, a live URL lets you check whether demo problems also exist live.
- **Sizes:** the defaults cover every common phone, tablet and computer width from 320 to 1920, short laptop windows, and the page's own breakpoints. Use the user's sizes when they give them, but say what the defaults would have added.
- **The page itself, not a preview tool:** if the page is shown inside an editor, preview frame or "edit lab", test the page file or URL that tool loads. A fix that only exists in the tool does not reach visitors. Hide buttons that only the tool adds, and say so in the report.
- **An earlier report:** if the user says problems were fixed, or points to an earlier `design-review/` folder, this is a re-check. Follow "Re-check after a fix" below as well.

Only check pages the user owns or is allowed to test. If it is clearly someone else's site, say that this check only looks and never sends data, and continue only with the user's go-ahead.

## Steps

If you have a task-list tool, add one entry per step.

1. **Get ready.** Load the `ui-measure` skill and run its `setup.mjs`. If something is missing, show the install command it prints and ask before installing.
2. **Brief.** Create `design-review/<yyyy-mm-dd>-<page-name>/` in the working folder and write `00-brief.md`. It contains:
   - the target (and the live URL, if given);
   - the sizes;
   - the user's known problems;
   - the page's states worth testing: each option of every selector or tab, menus and popups open, error messages showing, and long or short data (the longest real name, a one-word name);
   - the main tasks a visitor comes to do;
   - any preview or dev-only elements you will hide, and why.

   Write the steps files for the states (format in `ui-measure`).
3. **Position pass.** Run the `find-position` skill on the target. It writes `position.md`.
4. **Function pass.** Run the `find-function` skill on the target. It writes `function.md`.
5. **Disprove.** Run the `disprove` skill on every finding from both passes. If you can start a sub-agent, use it for the fresh look at screenshots, giving it the screenshot and a neutral question, never the claim.
6. **Report.** Write `REPORT.md` (format below), then tell the user, in a few plain sentences, what was found and where the report is.

How to run a skill: in Claude Code, call the Skill tool with its name. Elsewhere, open that skill's `SKILL.md` and follow it.

## Re-check after a fix

When earlier problems were fixed, prove each fix rather than trusting it:

1. **List the earlier problems.** Take them from the earlier `REPORT.md`, or from the user. Use the same IDs.
2. **Re-run what found each one,** on the new page, at the same size and state: the same `layout.mjs` width, the same `interact.mjs` device, or the same flow file. Keep the flow files from the first run in the run folder (`steps/`) so this is possible.
3. **Compare with the old page when you can.** If a copy of the page from before the fix exists (a backup or an earlier commit), run the same check on it too. The old page failing and the new page passing is the strongest proof. Never edit or restore the backup.
4. **Run the full check as well** (steps 3 to 5 above). A fix can break something else.
5. **Report each earlier problem as one of:** fixed (with before and after numbers or screenshots), not fixed, or changed (different, but still a problem). Put this in a "Re-check of earlier problems" section at the top of `REPORT.md`, followed by the usual sections for anything new.

## REPORT.md

Write it for the site owner, not for a developer. Plain words; numbers only where they prove something.

```markdown
# <page> — design check, <date>

Target, sizes, states tested, and what was hidden as dev-only.

## Re-check of earlier problems
Only on a re-check: each earlier problem, fixed / not fixed / changed, with before and after evidence.

## Real problems
For each VERIFIED finding:
- what a person sees, and who meets it (phone buyers, keyboard users under 1000px, everyone);
- how to see it yourself: device or window size, then the exact steps;
- the numbers that prove it;
- the proof screenshot (relative path);
- whether it is also on the live site (yes / no / not checked).

## Your call
Measured facts that may or may not matter, each with its numbers and a one-line question for the owner.

## Checked and working
What was tested and passed: sizes, flows, controls, Tab walk, bars. This is how the owner knows "nothing found" means something.

## Your known problems
Each problem the user named: confirmed, not reproduced, or not tested.

## Thrown out
Each NOT VERIFIED finding, with the reason.

## Not tested
The passes not in this version, browsers other than Chromium, real devices, logged-in pages, and anything that failed to run.
```

## Done when

- Both passes ran at every size and state in the brief, or the report says why not.
- Every finding has a verdict from `disprove`.
- You opened the proof screenshot of every finding under "Real problems" yourself.
- Every problem the user named has an answer.
- "Not tested" is filled in.

**Never say "no problems" without the "Checked and working" list.**

## Rules

- **Find-only.** No edits to the project, no installs without asking, no commits, no forms submitted. Fixes are a separate step the user starts.
- **Evidence or it isn't reported.** Every real problem has a screenshot and a number, and was reproduced twice.
- **Nothing from memory.** Report only what this run measured. Past runs and general advice don't count as findings.
