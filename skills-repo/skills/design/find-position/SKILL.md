---
name: find-position
description: Use for layout and position checks on web pages and local HTML demos. Measures overlap, clipped text, sticky bars, wrapping, responsive edges, collapsed spacing and load movement. Find only.
---

# Find Position

Read `ui-measure`. Never change the product. Use a private run folder outside the project. Inspect a supplied URL passively. Only use state steps on an isolated demo.

## Measure each layout

1. Before the run, note the intended columns, aligned edges, sticky areas, essential labels and controls in `position-expected.md`. List the loaded view, each option, expanded menus and errors, and extremes of real text length. Label synthetic text separately.
2. Read existing audit output or run the following commands sequentially. Keep the default sizes for a full review. Include 999 and 1000 px, 1366×657 and 1366×768, and both sides of observed layout changes. Include explicit widths when a stylesheet or container boundary could not be read.

   ```text
   node "<UM>/scripts/layout.mjs" "<target>" --out "<run>/layout" --state "<run>/open.json,<run>/long.json"
   node "<UM>/scripts/shift.mjs" "<target>" --out "<run>/shift"
   ```
3. Compare directly observed widths and heights with the requested ones. Check state setup and asset readiness before trusting the geometry. Open full pages and every tile of long pages, especially sticky footers and the last row. Compare the same state across sizes and read the first and second run measurements.
4. Inspect text clipping, horizontal overflow, overlaps, stretched images, short labels wrapping, empty final rows, dividers, one tall card stretching its peers, button insets, icons, badges, baselines and optical balance. Compare heading-to-field or text spacing in both directions. Check whether a small mobile gap disappears or grows at desktop widths. Match like content, font size and line height. Measure an adjacent width to localize the change.
5. Try top, middle, bottom and nested scroll positions. Compare pointer and keyboard reachability. A tall sticky box or a clipped edge alone cannot establish that a control is lost. Inspect `reachableAt` and the state after the sticky section releases. Check jump links and focus after scrolling settles. Compare new and returning loads with `find-motion`.
6. Verify a visual suspicion with `node "<UM>/scripts/measure.mjs" "<target>" --sel ".heading" --sel ".field" --widths 390,1366x657 --shot "<run>/gap.png"`. Supply the same state, hidden selectors and scroll position. Compare the relevant edges and preserve fractional values.

Record each observation in `position.md` with ID, state, size, element, gap or overlap, user effect and proof paths. Keep small aesthetic differences and intended wrapping under **Your call**. Use `find-consistency` for peer comparisons. List partial images and unmatched sizes. Send each candidate to `disprove`. Recheck earlier claims against matching conditions in a fresh folder.
