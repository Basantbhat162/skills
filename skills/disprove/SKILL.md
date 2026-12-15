---
name: disprove
description: Use after any web design pass or before sharing a UI bug report. Independently recheck each claim using comparable evidence, preserve intermittent failures and separate measured defects from judgment. Never edit the product.
---

# Disprove

Work inside the private audit folder. Read `ui-measure` before rerunning any check. Never edit the product or submit data. Give each claim a stable ID.

## Challenge the claim

1. Identify the build, asset status, state, viewport, input type, scroll position, control, expected behavior and first divergence. Inspect the unmarked view and proof before relying on the explanation. Check that the marker points to the correct control and the image contains the affected area.
2. Require two independent attempts under matching conditions. Check `repeatAt` and `proofs` for each affected size, both widths of a spacing comparison, both flow rounds or both shift loads of the same visitor type. A different device, point or motion preference is a comparison. It cannot count as the second attempt. Re-run missing evidence in a fresh folder.
3. Try the strongest competing explanation. Check later timing, adjacent sizes, normal scrolling, a stable control, alternate input, approved variants and whether the test itself blocked a dependency. Inspect layout numbers with `measure.mjs`. A press requires the actual receiver, position changes and the intended consequence. A still image alone cannot establish a motion sequence.
4. Explain how a person encounters the problem and which task is affected. Never extend an observation from a demo to production without matching evidence. Keep the scope of each repeat explicit.

## Verdicts

- **Verified** requires a repeatable impact or a documented requirement, a valid setup and proof from both attempts. A repeated script warning alone is insufficient.
- **Intermittent** means the result differs between comparable attempts. Retain both outcomes.
- **Unresolved** means evidence, assets, matching conditions or a prerequisite are missing. State what would resolve it.
- **Your call** covers a real difference whose value depends on intent or preference.
- **Rejected** needs a demonstrated alternative explanation. A failed repeat alone cannot rule a problem out.

## Look-alikes to test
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
- Elements that exist only in a preview, dev or edit-lab build. Confirm their role from the brief or a separately supplied reference.

**Sizes and shapes**
- A small radio or checkbox inside a big clickable card or label: the card is the target. A floating label under its own field is the same.
- Text "needing" more room than its box while it sits inside the box's padding.
- A transparent button whose invisible box pokes out of a card while its icon stays inside. a "card" whose edge doesn't show.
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

Write `disprove.md` or annotate the private findings table. Keep every ID, outcome, evidence link, tested alternative and reason. Separate discarded claims from unknowns. Only verified issues belong under real problems in the final report.
