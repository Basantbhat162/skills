---
name: find-position
description: Find layout and position problems on a web page at every phone, tablet and computer size and in every state, such as overlap, clipped or cut-off text, sideways scroll, sticky headers and bars covering content, cards and icons off centre, labels that wrap, rows and columns out of line, a card alone on its row, and content that jumps while loading, and back each one with a measurement and a screenshot. Find-only, never fixes. Use when asked to check a page or local HTML demo for layout, alignment, centring, overlap, sticky-bar or responsive problems.
---

# Find Position

Find what sits in the wrong place: on top of something, cut off, off the screen, under a bar, off centre, or out of line. **Measure, then look, then measure what you saw.** A finding needs a number and a screenshot. Never edit the project; write only in the run folder.

This skill uses the `ui-measure` skill's scripts. Load `ui-measure` first. `UM` below means its folder.

## Inputs

- **Target:** a URL, a running dev server, or a local `.html` file.
- **Run folder:** given by `ask-design`, or `design-review/<yyyy-mm-dd>-<page>/` in the working folder.
- **States:** the page as loaded, plus every state that adds, moves or resizes things. Write each one as a steps file (see `ui-measure`). Look for:
  - each option of every selector, tab and filter (each product, each plan, each payment method);
  - a menu, drop-down, accordion or popup open;
  - error messages showing (press the main button with a field empty, but never submit);
  - long and short data, using the `text` step: the longest real product name, a one-word name, a big price, an empty list.
- **Dev-only elements:** preview pills, edit-lab buttons, admin bars. Hide them with `--hide` and say so in the report.

## Steps

1. **Predict first.** Before running or looking at anything, write `position-expected.md`: for phone, tablet and computer, what correct looks like on this page. Cover which bars stick, the column layout, which cards should line up, and what must never be covered (prices, Pay, form fields, headings). Writing correct down first is what makes wrong visible later.
2. **Measure every size and state.** Each run takes a few minutes, so run them in the background, one browser at a time:
   - `node UM/scripts/layout.mjs <target> --out <run>/raw --state <a.json>,<b.json>,...` tests the page as loaded and every state at all the default sizes: 320 to 1920 wide, short laptop windows (1366×657 and 1366×768), and both sides of the page's own breakpoints. Do not cut the sizes down to save time: problems hide at 999 and 1000, and at 657 tall.
   - `node UM/scripts/shift.mjs <target> --out <run>/raw` loads the page on a slow phone network with a slow processor. Content that jumps while loading must be zero.
3. **Look.** Open the screenshots in `<run>/raw/shots/`:
   - the top and full page at 360, 768 and 1366;
   - every size that has a finding;
   - one size each side of every layout change you notice;
   - every state.

   Compare them with your prediction. Look at the whole page, not only the part someone asked about. The script already measures line spacing, mixed line styles, stretched cards, split list lines and heading gaps; check its findings on the screenshot. Look hardest for what the scripts cannot judge:
   - balance by eye: a button jammed against an edge, uneven gaps around a pill, an icon that looks low even though it measures fine;
   - corners: a rounded button in a square bar, or the other way round;
   - columns and edges that look out of line, and an icon above a text block that does not start at the text's left edge;
   - headings: a title that sits closer to the section above than to its own text;
   - a box behind an icon that looks fake, and icons that don't match each other in style;
   - a spacing fix made at one size only: check the same part at phone, tablet and computer;
   - empty space that looks unplanned.

   For each thing that looks wrong, write one line: size, state, element, what is wrong. Never pass a screenshot you have not opened.
4. **Measure what you saw.** For each line from step 3, prove it with numbers: `node UM/scripts/measure.mjs <target> --sel "<a>" --sel "<b>" --widths <w>`. Add `--scroll <px or selector>` for something seen part-way down the page, and `--state` for something seen in a state.
   - If the numbers confirm it, it becomes a finding.
   - If they don't, drop it and note why.
5. **Sort.** Put every finding in one lane:
   - **proven** (one of these is true):
     - something a person needs is covered, cut off or off screen;
     - two things overlap so neither reads;
     - the page scrolls sideways;
     - a sticky element hides content, or is taller than the window so a button in it can't be reached;
     - a jump link lands with its heading under the header;
     - a placeholder is cut off;
     - content jumps while the page loads;
     - a photo is visibly stretched;
     - the page asks for a file the server doesn't have (a stylesheet, script, font or image returning 404).
   - **your call** (the numbers are true, but whether it matters is taste):
     - a card or icon off centre, uneven gaps around a button, a radius that doesn't match;
     - a label that wraps, a card alone on its row, a row made taller by one card's extra line;
     - dividers or edges out of line; a line stuck to one side or with uneven space; lines in cards using two styles; list lines broken by a column gap;
     - a few cards stretched much wider than the rest; a heading much farther from its text on a computer than on a phone;
     - small text, small tap targets, spacing that differs.
6. **Write `position.md`** in the run folder. Use one table row per finding:
   - ID (P1, P2, ...) and lane;
   - where: size, state, and how to get there;
   - what a person sees, in plain words;
   - the numbers (for example "12px above, 22px below; the other cards have 17 and 17");
   - the proof screenshot path;
   - the script line it came from.

   End with what was checked and what was not:
   - checked: the sizes, the states, load jumps, and which screenshots you opened;
   - not checked: real phones, Safari and Firefox, hover, animations frame by frame, and pages behind a login.

   Then hand everything to `disprove`, or `ask-design` does.

## Re-check after a fix

When someone fixes a finding and asks again, run the same commands into a new folder (`<run>/recheck-<n>`) at the same sizes and states. Report each old finding as fixed (the new numbers and screenshot next to the old ones), not fixed, or changed. Check the whole page again, not only the fixed part: fixes move other things.

## Rules

- **The model points, code proves.** A problem you only "see" stays out of proven until a measurement backs it.
- **No numbers, no finding.** Every finding names the size, the state, the element and a measured value.
- **Every size, every state.** A page that passes at 390 and 1366 can still break at 999, at 657 tall, or with a long name.
- **"Nothing found" is a valid result** when every size and state was run and looked at. Say what was covered.
- **Do not grade severity beyond the lanes,** and do not suggest fixes unless asked. If asked, give the fix as a hint next to the finding, never as an edit.
