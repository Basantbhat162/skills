---
name: find-function
description: Find broken behaviour on a web page by using it like a person at phone, tablet and computer sizes. Covers buttons that do nothing, controls hidden under something, keyboard focus that lands out of sight, menus or search screens left open, and forms that fail without saying why. Each finding is reproduced twice with a screenshot. Find-only, never submits or fixes. Use when asked to check a page or local HTML demo for dead buttons, broken flows, form errors or keyboard problems.
---

# Find Function

Find what doesn't work: taps that change nothing, controls a tap can't reach, focus that disappears, layers that won't close, and tasks that fail silently. **Use the page like a person, then prove it twice.** Never submit real data, and never edit the project. Write only in the run folder.

This skill uses the `ui-measure` skill's scripts. Load `ui-measure` first. `UM` below means its folder.

## Inputs

- **Target**, **run folder**, **states** and **dev-only elements**: the same as in `find-position`.
- **Main tasks:** what a visitor comes to do (buy a pack, sign up, search, contact). Take them from the user's message or from the page itself. List them in the run folder before testing.

## Steps

1. **Tap and Tab everything.** Run `node UM/scripts/interact.mjs <target> --out <run>/raw` (phone, iPhone, tablet, laptop and desktop by default). Add `--state <steps.json>` runs for states that add controls, such as an item chosen. The script tries each suspect again on a fresh page and keeps only what fails twice.
2. **Write the main tasks as flows.** For each task, write a steps file that does what a hurried person does. Use wrong or empty input:
   - press the main button with a required field empty;
   - type a wrong phone number or email;
   - choose an option and check that the price or summary updates.

   Add an `expect` after each step for what must be true, for example:
   - the error message is visible;
   - focus moves to the field with the problem;
   - that field is on screen and not under a bar;
   - the summary shows the chosen item.

   **Never fill a flow with real personal or payment data, and never aim to complete a purchase.** The scripts block sending anyway.

   Save each flow file in `<run>/steps/` and give it a name that says what it tests, for example `search-closes-when-tab-leaves.json`. A re-check after a fix runs the same files again.
3. **Run the flows** at phone, tablet and laptop: `node UM/scripts/flow.mjs <target> --steps <flow.json> --out <run>/raw`.
4. **Look.** Open the flow screenshots (`<run>/raw/proof/flow-*`) and the proof screenshot of every finding. Check with your own eyes:
   - Is the error readable?
   - Is the field in view?
   - Is anything covering it?

   A flow can pass every `expect` and still look broken. Write down what you see.
5. **Sort and write `function.md`.** Use the same table as `find-position`: ID (F1, ...), lane, where, what a person experiences, numbers or steps, proof, source.
   - **Proven:** a control a person needs that does nothing, is covered, or hides focus; a layer that stays open over the page; a task that fails or gives no message.
   - **Your call:** behaviour that works but may confuse.

   List the flows and controls that worked as well.

## Rules

- **Twice or not at all.** A finding must fail on two fresh pages. The scripts do this for taps and Tab. For flows, run the flow again before reporting.
- **"Does nothing" needs ruling out.** Before calling a control dead, check that it isn't just slow, already in the state it would set (a filter already selected), or working by sending data the test blocked. `interact.mjs` reports that case as "tries to send data".
- **Keyboard findings name who is affected,** for example "keyboard users on screens under 1000px wide".
- **Do not grade severity beyond the lanes,** and do not suggest fixes unless asked.
