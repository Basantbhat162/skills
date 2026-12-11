---
name: disprove
description: Try to prove UI findings wrong before anyone reports them. Re-checks each layout or behaviour finding on a fresh page, looks at its screenshot with fresh eyes, tests it against known look-alikes, and gives each one VERIFIED, NOT VERIFIED or INCONCLUSIVE with a reason. Use after find-position or find-function, or whenever a list of UI bugs needs checking before it is shared.
---

# Disprove

Your job is to **break** each finding, not to agree with it. A finding is reported only when it survives. Automated UI checks raise many false alarms: on a real shop page, about 450 raw warnings held 4 real problems. This step is what keeps a report trustworthy.

You get a list of findings (from `position.md`, `function.md`, or the user). Each one ends as:
- **VERIFIED:** it failed again on a fresh page, a person would see or hit it, and no look-alike explains it.
- **NOT VERIFIED:** it did not happen again, or a look-alike below explains it. It goes to "thrown out", with the reason.
- **INCONCLUSIVE:** it did happen, but you can't tell whether a person is affected or it was intended. It moves to the "your call" lane with a short question for the owner.

When unsure, choose INCONCLUSIVE, not NOT VERIFIED: hiding a real bug costs more than showing a doubtful one. Never mark something VERIFIED without new evidence from this step.

## For each finding

1. **Did it happen twice?** Scripts mark `reproduced: true` when a fresh page showed it again. If it is false or missing, re-run the script that found it, for only that size and state:
   - `layout.mjs --widths <w>`;
   - `interact.mjs --devices <d>`;
   - `flow.mjs` for a flow.

   If it doesn't come back, it is NOT VERIFIED (flaky).
2. **Look before you read.** Open the proof screenshot and write what you see around the outlined element *before* rereading the finding's claim. If you can start a sub-agent, give it only the screenshot and a neutral question, for example "Is the outlined element fully visible and readable? What covers it, if anything?" Never give it the claim. Agreement is not proof: a picture that shows the problem is.
3. **Check the look-alikes below.** If one explains the finding, it is NOT VERIFIED; write which one.
4. **When still doubtful, measure.** Use `measure.mjs` from `ui-measure` on the elements involved at that width, with `--scroll` or `--state` for the exact moment. Numbers decide.
5. **Would a person meet it?** Name who (phone buyers, keyboard users under 1000px, everyone on tablets) and when (always, after choosing a pack, at the end of the page). If nobody realistic meets it, it is INCONCLUSIVE.
6. **Demo or live?** If the target is a demo file, say whether the problem can exist on the live site, for example a missing file that is only missing in the demo. Check the live page when the user gave one.

Write the verdict, the reason, and the evidence (a screenshot path, numbers, or a script line) for every finding. Keep the IDs.

## Look-alikes: real-looking, usually fine

**Bars and scrolling**
- Content passing under a fixed or sticky bar while you scroll. Only content that *no* scroll position shows is a bug (the very start or end of the page).
- A sticky panel taller than the window, sliding under the header as you scroll. That is how tall sticky panels work.
- A sticky element leaving the screen at the end of its section.
- A back-to-top or close button that "does nothing" because the page was already at the top, or nothing was open.

**Hidden on purpose**
- Text for screen readers (1px, clipped, or font-size 0), such as "Rated 5 out of 5", or pushed far off with text-indent.
- Decorative copies of a heading (aria-hidden) layered for an effect.
- Keyboard-only buttons with `pointer-events: none` that sit under a link and show on focus.
- A cookie banner or promo covering part of the page until dismissed. Report it once as "your call", not as a bar hiding content.
- Elements that exist only in a preview, dev or edit-lab build. Confirm they are absent on the live site.

**Sizes and shapes**
- A small radio or checkbox inside a big clickable card or label: the card is the target. A floating label under its own field is the same.
- Text "needing" more room than its box while it sits inside the box's padding.
- A transparent button whose invisible box pokes out of a card while its icon stays inside; a "card" whose edge doesn't show.
- An image "distorted" while `object-fit: contain` or `cover` is set.
- Overlaps of 1–2px from `margin: -1px` used to merge borders.
- A box narrower on purpose: centred, with a set width, or a text column with a reading width. It is only a problem when it *almost* lines up.

**Centring, lines and rows**
- Cards that all start at the top on purpose, with a button pinned to the bottom: not off centre.
- A ribbon or badge pinned to a card's corner: it is not part of the content being centred.
- A last card that spans the whole row on purpose, or a set of chips or tags that wraps with one left over: not an orphan.
- An icon next to lowercase words, or next to a number in a different font: the capital-letter middle may not be what the eye uses. Look at the screenshot zoomed in.
- A pill-shaped button inside a pill-shaped field: its radius is half its height, which already matches.
- A square, full-width bar holding a rounded button: there is no outer radius to match.
- A long sentence or headline that wraps: only short labels should stay on one line.
- A sticky panel that scrolls inside itself (`overflow: auto` with a set height): every part of it can be reached.
- A jump target with `scroll-margin-top`, or a header that hides when you scroll down: the heading ends up in view.
- A load jump inside a slot that keeps its size (a reserved box for a late image or price): only content outside the slot moving counts.
- A line with more room above than below at the bottom of a page or section (a footer's last bar): often on purpose. Inside a card, both sides belong together and should match.
- A heading's own underline sitting close to the heading.
- Cards set wider on purpose: one feature card across a row, or a group the owner asked to show fewer to a row. Ask before calling it a bug.
- A heading with more room on a computer because a big picture or a grid of numbers follows it, not its text.

**Timing**
- Smooth scrolling still moving when something was measured.
- Images still loading, which look like empty gaps.
- Slide-in and entrance animations, carousels and marquees caught mid-move. Measure again a second later.
- A menu or skip link that fades or slides in when it gets keyboard focus, judged before it finished. Look at the proof screenshot: if the focused item shows, it is fine.
- A menu, search screen or dialog left open by an *earlier* step of the same test. It is a real bug only if a person's own actions leave it open, as in the Tab case.

**Taps**
- A control that works by sending data the test blocked (reported as "tries to send data").
- A filter or tab already selected, so tapping it changes nothing.
- Buttons inside a picture of a product (a mock app screen) that do nothing. Usually they are also out of the keyboard order. Ask the owner rather than calling them broken.

**File demos**
- Fonts or stylesheets from another site, blocked when a demo is opened as a file.
- Paths from the site root (`/cdn-cgi/...`) that only work on the server.

## Output

Add a verdict column to the findings file, or write `disprove.md`. Then write two lists:
- the findings that survive, each with one-line evidence;
- the thrown-out findings, each with its reason.

Thrown-out findings are published, not hidden: the reader should see what was checked.
