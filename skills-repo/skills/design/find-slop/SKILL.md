---
name: find-slop
description: Use for a human visual review of generic-looking web design, repetitive copy, distracting decoration, inconsistent icons or weak hierarchy. Compares matched screenshots and owner references. Never assigns an AI score or edits the product.
---

# Find Slop

Read `ui-measure`. Keep reference images and observations in the private run folder. Never edit the product. Use existing screenshots or `node "<UM>/scripts/review.mjs" "<demo>" --passes slop --devices iphone,tablet,laptop --out "<run>/visual"` on a safe demo. For passive external reviews use existing layout screenshots. The script only captures images and checks adjacent repeated headings. The visual comparison is your responsibility.

1. Establish the page's main task, audience and any approved examples. Match viewport, zoom, theme, loaded fonts, content and state. If no reference is supplied, use the page's own repeated components as a weaker comparison. Record how that limits confidence.
2. Inspect the first screen, full page, choices, errors and bottom at phone and desktop sizes. Start with the task. Identify what draws attention first, what seems interactive, which information competes with the next action, and where spacing groups unrelated things together.
3. Check for a visible box behind a transparent logo, inconsistent icon strokes, mismatched illustration styles, redundant badges, repeated heading text, unnecessary nested containers and decoration that competes with content. Check whether repetition, branding or a selected state explains each difference.
4. Compare the same region with the reference. Record what differs, why a person might care and a credible alternative explanation. A repeated title may be useful in a sticky context. A heavier outline may show selection. Avoid guessing how the page was made.

Write the strongest distinct observations in `visual.md`. Each needs the region, state, screenshot, matched example if available and a short explanation. Keep them under **Your call**. Never claim a score, authorship or verified usability problem from taste. Route measurable clipping, failed interactions or incorrect content to the relevant skill and `disprove`. If no image could be inspected, mark this review untested.
