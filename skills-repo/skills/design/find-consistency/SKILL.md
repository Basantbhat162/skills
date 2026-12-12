---
name: find-consistency
description: Use for design consistency checks across repeated cards, controls, icons, typography, borders, spacing, radii and fine alignment on a web demo. Separates measured outliers from intended variants. Find only.
---

# Find Consistency

Read `ui-measure`. Keep evidence outside the project. Never change the product. Use the coordinated report or run `node "<UM>/scripts/review.mjs" "<demo>" --passes consistency --devices iphone,tablet,laptop --out "<run>/peers"` on an isolated demo.

1. Choose true peers. Match component role, container, density, state, content length and breakpoint. Separate featured cards, disabled rows, different icon families, different interaction states and intentionally constrained reading columns.
2. Inspect `review.json`. The script groups visible siblings sharing tag, classes, role and selected state attributes. A strict majority of three or more peers establishes a comparison. In a vertical stack an edge must differ by more than one CSS pixel to be flagged. It also compares typography, colour, borders, corner radius, padding, gap and image or SVG dimensions.
3. Review ungrouped components by eye. Cross-container, two-item and differently named variants need a manual comparison. Check line endings, outline weight, optical icon size and fill, baseline alignment, button insets, last rows and headings relative to their own content. Look for the same issue at 999 and 1000 px and on short screens.
4. Measure both sides with `measure.mjs` and capture the pair in the same state. Use an approved reference when available. Show the reference element, its size, the observed element, the difference and the number of matching peers. Retain fractional values. Compare a nearby passing width.

Record a single entry per underlying difference in `consistency.md`. A 3 px indent alongside two aligned rows is a measurable outlier. Its importance depends on intent and legibility. Keep it under **Your call** unless it breaks a documented requirement or has a repeated user impact. Send candidates to `disprove`.
