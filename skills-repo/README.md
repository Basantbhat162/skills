# Panel Review and Design Check Skills

Two sets of open-source [Agent Skills](https://agentskills.io) for Claude Code, Codex, ChatGPT, and any agent that loads `SKILL.md` files:

- **Panel reviews:** put a panel of 20+ distinct people in front of your product: senior experts, everyday users, or red teamers. One agent plays every one of them, each files a report, and you get back one verified, ranked fix list.
- **Design check:** open your page in a real browser at phone, tablet and computer sizes, use it like a person, and get back only the UI problems that were proven twice, each with a screenshot. Find-only: it never edits your code. [Jump to it](#design-check-find-only).

## The panel skills

| Skill | The panel | Run it |
|---|---|---|
| [`expert-panel-review`](skills/expert-panel-review/SKILL.md) | Senior designers, engineers, founders, PMs and creators with 20+ years at top companies | While building, to catch UI, motion, speed, backend and feature gaps |
| [`user-panel-review`](skills/user-panel-review/SKILL.md) | Everyday users, mostly Gen Z, ages 9 to 50, on real devices and real connections | Before or after launch, to see where people get hooked, stuck or quit |
| [`security-panel-review`](skills/security-panel-review/SKILL.md) | Red teamers, bug bounty hunters and certified pentesters, under rules of engagement | Before launch or after big changes, on a project you own |

## Install

Requires Node.js. Run from your project, or add `-g` to install globally:

```bash
npx skills add Basantbhat162/skills                                   # pick from the list
npx skills add Basantbhat162/skills --skill expert-panel-review -a claude-code
```

Or copy any `skills/<name>/` folder into your agent's skills folder:

| Agent | Folder |
|---|---|
| Claude Code | `~/.claude/skills/<name>/` |
| Codex | `~/.agents/skills/<name>/` |
| Claude (web, desktop, mobile) | Zip the folder, then **Customize > Skills > + > Create skill > Upload a skill** |
| ChatGPT on the web | Paste the `SKILL.md` text under your prompt |

## Use

The panels are manual skills: a 20-person panel is a big run, so it only starts when you call it. Put the command on the first line and your brain dump under it.

```text
/expert-panel-review 20 people. Focus on checkout speed and the mobile menu. Live: https://example.com

<your brain dump: what the product is, who it's for, what's bugging you>
```

```text
/user-panel-review 30 people, age 10-35
/security-panel-review 30 people. I own https://example.com, code is in this repo.
```

In Codex, start with `$` instead of `/`. Run one panel at a time, and give it a live URL or the code when you have them: evidence is what makes the findings real.

## What you get

```text
reviews/2026-12-07-expert-panel/
├── 00-brief.md       target, sources, assumptions
├── 01-cast.md        who is on the panel and what each one owns
├── 02-evidence.md    everything observed, as E1, E2, ...
├── reports/          one report per person
└── 99-summary.md     known-issue verdicts, ranked master list, top 10, quick wins, what was dropped and why
```

The panel only writes inside `reviews/`. Your code stays untouched until you pick what to implement.

## How it works

- **One agent, many roles.** Every panelist is a role the agent plays in one conversation, not a separate sub-agent, so a 20-person panel costs a fraction of 20 agents. Sub-agents are used only for evidence gathering, and only when you allow them.
- **Evidence once, cited by ID.** One shared field session (code, live product, a few searches) feeds the whole panel. Findings point at `file:line`, a URL and element, or an evidence ID.
- **Cast first, with a coverage check.** Every area has an owner before anyone writes. Each panelist writes up only new findings; agreeing with an earlier one is a +1 vote.
- **Real problems only.** Each finding has to pass a simple test: would a real user, teammate or attacker actually hit this? Plausible-sounding problems that need an unlikely chain of events are dropped.
- **Proof pass.** Before the summary, every serious finding and everything in the top 10 is re-checked against the real code or product: Verified, Likely, or Dropped. Drop reasons are published, not hidden.
- **Your known issues get verdicts.** Every problem you already described comes back Confirmed, Not reproduced, or Not tested.
- **Ranked by severity, then by how often × how bad.** Votes rank findings; only the proof pass proves them.
- **A done-when checklist.** The run ends only when report counts, IDs, proof marks and vote totals all check out.

The security panel adds rules of engagement: your own project only, test accounts, no load or brute-force testing, minimal safe proofs, and redacted secrets. Its reports are a map for attackers, so keep `reviews/` out of public repos.

## Honest limits

- The panel is one model imagining many people. It shares one model's blind spots. Before a big launch, watch 3 to 5 real people use your product.
- Without code or a live URL, a panel can only review your description, and it labels its findings that way.
- Past about 20 well-chosen panelists, extra people mostly add votes, not new findings.

## Design check (find-only)

You type one command; it measures your page in a real browser, looks at the screenshots, tries every problem again on a fresh page, and reports only what survives.

| Skill | What it does |
|---|---|
| [`ask-design`](skills/design/ask-design/SKILL.md) | The full check. Type `/ask-design`, or ask your agent for a design check. Plans the check, runs the passes below, re-checks earlier problems after a fix, and writes one plain-language report. |
| [`find-position`](skills/design/find-position/SKILL.md) | Overlap, cut-off text, sideways scroll, sticky headers and bars covering content, cards and icons off centre, labels that wrap, rows and columns out of line, uneven space around lines, stretched cards, headings drifting from their text, content that jumps while loading. Every common size from 320 to 1920 wide, and every state you list. |
| [`find-function`](skills/design/find-function/SKILL.md) | Buttons that do nothing, controls hidden under something, keyboard focus out of sight, menus or search screens left open, forms that fail without saying why. |
| [`disprove`](skills/design/disprove/SKILL.md) | Tries to prove every finding wrong before it is reported: fresh-page re-check, fresh look at the screenshot, a list of known look-alikes. |
| [`ui-measure`](skills/design/ui-measure/SKILL.md) | The measuring scripts the others use (Node + Playwright, with your installed Chrome or Edge). |

Install all five together:

```bash
npx skills add Basantbhat162/skills --skill ask-design --skill find-position --skill find-function --skill disprove --skill ui-measure
```

The first run checks for Node 18+, Playwright and a browser, and prints the one install line it needs (`npm install --prefix ~/.cache/ui-measure playwright-core`). Then:

```text
/ask-design https://example.com
/ask-design ./demo/index.html   The sticky buy bar covers the cards on my phone. Live: https://example.com/product
/ask-design ./demo/index.html   I fixed the problems in design-review/2026-01-10-index/REPORT.md. Check them again.
```

You get `design-review/<date>-<page>/REPORT.md`:
- **real problems**, each with who meets it, how to see it yourself, the numbers and a screenshot;
- **your call:** measured facts that may be taste;
- **checked and working;**
- **thrown out**, with reasons;
- **not tested.**

**Safety:**
- the checks only look: every request other than a GET is blocked, so nothing is submitted, bought or sent;
- the page is kept from navigating away;
- nothing is written outside `design-review/`.

**How it is tested:**
- `node skills/design/ui-measure/scripts/selftest.mjs` runs the scripts on a page with 30 planted bugs and 51 look-alikes that are fine. It passes only if all 30 bugs are found, no look-alike lands among the proven problems, and the 18 look-alikes built for the newest checks are not reported by those checks at all.
- On a real shop page, about 450 warnings from raw layout tools held 4 real problems. This pack found those 4 with no false alarms after its re-checks.
- The position checks were built from 26 real problems found by hand on a product page redesign, and run on public sites (Stripe, GitHub, Shopify, Linear) to keep their noise low.

**Honest limits:**
- This version checks layout and function only. Hover states, consistency of spacing and type, AI-looking design and motion are planned, not included.
- It measures in Chromium. Safari and real devices can differ.
- It needs an agent that can run commands on your computer, such as Claude Code or the Codex CLI. Chat-only apps can't open the browser.
- It was tested on Windows with Chrome. The scripts are plain Node and should run the same on macOS and Linux, but they haven't been run there yet.
- Pages behind a login are mostly out of reach.
- A full run takes about 15 to 45 minutes, depending on page size and how many states you list. The layout sweep alone is about 4 minutes per state.

## Layout

```text
skills/<name>/SKILL.md                    instructions, with name + description frontmatter
skills/<name>/agents/openai.yaml          Codex display name, and whether it can start on its own
skills/design/<name>/                     the design check skills (installed as plain skill folders)
skills/design/ui-measure/scripts/         measuring scripts; fixtures/ holds the self-test page
```

## Credits

Built on ideas from skills I admire:
[`total-review`](https://github.com/davidondrej/skills/tree/main/skills/total-review) and [`larp-detector`](https://github.com/davidondrej/skills/tree/main/skills/larp-detector) by David Ondrej,
[`interrogate`](https://github.com/cursor/plugins/tree/main/pstack/skills/interrogate) and [`swarm`](https://github.com/cursor/plugins/tree/main/pstack/skills/swarm) from pstack,
`ui-audit` by [pushbuild](https://github.com/pushbuild/design-review) (its `uiaudit.js` check is vendored, MIT, with changes marked), [`snug`](https://github.com/creynir/snug) for its false-alarm filters,
and the skill-writing guidance in [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) by Matt Pocock and [`effective-agent-skills`](https://github.com/davidondrej/skills/tree/main/skills/effective-agent-skills) by David Ondrej.

## License

[MIT](LICENSE)
