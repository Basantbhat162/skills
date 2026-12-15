---
name: find-function
description: Use to find broken controls, wrong outcomes, form feedback problems, keyboard traps and delayed responses on an isolated web demo. Checks the full task after a click or tap and preserves repeat evidence. Find only.
---

# Find Function

Read `ui-measure` first. Work in a private run folder outside the product. Never edit the product, submit a form or use real data. Use a local demo with inert controls. Record any path requiring a live action as untested.

## Explore

1. Describe the expected result for each task. List each control, option, error and recovery path. Include enabled and disabled states, keyboard and touch, cancellation, re-opening and changes to related values.
2. Read the existing `interact.json` for each state or run `node "<UM>/scripts/interact.mjs" "<demo>" --out "<run>"`. Repeat with `--state` for each setup. Use `--tab-phones` when testing a keyboard with phone profiles. Record inventory, tapped, skipped, remaining, Tab stops and why the walk stopped. Inspect skipped items individually. Links and fields can be geometry-only.
3. Treat the exploratory sweep as leads. Focus, network attempts, a changed attribute or an animation cannot prove a task worked. A timeout is a lower bound. Check selected controls, delayed responses, denied requests and hidden copies before calling something dead.

## Prove the outcome

Author flows according to `ui-measure`. After each meaningful action check the required user-visible change. If choosing an option changes a summary, verify both the selected option and the exact summary. Check that an unrelated value stayed unchanged. On a safe demo check empty, invalid and corrected input, error text near the right field, focus, recovery and cancellation. Test Escape, Tab, Shift+Tab and focus restoration on dialogs.

For a validation-sensitive action, focus the field first. Use `points` on the next tap. Read the before and after screenshots alongside the press coordinates, element top, focus loss, release target and click. If pressing the upper edge fails while the centre works, preserve both comparisons. Never retry by forcing a click or moving to the new centre.

```text
node "<UM>/scripts/flow.mjs" "<demo>" --steps "<run>/choose.json" --devices iphone,tablet,laptop --out "<run>/choose"
```

Compare both fresh attempts at the same point. Record expected result, first divergence, time waited, device, starting state and evidence per attempt in `function.md`. A missing selector, failed prerequisite, unsupported step or blocked dependency gets a coverage gap. Investigate one-off results as intermittent. Send all candidates to `disprove`.
