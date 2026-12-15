# Design audit

[All categories](../) · [Browser setup](../../docs/design.md#browser-setup) · [Example finding](../../docs/design.md#example-finding)

Start with `/ask-design` in Claude Code or `$ask-design` in Codex. The other eight skills support the review.

## Install the design pack

```sh
npx skills add Basantbhat162/skills --skill ask-design find-position find-function find-states find-consistency find-motion find-slop disprove ui-measure
```

For a manual install, copy all nine skill folders side by side into your agent’s skills directory. Follow the [setup guide](../../docs/design.md) before your first audit.

## Inside the pack

| Skill | What it checks |
| --- | --- |
| [ask-design](ask-design/SKILL.md) | Coordinates the audit and compares coverage with previous runs |
| [find-position](find-position/SKILL.md) | Overlap, clipping, spacing, sticky bars and responsive breakpoints |
| [find-function](find-function/SKILL.md) | Task outcomes, delayed responses, press positions and recovery |
| [find-states](find-states/SKILL.md) | Keyboard focus, hover, contrast, error states and text spacing |
| [find-consistency](find-consistency/SKILL.md) | Alignment, typography, icons and spacing across similar components |
| [find-motion](find-motion/SKILL.md) | Load shifts, temporary overlap and reduced motion |
| [find-slop](find-slop/SKILL.md) | Visual hierarchy, repetitive copy and decoration against references |
| [disprove](disprove/SKILL.md) | Repeat evidence, competing explanations and false alarms |
| [ui-measure](ui-measure/SKILL.md) | Browser measurements, traces, screenshots and test coverage |
