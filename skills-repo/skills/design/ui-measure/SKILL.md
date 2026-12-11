---
name: ui-measure
description: Measure a web page in a real browser at every common phone, tablet and computer size, and return numbers, screenshots and findings that were reproduced on a fresh page. Covers overlap, clipped text, sideways scroll, sticky bars covering content, cards and icons off centre, labels that wrap, rows out of line, content that jumps while loading, controls that are covered or do nothing, keyboard focus out of sight, and layers left open. Find-only. Use when asked to measure a page's layout or behaviour from a URL or a local HTML file, or when another design skill needs measurements.
---

# UI Measure

Scripts that open a page in a real browser (Chrome, Edge, or Playwright's Chromium) and measure it. They do the counting; you do the judging. Every script is **find-only**:
- it never changes a file;
- it never sends data: every request that is not a GET is blocked;
- it stops the page from navigating away.

The scripts live in `scripts/` next to this file. Below, `UM` means this skill's folder.

## Setup (once per machine)

```bash
node UM/scripts/setup.mjs
```

It checks for Node 18+, Playwright and a browser, and prints the exact command for anything missing. Usually that is:

```bash
npm install --prefix ~/.cache/ui-measure playwright-core
```

Chrome or Edge, if installed, is used as is. Ask before installing anything, then run setup again.

Before trusting the scripts on a new machine or after any change to them, run the self-test. It must print PASS:

```bash
node UM/scripts/selftest.mjs
```

## The scripts

| Script | What it does | Typical call |
|---|---|---|
| `layout.mjs` | Opens the page fresh at each size and measures it twice, a second apart, bringing each suspect into view before the second look. Runs the position checks (`position.js`, below) and clicks the page's in-page `#` links. Measures every proven finding again on a new page and saves an outlined screenshot. Also lists files the page asks for that the server doesn't have (HTTP 404). Saves top and full-page screenshots of every size for you to look at. | `node UM/scripts/layout.mjs <url-or-file> --out <dir>` |
| `shift.mjs` | Loads the page on a slow phone network (slow 4G) with a 4x slower processor, as a new visitor and as a returning one, twice each, and records everything that moves by itself while it loads (layout shift). Parts that only moved because a box around them moved are folded into that box, so there is one finding per cause. A shift seen in both loads is proven. | `node UM/scripts/shift.mjs <url-or-file> --out <dir>` |
| `interact.mjs` | Taps every in-page control and presses Tab through the page. Tries every suspect again alone on a fresh page, and reports only what fails twice. | `node UM/scripts/interact.mjs <url-or-file> --out <dir>` |
| `flow.mjs` | Runs a short task you write (choose a product, press Pay with a field empty). After each step it records focus, messages, bars and a screenshot. | `node UM/scripts/flow.mjs <url-or-file> --steps flow.json --out <dir>` |
| `measure.mjs` | Gives the boxes and styles of elements you name, at the widths you name. Use it to prove or drop what you spotted by eye. | `node UM/scripts/measure.mjs <url-or-file> --sel ".a" --sel ".b" --widths 390,768` |
| `setup.mjs`, `selftest.mjs` | Readiness check, and the planted-bug test. | |
| `position.js` | Not run on its own: `layout.mjs` runs it in the page at every size. | |

### Options

| Option | Scripts | What it does |
|---|---|---|
| `--widths 320,768,1366x657` | layout, measure | Sizes to test; `WxH` sets the window height too. Without it, layout tests 320, 360, 375, 390, 412, 430, 600, 768, 820, 1000, 1024, 1200, 1366, 1440 and 1920 wide, plus 1366×657 and 1366×768 (short laptop windows), plus both sides of the page's five most used breakpoints (999 and 1000 for a 1000px one). That is about 24 sizes and 4 minutes for one page; run it in the background. |
| `--no-breakpoints`, `--breakpoints` | layout | Leave out, or add, the page's breakpoint widths. They are added by default only when `--widths` is not given. |
| `--devices phone,iphone,tablet,laptop,desktop` | interact, flow | Named sizes: `phone-small` 320×568, `phone` 360×740, `iphone` 390×844, `phone-large` 430×932, `tablet` 768×1024, `tablet-wide` 1024×768, `laptop` 1366×657, `desktop` 1920×1080. Or `WxH` (add `m` for touch, e.g. `412x915m`). |
| `--state a.json,b.json` | layout, interact, measure | Reach a state first, such as "a product is chosen, so the buy bar shows", or "every name is very long". The steps use the same format as flows. layout takes several files and tests each state at every size; its findings then say where as `w390@<state name>`. |
| `--hide ".edit-lab-button"` | all | Remove elements that only exist in a preview or dev build. Write down why in the report. |
| `--devices iphone,tablet,laptop` | shift | The sizes to load (these three by default). |
| `--max 80` | interact | The number of controls to try. |
| `--no-taps`, `--no-tab`, `--tab-phones` | interact | Control the Tab walk, which runs at tablet size and up by default. |

### Steps (for `--state` and `flow.mjs`)

A JSON list, or `{"name": "...", "steps": [...]}`. Locators are Playwright selectors: `text=Pay`, `css=#user_id`, `role=button[name=/^pay/i]`, or plain CSS.

```json
{"name": "pay with no ID", "steps": [
  {"tap": "css=.product-card >> nth=0"},
  {"tap": "role=button[name=/^pay/i]"},
  {"expect": "css=#user_id", "focused": true, "visible": true, "label": "the ID box gets focus and is in view"}
]}
```

Step kinds:
- `tap` (a tap on touch sizes, a click otherwise);
- `fill` with `value`;
- `select` with `value` (pick an option in a drop-down);
- `text` with `value`: puts other words into every element that matches (add `"all": false` for the first only), in this browser only. Use it for long or short data: a very long product name, a one-word name, a big price, an empty field;
- `press` (`"Tab"`, `"Escape"`);
- `scroll` (a pixel number or a locator);
- `wait` (milliseconds);
- `expect` with `visible` and/or `focused`.

`visible: true` fails when the element is off screen or under a bar.

## What comes back

Each script writes JSON to `--out` (`layout.json`, `interact.json`, `shift.json`, `flow-<name>.json`) and screenshots to `--out/proof/` and `--out/shots/`. Running a script again into the same folder first removes that script's own old proof screenshots, so an old screenshot never sits next to a new report. Every finding has these fields:
- `check`, `label` (readable) and `path` (exact CSS path);
- `at` (the widths or devices where it happened) and `details`;
- `lane`, `reproduced` and `proof`.

The lanes:
- **proven**: measured, with a clear pass/fail rule (clipped, covered, overlapping, stretched, hidden under a bar, does nothing, file missing, a placeholder cut off, a jump link landing under the header, a sticky part taller than the window hiding a button, content jumping while the page loads). It still goes through the `disprove` skill before anyone calls it a bug.
- **your-call**: measured, but whether it matters is a design choice. Examples:
  - text under 12px, tap targets under 24px;
  - a box a little narrower than its neighbours;
  - how much of the screen a cookie banner covers, and whether it hides keyboard focus until dismissed;
  - focus landing inside a marquee or auto-playing carousel;
  - a control out of the keyboard order that does nothing (often part of a product picture);
  - the position checks below.
- **info**: context only, such as script errors, decorative pieces cut off at the screen edge, or assets that fail only because a demo was opened as a file.

`reproduced: true` means the same finding appeared again on a second, fresh page.

## Position checks (`position.js`, run by layout at every size)

All measured, all your-call unless marked proven: the numbers are exact, but whether it looks wrong is for you and the screenshot to decide.

| Check | What it measures | Flags when |
|---|---|---|
| `card-off-centre` | In a row of same-style cards of equal height, the space above the content minus the space below it, compared with the usual card of that style. Only when the usual card is balanced. | more than 1.5px different |
| `row-extra-line` | One card in an equal-height row has a line more (a longer name, an extra note), so the others get empty space at the bottom. Names the extra words. | 6px or more of empty space |
| `grid-orphan` | A grid or wrapping row of 3 or more cards whose last row holds one card of normal width. | the last card sits alone |
| `icon-off-centre` | The middle of an icon (its drawn shape, not its box) against the middle of the capital letters of the label beside it, or of the first line of a longer text (a list of rules with an icon each). Checked against screen pixels: accurate to about 0.5px. | 1px or more beside a label (0.5 to 1px goes to info); 2px or more beside a longer text, unless the icon is centred on the whole text |
| `button-inset` | A filled button inside a rounded bar or field: the gaps above, below and at the end, and whether its corner radius matches the bar's (bar radius minus the gap). In a fixed or sticky bar, also the gap at the start against the end. | gaps differ by more than 1px; radius off by more than 2px |
| `label-wraps` | A short label (a button, tab, chip, table heading, a one- or two-word card line) that breaks onto two lines, with the width it needs and the width it has. | it wraps |
| `placeholder-cut` (proven) | A text box's placeholder that is wider than the box. | it needs more room than it has |
| `dividers-misaligned` | Stacked rows of the same style (a table built from boxes, a spec list) whose column dividers do not line up. | more than 1px apart |
| `sticky-taller-than-window` | A sticky panel taller than the window. Proven when a control in it can never be reached; your-call when only text is cut. | taller than the window |
| `jump-lands-under-bar` (proven) | Clicks up to 8 in-page `#` links and checks that the first line of the target is not under the top bar. | the heading lands under the bar |
| `card-width-jump` | Cards of one family (same tag, a shared class) in the same column: a few set much wider than the rest (4 packs 2 to a row at 322px among packs 3 to a row at 212px). | 1.35 times wider, fewer to a row |
| `divider-spacing` | The space on both sides of a horizontal line, to the letters (not the line box) of the words, or the edge of the box, above and below it. | stuck: 2 to 8px on one side and much more on the other; uneven (inside a card only): 6px and 1.3 times more on one side |
| `line-styles-mixed` | Lines inside cards: running edge to edge, or stopping at the card's padding. Reported once, on the less common style. One style on the page is only noted (info). | both styles on one page |
| `row-lines-split` | Row lines of a list set in two columns, each stopping at the gap between the columns. | 3 rows or more |
| `heading-gap-grows` | The space between a heading and its text on a phone (390) against a computer (1366), allowing for the heading's own growth. Catches a spacing fix made for one size only. | 12px more and 1.6 times bigger, while the heading grows much less |

What these do not do: judge whether a gap is the right size in itself, whether an icon matches the others in style, whether a picture looks fake, or whether a button looks faded. Look at the screenshots for those (see find-position).

## Already filtered out

These are not reported:
- content scrolling under a fixed bar mid-page;
- screen-reader-only text, and text pushed out of sight on purpose (text-indent);
- text that fits inside its box's padding, even when the box reports overflow;
- decorative copies of text (aria-hidden) and text covered by an opaque panel on purpose;
- a small radio inside a big clickable card, a floating label under its own field;
- a control whose invisible box pokes out while its text or icon stays inside, or a box with no visible edge;
- a sticky panel taller than the window sliding under the header;
- a phone zooming out because of an overflowing page (the overflow is reported once);
- a tapped button taking focus, a tab or filter that is already selected, keyboard-only buttons that ignore taps;
- controls that work by sending data (reported as "tries to send data", not dead);
- anything that moved between two measurements a second apart (slide-ins, carousels), and smooth scrolling still moving;
- a menu or skip link still sliding in when keyboard focus arrives (it is measured again once its animation ends);
- a menu that shows on keyboard focus but ignores the mouse (`pointer-events: none`), which a plain hit-test looks straight through;
- pictures inside a control that its own frame crops;
- cookie banners and other dismissible notices: reported once, as your call, not as bars hiding content;
- cards whose content starts at the top on purpose (all cards of that style are top-aligned, with ragged bottoms);
- ribbons, badges and other pieces pinned with absolute position, when judging a card's centring;
- a last card that spans the whole row on purpose, and lone chips or tags (only cards count as orphans);
- headline-size words (over 20px) that wrap, and words running in a sentence that wrap because they start mid-line;
- gradient-filled words (they have a background but no box);
- dividers drawn as the full frame of a box (only a line down one side counts as a column divider);
- a sticky panel that scrolls inside itself, and jump targets that leave room for the header (`scroll-margin-top`);
- the line under a heading (its own underline), a line touching a box (that box's edge), and a box's own padding;
- uneven space around a line outside a card (page footers and section breaks often keep more room above on purpose), and around the line that opens or closes a list;
- the answers inside a closed `<details>`, and screen-reader-only text, when measuring what a person sees;
- an icon beside two stacked lines (a number above its unit, a title above a note), and wide logos (not icons);
- one feature card spanning a whole row, and cards inside drawings marked `aria-hidden`;
- a heading followed by a picture or a big number rather than its text.

An outline (`outline: 1px solid`) counts as a visible edge, like a border.

The `disprove` skill holds the full list of look-alikes to check by hand.

## Limits

- Hover is not tested.
- Animations are measured at rest; overlap during an animation, frame by frame, is not checked.
- `shift.mjs` slows the network only for `http(s)` pages; a local file loads at full speed (the slower processor still applies).
- Pages behind a login are reached only through steps that never submit a form, so most logged-in pages are out of reach. Test a local copy or a demo file instead.
- Taps are watched for 0.7 seconds; slower reactions look like "does nothing" and are caught by the re-check or by `disprove`.
- Measurements describe this browser engine (Chromium). Safari can differ.
