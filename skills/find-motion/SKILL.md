---
name: find-motion
description: Use to investigate page-load shifts, moving controls, temporary overlap, unexpected scrolling, animation during interaction and reduced-motion differences on a web demo. Find only.
---

# Find Motion

Read `ui-measure`. Never edit the product. Restrict actions to isolated demos using inert controls. Keep recordings and traces private.

## Load and interaction are separate tests

- Use `shift.mjs` or read `shift.json`. Compare two new and two returning loads for each profile. Inspect the moved element, timestamp, direction, displacement and both screenshots. Distinguish an element changing inside a reserved slot from moving its neighbours. Report file and network conditions. The local sum is a diagnostic, never field CLS.
- Trace interactions on an isolated demo. Write a short flow ending in a verifiable outcome. Include opening, closing, selecting, filtering and validation as applicable. Choose stable selectors for the trigger, the changing region and a neighbouring control. Include a wait for longer transitions.

```text
node "<UM>/scripts/review.mjs" "<demo>" --passes motion --steps "<run>/choose.json" --watch "#trigger,#panel,#next" --devices iphone,laptop --out "<run>/motion"
```

Compare the normal and reduced-motion traces from fresh profiles. Each trace samples watched rectangles in document coordinates and scroll position during the task. Check for transient intersection, moving targets, unexpected scrolling, focus loss and motion retained under reduced preference. Correlate event times and step screenshots. The browser can skip frames. Removed nodes, late insertions, missing watched elements and the 30-second recording limit leave gaps. For newly created content, watch an existing wrapper and inspect its final state separately.

Re-run the same task in a fresh folder before reporting it. A preference comparison alone is not a repeat. Inspect the same input without the suspected trigger. Reject intentional expansion, scrolling requested by the flow, carousel changes and temporary overlaps behind opaque layers unless the effect actually blocks use. For a missed activation, use `find-function` and the press event trace. Inspect looping motion, pause controls and distracting effects manually.

Write `motion.md` with the action, profile, condition, first affected time, magnitude, evidence paths, repeat outcome and what remained unobserved. Send measured effects to `disprove`. Retained movement by itself remains advisory.
