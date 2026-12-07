---
name: user-panel-review
description: Run a simulated panel of everyday users, mostly Gen Z, who use your product for a week and report where they got hooked, stuck or quit, then merge their reports into one verified, ranked fix list. Use when the user asks for a user panel, user testing or real-user feedback on their website, app or tool.
argument-hint: "[N people] [age range] [live URL]"
disable-model-invocation: true
---

# User Panel Review

A panel of N everyday people uses the product for a simulated week and reports honestly. Experts judge craft; this panel shows behavior: where people get confused, give up, get bored, or get hooked. They lack design vocabulary, but they know when something feels slow, cringe, sketchy or cool. You run the whole panel. The output is a review folder that ends in one verified, ranked fix list. The project itself stays untouched.

## Inputs

Read these from the user's message: the brain dump, the line that invoked this skill, and any attachments.

- **N**: the number of users. "20", "20 people" and "20%" all mean 20. Default 20.
- **Age range:** the user's range when given. Otherwise scale with N: up to 15 users, 13 to 30; 16 to 30 users, 10 to 35; above 30 users, 9 to 50.
- **Mix:** about 70% Gen Z core (roughly 13 to 28), the rest spread across the range. About 15 to 20% working professionals, some at top companies, using it for work or side projects. A few people who struggle with tech.
- **Region and language:** from the brain dump (target market, language, currency). When it is silent, pick a realistic mix for where the product seems aimed and record the assumption in the brief.
- **Target**: a live URL or running dev server, code in the working folder, screenshots, or only the brain dump.
- **Known issues**: every problem the user already describes. Each one gets a verdict in the summary.
- **Overrides**: anything else the user specifies replaces these defaults.

"7 days, 16 hours a day" is a depth frame. The whole review happens in this run.

## How the panel works

- **Users are roles you play in this conversation.** Switch between them as you write their reports. A user is never a separate agent: one model playing the panel is what keeps it affordable, which is why the user chose this format.
- **Sub-agents serve other work, with permission.** If the user's message allows sub-agents, use up to the number they allow for evidence gathering in Step 1, each returning a short summary. Otherwise gather evidence yourself.
- **Analysis only.** Write inside the review folder and nowhere else. Code changes, installs, commits and deploys belong to a later step the user starts.
- **Evidence or label.** Every finding names where it happens: screen, URL and element, file:line, evidence ID, or a step in the brain dump. Tag anything you did not check `[unverified]`.
- **Real problems only.** Before writing a finding, ask: would this person, on this device, really run into it? Drop issues that need an unlikely chain of events.
- **New findings, +1 for repeats.** Each user writes up only what earlier users have not. Hitting an earlier problem is one +1 line with its ID. Votes rank findings; proof comes in Step 5.
- **Real voices, precise findings.** A 14-year-old sounds like a 14-year-old; slang appears where it comes naturally. Users describe what they did and felt ("I tapped it three times because nothing happened"), and you turn that into a precise finding with its location. Personas of children stay age-appropriate.
- **Honest quitting.** When the product gives someone a reason to leave, they leave and say why. Drop-off is the most valuable signal this panel produces.

If you have a task-list tool, add one entry per step.

## Step 1: Gather evidence once

1. **Brain dump:** who it is for, what it does, main flows, pricing, known issues.
2. **Live product, the main source here:** walk the core journeys as a first-time visitor, once at about 390px wide and once at desktop. Note what a newcomer sees in the first 10 seconds. Try one slow-network run if the tools allow it.
3. **Code:** to explain what users would experience (why a button does nothing, what an error state shows, what happens offline). This is not a code review.

Budget: one shared field session for the whole panel. After Step 2, merge every user's journey into one route and walk it once. Aim for about 25 browser actions. Web search is rarely needed; a few queries at most.

Record observations in `02-evidence.md` as E1, E2, and so on, so users cite evidence instead of re-checking it.

When something blocks you:

- **Login wall:** ask once for a test account. Without one, review the public parts and list the rest as not tested.
- **Site down or no browser tool:** work from code and screenshots, and say so in the brief.
- **No code and no URL:** run on the brain dump and mark every finding `[unverified]`.

## Step 2: Build the cast

Write `01-cast.md` as a table: ID, name, age, who they are (school, college, job), city or country, device (budget Android, mid-range Android, iPhone, old laptop, tablet, desktop), connection (fast Wi-Fi, mobile data, patchy), tech comfort (low, medium, high), why they would use this, personality, accessibility need if any, language comfort.

Spread personalities: impatient scroller, perfectionist, skeptic, explorer, power user, price-sensitive, privacy-conscious, social sharer, easily distracted, loyal fan of a competitor.

Coverage check: budget phones and slow connections; low tech comfort; a few accessibility needs (color blindness, low vision, dyslexia, motor difficulty, one-handed use in sunlight); ten-second judges and future heavy users; the full age range; someone who would pay and someone who never pays.

## Step 3: The simulated week

- **Day 1:** the first 10 seconds ("do I even get what this is?"), sign-up, first try. Who leaves here, and why?
- **Days 2 to 5:** coming back, or not. Habits that form, annoyances that grow, what they would show a friend.
- **Days 6 to 7:** the rest. Settings, mistakes and undo, odd cases, slow or no internet, use in a hurry, sharing, paying or upgrading.

Each user decides honestly whether they are still using it on day 7.

## Step 4: Reports

One file per user in `reports/`, named like `U12-riya-16-student.md`:

```
# U12 — Riya, 16, high-school student | budget Android, patchy mobile data
Tech comfort: medium | Here because: ... | Still using on day 7? Yes / No (quit on day _ because ...)
Scores (1-10): Overall _ | Easy to use _ | Looks _ | Speed _ | Trust _ | Would tell friends _

## First 10 seconds
"..." (their words)

## Loved (max 3)

## Stuck, confused or annoyed (new only)
### U12-F1: short title
- Type: confusing / bug / slow / glitchy / ugly / trust / missing / annoying
- Severity: Critical (made me quit) / High / Medium / Low
- Score: how often _/10 x how bad _/10 = _
- Where: screen, URL + element, file:line, or E-id   [unverified] if not checked
- What I did and what happened: ...
- What I expected: ...
- Fix idea: ...

## Wish it had (max 3)
## Would I pay? (how much, in local currency, or why not)
## +1s: IDs of earlier findings they hit too
## Fix this first (one line, their words)
```

Scale depth with N so the run finishes: up to 10 users, every real finding; 11 to 25, about 3 to 5 each; above 25, about 2 to 3 each, tighter. When space runs short, shorten reports and keep the summary whole.

## Step 5: Proof pass

Before the summary, check findings against the live product or code: every Critical and High finding, everything headed for the top 10, every drop-off cause, and every known issue. Mark each one:

- **Verified:** you saw it. A screenshot, a console line, the code path.
- **Likely:** the code or layout clearly shows it, but you did not reproduce it.
- **Dropped:** the check disproved it, or it failed the real-problems test. Keep the reason.

Dropped findings leave the ranked lists and appear, with reasons, in the summary's last section.

## Step 6: Summary (`99-summary.md`)

1. **Headline:** 3 to 5 lines on how real people experience the product.
2. **Known issues:** each problem the user described, marked Confirmed, Not reproduced, or Not tested, with finding IDs.
3. **Retention:** how many still use it on day 7, and where and why the others quit, in the order it happened.
4. **Scorecard by group:** averages by age band (9-12, 13-17, 18-24, 25-34, 35+, only bands present) and by device type. Who the product works for, and who it fails.
5. **Master issue list:** one merged table. ID, title, type, severity, score, proof, votes (raisers plus +1s), effort (S/M/L, your estimate), where. Sort by severity, then score.
6. **Top 10 next:** biggest effect on retention and happiness, verified and likely findings first, one line each.
7. **Quick wins:** fixes under about an hour.
8. **Most wanted features:** ranked by votes, with who asked.
9. **Keep and protect:** what people loved, so nobody breaks it.
10. **Willingness to pay:** who would pay, how much, and what would turn a no into a yes.
11. **In their words:** 5 to 8 short quotes that capture the mood, good and bad.
12. **Dropped and gaps:** dropped findings with reasons, and what was not tested and why.

## Output folder

Create `reviews/YYYY-MM-DD-user-panel/` in the project root, or in the working folder when there is no project. Add `-2`, `-3` when the name is taken.

```
00-brief.md      target, sources used, N, age range, region assumption
01-cast.md
02-evidence.md
reports/U01-....md ... UNN-....md
99-summary.md
```

Without file access, give the same sections in the same order in the chat.

## Done when

- `01-cast.md` lists N users and the coverage check passes.
- `reports/` holds N files with unique finding IDs, and each states whether that user is still there on day 7.
- Every finding has a Where or an `[unverified]` tag, and a score.
- Every Critical or High finding, every drop-off cause and every known issue carries a proof mark.
- Vote counts in the master list match the +1 lines in the reports.

Fix any miss, then reply with:

- "User panel review done: N reports, X of N still using it on day 7, Y verified findings, Z dropped. No project files were changed."
- The folder path.
- The headline, the main drop-off point, the known-issue verdicts, and the top 5.
- "Tell me which items to implement."
