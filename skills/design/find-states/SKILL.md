---
name: find-states
description: Use when checking visual and accessible states on a web demo, including focus indicators, text contrast, hover, target size, selection, validation, recovery and spacing stress. Find only.
---

# Find States

Read `ui-measure`. Work only on a safe local demo, with private evidence outside the project. Never submit data or change the product.

Use existing `review.json` evidence or run `node "<UM>/scripts/review.mjs" "<demo>" --passes states --state "<run>/open.json,<run>/invalid.json" --out "<run>/states"`. The script inventories visible controls, samples keyboard focus and desktop hover, checks solid colours and repeats in a separate page with increased text spacing.

## Compare the same component

| State | What to verify |
|---|---|
| Rest and hover | Is the control recognizable? Does a hover label hide a neighbour, move surrounding content or disappear before the pointer can reach it? Touch needs an independent path. |
| Keyboard and press | Tab forward and back. Check a visible cue, reading order, sticky bars and overlays. Inspect the parent and pseudo-elements. Use a flow for the actual press and release. |
| Selected and disabled | Verify both the visible cue and programmatic state. Check selected content and whether another option still works. Check native disabled and aria-disabled separately. |
| Loading and error | Use inert fixtures for delay, failure and retry. Look for busy feedback, duplicates, preserved input, correct field association and readable text. |
| Dialog and recovery | Check entry focus, containment where expected, Escape, return focus and restored interaction. Repeat after correcting invalid input. |

- A style difference does not establish visibility. Open focus screenshots and verify contrast against actual surroundings. Inspect unvisited controls, loops, hidden menus and hover failures. Record when the Tab walk ended.
- Inspect potential text contrast below 4.5 to 1 for normal text or 3 to 1 for large text. The script flags simple solid foregrounds and backgrounds. Resolve gradients, transparency, imagery, decorative logos, inactive controls and other exceptions by hand. Record uncertain colours. Inspect non-text boundaries separately.
- For targets below 24 CSS pixels, inspect the full clickable label, spacing, inline placement and applicable exceptions. Test real activation on the safe demo. Avoid declaring a violation from one box dimension.
- Inspect new clipping after the spacing stress. Also try desktop reflow at 320 CSS pixels and increased text size using a desktop browser when available. The default narrow mobile profile alone cannot prove desktop zoom behavior.

Log each transition, profile, input, observation, proof and untested combination in `states.md`. Pass measured leads to `disprove`. This is a sampled review. A compliance claim requires a separate assessment.

References for interpretation include [focus visibility](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html), [contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [target spacing](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [text spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html) and [dialog behavior](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).
