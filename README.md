# Product review skills for Claude Code and Codex

Find layout bugs, test a user journey, or review the evidence behind a release decision. These **12 agent skills** give you four ways to start. Each review leaves your product files untouched.

[Install](#install) · [Browse all 12 skills](skills/) · [Design audit guide](docs/design.md) · [Panel guide](docs/panels.md) · [MIT license](LICENSE)

## Choose a review

| What do you want to know? | Start with | What you get |
| --- | --- | --- |
| Does the page work across screen sizes? | [`/ask-design`](skills/design/ask-design/) | One UI audit with screenshots, measurements and missed test cases |
| What could block this release? | [`/expert-panel-review`](skills/product-review/expert-panel-review/) | Prioritized findings across UX, accessibility, performance and engineering |
| Where do people struggle with a task? | [`/user-panel-review`](skills/user-research/user-panel-review/) | A walkthrough that separates observed friction from hypotheses to test |
| What do our security records support? | [`/security-panel-review`](skills/security/security-panel-review/) | An offline review of supplied, sanitized evidence and open questions |

## Install

[Design](skills/design/) · [Product review](skills/product-review/) · [Security](skills/security/) · [User research](skills/user-research/)

With Node.js installed, run this from your project and choose the skills you want.

```sh
npx skills add Basantbhat162/skills
```

**For design audits**, select all [nine design skills](skills/design/). **For a panel**, select just that panel. To preview the catalog without installing anything, add `--list`.

For security only, run `npx skills add Basantbhat162/skills --skill security-panel-review`.

Prefer a manual install? Open a [category](skills/) and copy the individual folders containing `SKILL.md` into `.claude/skills/` for Claude Code or `.agents/skills/` for Codex. Keep them side by side. The design checks also need [Playwright and a Chromium browser](docs/design.md#browser-setup).

## Try it in your current chat

If Claude Code already knows which local demo you’re working on, type one command.

```text
/ask-design
```

In Codex, use `$ask-design`. If the target is unclear, include the path to your demo. The skill coordinates the other eight design skills and produces one report.

> **Example from the [test page](skills/design/ui-measure/fixtures/review.html)**
>
> A validation message moved a 48 px button down by 18 px during a press. Presses near the top missed on both phone and laptop profiles. The centre and lower presses worked. Testing only the centre would have missed the bug.

For a product review, start with a decision and whatever evidence you have.

```text
/expert-panel-review Can we ship this version? Check the attached keyboard test results.
/user-panel-review Where did new users get stuck in these onboarding notes?
/security-panel-review Compare our policy with the sanitized release records.
```

## How to read the results

- **Design audits** distinguish reproduced failures, intermittent behavior and visual preferences. Use an isolated local demo for interactions. Public URLs get passive checks. Browser emulation leaves real-device testing open.
- **Panels** use one agent to simulate 20 perspectives by default. The roles help organize questions. Claims about actual users require real observations.
- **Rechecks** compare earlier findings with fresh evidence. Missing screens, states or tasks stay visible in the report.

[Sample audit finding](docs/design.md#example-finding) · [Panel evaluation cases](tests/panels/cases.md) · [Credits](docs/panels.md#credits)
