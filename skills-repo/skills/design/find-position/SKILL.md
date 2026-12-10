---
name: find-position
description: Find layout and position problems on a web page at phone, tablet and computer sizes, such as overlap, clipped or cut-off text, sideways scroll, sticky headers and bars covering content, misaligned edges, and boxes sticking out, and back each one with a measurement and a screenshot. Find-only, never fixes. Use when asked to check a page or local HTML demo for layout, alignment, overlap, sticky-bar or responsive problems.
---

# Find Position

Find what sits in the wrong place: on top of something, cut off, off the screen, under a bar, or out of line. **Measure, then look, then measure what you saw.** A finding needs a number and a screenshot. Never edit the project; write only in the run folder.

This skill uses the `ui-measure` skill's scripts. Load `ui-measure` first. `UM` below means its folder.

## Inputs

- **Target:** a URL, a running dev server, or a local `.html` file.
- **Run folder:** given by `ask-design`, or `design-review/<yyyy-mm-dd>-<page>/` in the working folder.
- **States:** the page as loaded, plus every state that adds or moves bars. Common ones are "an item is chosen, so a buy bar appears" and "a menu or accordion is open". Write each state as a steps file (see `ui-measure`).
- **Dev-only elements:** preview pills, edit-lab buttons, admin bars. Hide them with `--hide` and say so in the report.

## Steps

1. **Predict first.** Before running or looking at anything, write `position-expected.md`: for phone, tablet and computer, what correct looks like on this page. Cover which bars stick, the column layout, and what must never be covered (prices, Pay, form fields, headings). Writing correct down first is what makes wrong visible later.
2. **Measure.** Run `node UM/scripts/layout.mjs <target> --out <run>/raw` for the page as loaded. Run it again with `--state <steps.json> --out <run>/raw-<state>` for each state.
3. **Look.** Open the screenshots in `<run>/raw/shots/`:
   - the top and full page at 360, 768 and 1366;
   - every width that has a proven finding;
   - one width each side of every layout change you notice.

   Compare them with your prediction. For each thing that looks wrong, write one line: width, element, what is wrong. Never pass a screenshot you have not opened.
4. **Measure what you saw.** For each line from step 3, prove it with numbers: `node UM/scripts/measure.mjs <target> --sel "<a>" --sel "<b>" --widths <w>`. Add `--scroll <px or selector>` for something seen part-way down the page.
   - If the numbers confirm it, it becomes a finding.
   - If they don't, drop it and note why.
5. **Sort.** Put every finding in one lane:
   - **proven** (one of these is true):
     - something a person needs is covered, cut off or off screen;
     - two things overlap so neither reads;
     - the page scrolls sideways;
     - a sticky element hides content;
     - a photo is visibly stretched;
     - the page asks for a file the server doesn't have (a stylesheet, script, font or image returning 404).
   - **your call** (the numbers are true, but whether it matters is taste):
     - small text;
     - small tap targets;
     - a box slightly narrower than its neighbours;
     - spacing that differs.
6. **Write `position.md`** in the run folder. Use one table row per finding:
   - ID (P1, P2, ...) and lane;
   - where (sizes, state, and how to get there);
   - what a person sees, in plain words;
   - the numbers;
   - the proof screenshot path;
   - the script line it came from.

   List what you checked and found fine as well. Then hand everything to `disprove`, or `ask-design` does.

## Rules

- **The model points, code proves.** A problem you only "see" stays out of proven until a measurement backs it.
- **No numbers, no finding.** Every finding names the size, the element and a measured value.
- **"Nothing found" is a valid result** when every width and state was run and looked at. Say what was covered.
- **Do not grade severity beyond the lanes,** and do not suggest fixes unless asked.
