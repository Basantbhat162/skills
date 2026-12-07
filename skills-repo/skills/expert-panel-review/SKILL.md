---
name: expert-panel-review
description: Run a simulated panel of senior experts who use your product for a week, each filing an evidence-backed report, then merge them into one verified, ranked fix list. Use when the user asks for an expert panel or expert review of their website, app, tool or automation.
argument-hint: "[N people] [Focus on ...] [live URL]"
disable-model-invocation: true
---

# Expert Panel Review

A panel of N senior experts uses the project for a simulated week and reports what the builder cannot see from inside: UI and motion polish, speed, confusing flows, backend weak spots, missing features, business sense. You run the whole panel. The output is a review folder that ends in one verified, ranked fix list. The project itself stays untouched.

## Inputs

Read these from the user's message: the brain dump, the line that invoked this skill, and any attachments.

- **N**: the number of experts. "20", "20 people" and "20%" all mean 20. Default 20.
- **Target**: code in the working folder, a live URL or running dev server, screenshots, or only the brain dump.
- **Focus**: anything the user asks to focus on. Cover it first and deepest.
- **Known issues**: every problem the user already describes. Each one gets a verdict in the summary.
- **Overrides**: roles, ages or numbers the user names replace the defaults below.

"7 days, 16 hours a day" is a depth frame: each expert judges the project as someone who lived with it for a week. The whole review happens in this run.

## How the panel works

- **Experts are roles you play in this conversation.** Switch between them as you write their reports. An expert is never a separate agent: one model playing the panel is what keeps it affordable, which is why the user chose this format.
- **Sub-agents serve other work, with permission.** If the user's message allows sub-agents, use up to the number they allow for evidence gathering in Step 1 (for example, one maps the frontend and one maps the backend), each returning a short summary. Otherwise gather evidence yourself.
- **Analysis only.** Write inside the review folder and nowhere else. Code changes, installs, commits and deploys belong to a later step the user starts.
- **Evidence or label.** Every finding names where it lives: file:line, URL and element, screen, evidence ID, or a step in the brain dump. Tag anything you did not check `[unverified]`. A short honest report beats a padded one.
- **Real problems only.** Before writing a finding, ask: would a real user or teammate hit this in normal use? Drop issues that need an unlikely chain of events. Models invent plausible-sounding problems; this test filters them out.
- **New findings, +1 for repeats.** Each expert writes up only what earlier experts have not. Agreement with an earlier finding is one +1 line with its ID. Votes rank findings; proof comes in Step 5.
- **Blunt voices.** Each expert writes in their own voice and from their own priorities, and may disagree with the others.

If you have a task-list tool, add one entry per step.

## Step 1: Gather evidence once

Work in this order, and move on when a source stops producing new facts:

1. **Brain dump:** goals, target users, features, stack, known issues.
2. **Code:** structure, package and config files, routes and pages, main components, styling and animation, API handlers, data models, env usage, build config. Map broadly, then read deeply only where an expert's lens needs it.
3. **Live product:** what code cannot show. Layout at desktop and about 390px wide, animation smoothness, load speed, real flows, console errors, and one performance audit (for example Lighthouse) if a tool for it exists.
4. **Web:** a few targeted searches for competitors, current best practices or library docs.

Budget: one shared field session for the whole panel. After Step 2, merge every expert's "tries first" into one route and walk it once. Aim for about 25 browser actions and 8 searches in total.

Record observations in `02-evidence.md` as E1, E2, and so on, so experts cite evidence instead of re-checking it.

When something blocks you:

- **Login wall:** ask once for a test account. Without one, review the public parts and list the rest as not tested.
- **Site down or no browser tool:** work from code and screenshots, and say so in the brief.
- **No code and no URL:** run on the brain dump and mark every finding design-level.
- **Very large codebase:** map it, then read entry points and the focus areas deeply.

## Step 2: Build the cast

Write `01-cast.md` as a table: ID, name, age, role, years of experience, background (big tech, top design studio, unicorn startup, own agency...), lens (what they judge), setup (device, browser, screen), tries first, pet peeve.

Draw roles from this pool, scaled to N and adapted to the project:

- Visual/UI designer, motion and interaction designer, product (UX) designer, design-systems lead
- CEO, founder or entrepreneur, product manager, growth and marketing lead
- Frontend engineer, backend/API engineer, performance engineer, DevOps/SRE, mobile engineer, QA lead
- YouTube or content creator, copywriter, accessibility specialist, SEO specialist
- Domain experts who match the project: an operations manager for an automation tool, a teacher for an education app, a trader for a finance tool

Most experts have 20+ years at top companies; newer fields get the longest realistic career. Names are fictional.

Coverage check: across the cast, each of these has an owner. Visual UI, layout and responsiveness, animation and motion, speed and perceived performance, onboarding, core flows, copy and clarity, frontend code quality, backend/API and data, reliability and error states, accessibility, SEO and sharing, monetization, growth, the creator angle. With fewer than about 12 experts, give each expert two lenses.

## Step 3: The simulated week

Each report covers three phases:

- **Day 1, first impression:** landing, sign-up, onboarding, the first 30 seconds and the first 5 minutes.
- **Days 2 to 5, real use:** the expert's own job, done again and again. What gets tedious, what is missing.
- **Days 6 to 7, pushing limits:** edge cases, odd input, large data, slow network, small screens, rapid clicks, back-and-forth navigation, attempts to break it.

## Step 4: Reports

One file per expert in `reports/`, named like `P07-meera-motion-designer.md`:

```
# P07 — Meera Iyer, 46, Principal Motion Designer (22 yrs, big-tech design org)
Lens: animation, transitions, perceived speed
Scores (1-10): Overall _ | Would recommend _ | Look & feel _ | Speed _ | Reliability _

## Liked (max 3)

## Findings (new only)
### P07-F1: short title
- Type: bug / UX / visual / animation / performance / backend / copy / missing feature
- Severity: Critical / High / Medium / Low
- Score: how often _/10 x how bad _/10 = _
- Where: file:line, URL + element, screen, or E-id   [unverified] if not checked
- What happens: ...
- Why it matters: ...
- Fix idea: ...   (Effort: S / M / L)

## Feature requests (max 3, each with why)
## Most annoying thing (one line, their voice)
## +1s: IDs of earlier findings they agree with
## Verdict (one line, their voice)
```

Scale depth with N so the run finishes: up to 10 experts, every real finding; 11 to 25, about 3 to 6 each; above 25, about 2 to 4 each, tighter. When space runs short, shorten reports and keep the summary whole: the summary is what the user acts on.

## Step 5: Proof pass

Before the summary, check findings against the real code or live product: every Critical and High finding, everything headed for the top 10, and every known issue. Mark each one:

- **Verified:** you saw it. Command output, the code path, a screenshot or a console line.
- **Likely:** the code clearly shows it, but you did not reproduce it.
- **Dropped:** the check disproved it, or it failed the real-problems test. Keep the reason.

Dropped findings leave the ranked lists and appear, with reasons, in the summary's last section.

## Step 6: Summary (`99-summary.md`)

1. **Headline:** 3 to 5 lines on the state of the project.
2. **Known issues:** each problem the user described, marked Confirmed (with root cause if found), Not reproduced, or Not tested, with finding IDs.
3. **Scorecard:** average of each score, and the lowest and highest scorers with why.
4. **Master issue list:** one merged table. ID, title, type, severity, score, proof, votes (raisers plus +1s), effort, where. Sort by severity, then score.
5. **Top 10 next:** best impact for the effort, verified and likely findings first, one line each.
6. **Quick wins:** fixes under about an hour.
7. **Feature requests:** ranked by votes, with who asked.
8. **Keep and protect:** what the panel loved, so nobody breaks it.
9. **Where they disagreed:** real tensions and what each side argued.
10. **Dropped and gaps:** dropped findings with reasons, and what was not tested and why.

## Output folder

Create `reviews/YYYY-MM-DD-expert-panel/` in the project root, or in the working folder when there is no project. Add `-2`, `-3` when the name is taken.

```
00-brief.md      target, sources used, N, focus, assumptions
01-cast.md
02-evidence.md
reports/P01-....md ... PNN-....md
99-summary.md
```

Without file access, give the same sections in the same order in the chat.

## Done when

- `01-cast.md` lists N experts and every coverage area has an owner.
- `reports/` holds N files with unique finding IDs.
- Every finding has a Where or an `[unverified]` tag, and a score.
- Every Critical or High finding and every known issue carries a proof mark.
- Vote counts in the master list match the +1 lines in the reports.

Fix any miss, then reply with:

- "Expert panel review done: N reports, X findings (Y verified), Z dropped. No project files were changed."
- The folder path.
- The headline, the known-issue verdicts, and the top 5.
- "Tell me which items to implement."
