# Running a design audit

[All skills](../skills/) · [Browser tool reference](../skills/design/ui-measure/SKILL.md) · [Panel reviews](panels.md)

## Browser setup

Install the [nine design skills](../skills/design/) together. With a local checkout, run these commands from the repository root, one at a time.

```sh
node skills/design/ui-measure/scripts/setup.mjs
node skills/design/ui-measure/scripts/selftest.mjs
```

Setup checks Node.js, Playwright and Chrome, Edge or Chromium. If anything is missing, follow the setup output and run it again. The self-test uses local fixtures and should finish with `PASS`. It checks the original 30 planted cases and 22 additional regression checks.

## First review

Use a trusted local demo with fake data and inert actions. Keep the report outside the repository. Avoid live submissions, payments and account changes. For a public URL, limit the review to passive layout and load observations.

In a Claude Code chat that already identifies the demo, use `/ask-design`. In Codex use `$ask-design`. You can also give the target directly.

```text
/ask-design ./demo/index.html
```

The agent plans states and tasks, runs browser checks, inspects screenshots and challenges suspected failures. The automated output includes `audit.json` for coverage and `EVIDENCE.md` for links to individual runs. Start with the agent’s `REPORT.md` for conclusions.

## Example finding

**A validation message moves the button before the press completes.**

| Starting condition | Upper quarter | Centre | Lower quarter |
| --- | --- | --- | --- |
| Validation inserts an 18 px message | Missed 4 of 4 | Worked 4 of 4 | Worked 4 of 4 |
| Button position stays stable | Worked 4 of 4 | Worked 4 of 4 | Worked 4 of 4 |

The [regression test](../skills/design/ui-measure/scripts/regression.mjs) repeats each press twice on each of two Chromium profiles. The [fixture](../skills/design/ui-measure/fixtures/review.html) is synthetic. This example demonstrates why the report includes press location, the actual outcome and a stable comparison.

## Recheck

Attach the previous report and its `audit.json`, identify the updated demo and run `/ask-design` again. Check the list of missing cases before treating an earlier issue as cleared.

If fonts, images or scripts failed to load, review the asset status first. A different render can change the measurements. Visual taste requires human judgment, and Chromium profiles cannot establish behavior on physical devices or Safari.
