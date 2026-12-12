---
name: ui-measure
description: Use for browser measurements, assertion-based UI tasks, state setup, responsive layout, load movement, interaction traces and design audit coverage. Supplies the Node and Playwright scripts used by the design skills. Find only.
---

# UI Measure

Run scripts from this skill's directory or use absolute paths. Quote paths. Use one browser at a time. Always give a new private scratch location outside the product and the skills repository. Never change product files or publish private reports.

## Setup

```text
node scripts/setup.mjs
node scripts/selftest.mjs --out "<scratch>/test"
```

Setup checks Node, Playwright and Chromium. Use the shared cache printed by setup. Get permission before installing dependencies. Run the self-test after script changes or on a new machine and require PASS. It includes the original planted cases and the additional regression suite.

## Operating limits

- Only exercise a trusted local HTML demo or isolated loopback server with disposable data and inert actions. A local address alone cannot establish safety. Never use real credentials, submit forms, make payments, delete data or change accounts. Inspect the proposed actions first.
- For a supplied external page restrict testing to passive layout and load checks. The browser guard filters routed requests to GET, blocks form submission, service workers, popups and subsequent navigation, and limits assets. GET requests can still contact a server. Browser routing is not a network sandbox. Do not use it to make a live transaction safe.
- Use `--assets "<origin>,<origin>"` only for approved static image, media, CSS and font origins. Third-party scripts, APIs and other blocked resources can make a demo incomplete. Check asset status, font failures, blocked requests, HTTP and script errors. Never equate a missing dependency with a product defect.
- Use `--hide ".preview-only"` only for confirmed development elements. Log what was hidden. All changes for stress tests occur in a disposable browser context. Screenshots, URLs and page text may contain private information. Use fictitious input.
- All device names refer to Chromium profiles. `iphone` is a 390×844 touch viewport with mobile Chromium behavior. These runs do not test iOS, Safari or physical devices.

## Coordinated audit

```text
node scripts/audit.mjs "<demo>" --out "<scratch>/run" --build "<revision>" --state "<scratch>/open.json" --flows "<scratch>/choose.json" --watch "#summary,#notice"
```

The default requests `layout,interact,flow,shift,states,consistency,motion,slop`. Select a subset with `--passes`. Omit irrelevant options. For rechecks add `--previous "<old>/audit.json"`. The runner writes an initial plan, updates it after each job and generates `EVIDENCE.md`. Read the individual reports. The agent performs the visual review, challenges claims with `disprove` and writes the final report.

The layout sweep covers the loaded page plus named states. The interaction and review passes use device profiles per state. Flows include their own setup. Motion replays supplied tasks from the listed starting states. Load tests run without prior actions. Double-check scope manually when a task needs different starting conditions. A pass counts cases by profile and state or task, not by the number of individual controls. A cap, skipped controls, missing state, failed task, unavailable assets or lost coverage must remain visible in the final report.

## Individual tools

| Script | Input and evidence |
|---|---|
| `layout.mjs` | `<target> --out <dir> [--state a.json,b.json] [--widths 390,1366x657]` writes `layout.json`, full views or tiles, paired measurements and repeats. `--no-shots` skips overview images. Use only for focused diagnosis. |
| `measure.mjs` | `<target> --sel ".card" --sel ".title" --widths 390,1366x657 --shot <new.png>` prints up to three matches per selector. Supports one state and `--scroll` with a selector or pixel offset. |
| `interact.mjs` | `<demo> --out <dir> [--state one.json]` writes `interact.json` with inventory, response observations, delayed retries and Tab coverage. `--max` limits the inventory attempted. `--max-tab` defaults to 250. `--tab-phones` enables phone Tab walks. `--no-tab` and `--no-taps` narrow the check. |
| `flow.mjs` | `<demo> --steps task.json --out <dir>` runs each point twice on fresh profiles. Read `flow-<filename>.json` and before/after images. |
| `shift.mjs` | `<target> --out <dir>` captures new and returning visits twice. Read `shift.json` for timing and conditions. The diagnostic sum is not a field performance score. |
| `review.mjs` | `<demo> --passes states,consistency,slop --out <dir>` returns advisory candidates in `review.json`. For `--passes motion` supply `--steps task.json --watch "#trigger,#next"`. Trace adjacent frames and review the limits in `find-motion`. |
| `regression.mjs` | Runs the additional offline checks alone. The full self-test invokes it automatically. |

Layout uses 320, 360, 375, 390, 412, 430, 600, 768, 820, 999, 1000, 1024, 1200, 1366, 1440 and 1920 CSS pixels plus 1366×657 and 1366×768. Without explicit widths it adds both sides of readable width breakpoints. `--breakpoints` also adds them to explicit sizes. `--no-breakpoints` disables discovery. Check container queries and inaccessible styles separately.

Use `--devices phone-small,phone,iphone,phone-large,tablet,tablet-wide,laptop,desktop` or a subset. Custom sizes take `WIDTHxHEIGHT`. Widths below 1024 default to touch. Append `m` to request touch on a larger custom profile. Audit defaults to phone, iphone, tablet, laptop and desktop. Standalone flow and shift default to iphone, tablet and laptop.

## State and task files

Use unique, simple filenames. A JSON array or an object containing a `steps` array must end in an observable expectation. A failed setup blocks that case. A flow stops at its first divergence. Use one supported action per object. Unknown keys are errors. Use synthetic values only.

```json
[
  {"fill":"#quantity","value":"2"},
  {"tap":"#choose","points":[0.25,0.5,0.75]},
  {"expect":"#plan","value":"Annual"},
  {"expect":"#summary","visible":true,"exactText":"Annual plan × 2","timeout":3500}
]
```

- `tap` accepts a vertical fraction `at` inside the target. One flow tap may use `points` for separate fresh attempts. Use a single point in a setup file. `hover` needs a pointer profile. `press` takes a key such as Tab or Escape.
- `fill` and `select` require `value`. `text` changes the text of matched nodes for synthetic stress only, with `all:false` for the first. `scroll` accepts a numeric vertical offset or a selector. `wait` accepts milliseconds. Optional `after` delays a step. Use `label` to describe intent.
- `expect` takes a selector with one or more of `visible`, `focused`, `checked`, `expanded`, `selected`, `disabled`, `count`, `value`, `exactText`, `contains` or `url`. Text comparisons normalize whitespace. URL comparisons use the pathname and hash. A value is the form control value. Visibility requires an exposed on-screen element. Use `count:0` for absence. Use a unique selector for element assertions.
- Conditions poll for 2500 ms by default. `timeout` can be 0 to 30000 ms. Set a realistic deadline for delayed tasks. A blocked action, request or timeout needs investigation.

## Interpret the files

Each repeat keeps previous evidence. Check the printed output location if a folder was reused. Read the individual steps, `coverage`, `blocked`, `repeatAt`, `proofs` and `assetStatus` as applicable. A flow exits 1 for failed expectations and 3 for blocked work. The audit exits 3 for incomplete coverage, 1 for failed task cases with otherwise complete coverage and 0 for completed automation. A zero exit never establishes visual quality.

## Selected layout checks

| Check | What it measures | Flags when |
|---|---|---|
| `card-off-centre` | In a row of same-style cards of equal height, the space above the content minus the space below it, compared with the usual card of that style. Only when the usual card is balanced. | more than 1.5px different |
| `row-extra-line` | One card in an equal-height row has a line more (a longer name, an extra note), so the others get empty space at the bottom. Names the extra words. | 6px or more of empty space |
| `grid-orphan` | A grid or wrapping row of 3 or more cards whose last row holds one card of normal width. | the last card sits alone |
| `icon-off-centre` | The middle of an icon (its drawn shape, not its box) against the middle of the capital letters of the label beside it, or of the first line of a longer text (a list of rules with an icon each). Checked against screen pixels: accurate to about 0.5px. | 1px or more beside a label (0.5 to 1px goes to info). 2px or more beside a longer text, unless the icon is centred on the whole text |
| `button-inset` | A filled button inside a rounded bar or field: the gaps above, below and at the end, and whether its corner radius matches the bar's (bar radius minus the gap). In a fixed or sticky bar, also the gap at the start against the end. | gaps differ by more than 1px. radius off by more than 2px |
| `label-wraps` | A short label (a button, tab, chip, table heading, a one- or two-word card line) that breaks onto two lines, with the width it needs and the width it has. | it wraps |
| `placeholder-cut` | A text box's placeholder that is wider than the box. | it needs more room than it has |
| `dividers-misaligned` | Stacked rows of the same style (a table built from boxes, a spec list) whose column dividers do not line up. | more than 1px apart |
| `sticky-taller-than-window` | A sticky panel taller than the window. Check whether each control can be reached by scrolling. | taller than the window |
| `jump-lands-under-bar` | Clicks up to 8 in-page `#` links and checks that the first line of the target is not under the top bar. | the heading lands under the bar |
| `card-width-jump` | Cards of one family (same tag, a shared class) in the same column: a few set much wider than the rest (4 packs 2 to a row at 322px among packs 3 to a row at 212px). | 1.35 times wider, fewer to a row |
| `divider-spacing` | The space on both sides of a horizontal line, to the letters (not the line box) of the words, or the edge of the box, above and below it. | stuck: 2 to 8px on one side and much more on the other. uneven (inside a card only): 6px and 1.3 times more on one side |
| `line-styles-mixed` | Lines inside cards: running edge to edge, or stopping at the card's padding. Reported once, on the less common style. One style on the page is only noted (info). | both styles on one page |
| `row-lines-split` | Row lines of a list set in two columns, each stopping at the gap between the columns. | 3 rows or more |
| `heading-gap-grows` | The space between a heading and its text on a phone (390) against a computer (1366), allowing for the heading's own growth. Catches a spacing fix made for one size only. | 12px more and 1.6 times bigger, while the heading grows much less |
| `heading-gap-collapses` | The corresponding heading loses most of its spacing above text or a control on a wider layout. | computer gap at most 4px and drop of at least 8px |

Treat thresholds as investigative leads. Inspect screenshots and reachability, then use `disprove`. A positive measurement alone does not determine severity.
