---
name: ui-measure
description: Measure a web page in a real browser at phone, tablet and computer sizes, and return numbers, screenshots and findings that were reproduced on a fresh page. Covers overlap, clipped text, sideways scroll, sticky bars covering content, controls that are covered or do nothing, keyboard focus out of sight, and layers left open. Find-only. Use when asked to measure a page's layout or behaviour from a URL or a local HTML file, or when another design skill needs measurements.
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
| `layout.mjs` | Opens the page fresh at each width and measures it twice, a second apart, bringing each suspect into view before the second look. Measures every proven finding again on a new page and saves an outlined screenshot. Also lists files the page asks for that the server doesn't have (HTTP 404). Saves top and full-page screenshots of every width for you to look at. | `node UM/scripts/layout.mjs <url-or-file> --out <dir>` |
| `interact.mjs` | Taps every in-page control and presses Tab through the page. Tries every suspect again alone on a fresh page, and reports only what fails twice. | `node UM/scripts/interact.mjs <url-or-file> --out <dir>` |
| `flow.mjs` | Runs a short task you write (choose a product, press Pay with a field empty). After each step it records focus, messages, bars and a screenshot. | `node UM/scripts/flow.mjs <url-or-file> --steps flow.json --out <dir>` |
| `measure.mjs` | Gives the boxes and styles of elements you name, at the widths you name. Use it to prove or drop what you spotted by eye. | `node UM/scripts/measure.mjs <url-or-file> --sel ".a" --sel ".b" --widths 390,768` |
| `setup.mjs`, `selftest.mjs` | Readiness check, and the planted-bug test. | |

### Options

| Option | Scripts | What it does |
|---|---|---|
| `--widths 320,768,1366` | layout, measure | The default sweep is 13 widths from 320 to 1920. |
| `--devices phone,iphone,tablet,laptop,desktop` | interact, flow | Named sizes: `phone-small` 320×568, `phone` 360×740, `iphone` 390×844, `phone-large` 430×932, `tablet` 768×1024, `tablet-wide` 1024×768, `laptop` 1366×657, `desktop` 1920×1080. Or `WxH` (add `m` for touch, e.g. `412x915m`). |
| `--state steps.json` | layout, interact, measure | Reach a state first, such as "a product is chosen, so the buy bar shows". The steps use the same format as flows. |
| `--hide ".edit-lab-button"` | all | Remove elements that only exist in a preview or dev build. Write down why in the report. |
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
- `press` (`"Tab"`, `"Escape"`);
- `scroll` (a pixel number or a locator);
- `wait` (milliseconds);
- `expect` with `visible` and/or `focused`.

`visible: true` fails when the element is off screen or under a bar.

## What comes back

Each script writes JSON to `--out` (`layout.json`, `interact.json`, `flow-<name>.json`) and screenshots to `--out/proof/` and `--out/shots/`. Running a script again into the same folder first removes that script's own old proof screenshots, so an old screenshot never sits next to a new report. Every finding has these fields:
- `check`, `label` (readable) and `path` (exact CSS path);
- `at` (the widths or devices where it happened) and `details`;
- `lane`, `reproduced` and `proof`.

The lanes:
- **proven**: measured, with a clear pass/fail rule (clipped, covered, overlapping, stretched, hidden under a bar, does nothing, file missing). It still goes through the `disprove` skill before anyone calls it a bug.
- **your-call**: measured, but whether it matters is a design choice. Examples:
  - text under 12px, tap targets under 24px;
  - a box a little narrower than its neighbours;
  - how much of the screen a cookie banner covers, and whether it hides keyboard focus until dismissed;
  - focus landing inside a marquee or auto-playing carousel;
  - a control out of the keyboard order that does nothing (often part of a product picture).
- **info**: context only, such as script errors, decorative pieces cut off at the screen edge, or assets that fail only because a demo was opened as a file.

`reproduced: true` means the same finding appeared again on a second, fresh page.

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
- cookie banners and other dismissible notices: reported once, as your call, not as bars hiding content.

The `disprove` skill holds the full list of look-alikes to check by hand.

## Limits

- Hover is not tested.
- Pages behind a login are reached only through steps that never submit a form, so most logged-in pages are out of reach. Test a local copy or a demo file instead.
- Taps are watched for 0.7 seconds; slower reactions look like "does nothing" and are caught by the re-check or by `disprove`.
- Measurements describe this browser engine (Chromium). Safari can differ.
