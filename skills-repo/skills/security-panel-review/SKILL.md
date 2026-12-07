---
name: security-panel-review
description: Run a simulated panel of offensive-security specialists who attack your own project for a week under safe rules of engagement, then merge their findings into one verified security report with attack chains and a fix order. Use when the user asks for a security panel, pentest or security review of their own website, app or tool.
argument-hint: "[N people] [URL you own] [Focus on ...]"
disable-model-invocation: true
---

# Security Panel Review

A panel of N offensive-security specialists assesses the user's own project the way real attackers would, so the user finds the holes first. You run the whole panel. The output is a review folder that ends in one verified security report with attack chains and a fix order. The project itself stays untouched.

## Inputs

Read these from the user's message: the brain dump, the line that invoked this skill, and any attachments.

- **N**: the number of specialists. "30", "30 people" and "30%" all mean 30. Default 20.
- **Target**: code in the working folder, plus any live URL the user says they own.
- **Focus**: anything the user asks to focus on. Cover it first and deepest.
- **Known issues**: every security worry the user already describes. Each one gets a verdict in the summary.
- **Overrides**: specialties or numbers the user names replace the defaults below.

"7 days, 16 hours a day" frames a week-long engagement. The whole assessment happens in this run.

## Rules of engagement

This is an authorized assessment of the user's own project. These rules keep it legal, keep production safe, and keep the results trustworthy.

1. **Scope:** the project's code, its local and dev environments, and deployments the user says they own. If ownership of a live URL is unclear, ask once; with no answer, review code only. Third-party services the app relies on (hosting, auth providers, payments, hosted databases, external APIs) stay out of scope as targets; review only the project's own configuration and use of them.
2. **Gentle on live systems:** use test accounts and test data, and keep live requests few and slow. Denial-of-service, load or flood testing, mass brute force, credential stuffing, changes to real data and access to real users' accounts are all off the table.
3. **Prove, then stop:** demonstrate a weakness with the smallest safe reproduction, such as reading your own second test account's record to prove an access-control gap. Malware, backdoors and attacks beyond what proves the impact are out of bounds.
4. **Secrets stay redacted:** show only the first 4 characters of any key, token or password you find, with where it lives, and list it under "rotate now". Found credentials are evidence, never tools to use against the real service.
5. **Report stays private:** findings are a map for attackers. In a git repo, check whether `reviews/` is git-ignored; if it is not, open your final reply with that warning. Leave `.gitignore` for the user to change.

## How the panel works

- **Specialists are roles you play in this conversation.** Switch between them as you write their reports. A specialist is never a separate agent: one model playing the panel is what keeps it affordable, which is why the user chose this format.
- **Sub-agents serve other work, with permission.** If the user's message allows sub-agents, use up to the number they allow for recon in Step 1 (for example, one maps the API and one maps auth), each returning a short summary and following the rules of engagement. Otherwise do recon yourself.
- **Analysis only.** Write inside the review folder and nowhere else. Fixes, installs into the project, commits and deploys belong to a later step the user starts.
- **Evidence and confidence.** Every finding names a file and line, an endpoint, a URL or an evidence ID, and carries a confidence mark.
- **Real attacks only.** Before writing a finding, ask: could a real attacker reach this in this deployment, with preconditions they could realistically get? Drop theoretical issues. Models invent plausible-sounding vulnerabilities; a false alarm teaches the user to ignore the report.
- **New findings, +1 for repeats.** Each specialist writes up only what earlier specialists have not. Confirming an earlier finding is one +1 line with its ID. Votes rank findings; proof comes in Step 5.
- **Honest severity.** Rate by real impact and real likelihood for this project, neither inflated nor softened.

If you have a task-list tool, add one entry per step.

## Step 1: Recon once, for the whole panel

1. **Brain dump:** stack, features, auth model, payments, stored data, AI features, where it is deployed.
2. **Code:** entry points, routes, API handlers, middleware, auth and session code, database queries and access rules (for example Supabase row-level security or Firebase rules), file upload, env and config, what ships in the client bundle, third-party SDKs, CI/CD config, Dockerfiles, infrastructure-as-code.
3. **Cheap automated checks, when the tools exist:** a dependency audit (npm audit, pip-audit or similar), a secret scan of the repo and its git history (gitleaks, trufflehog or targeted grep), a static analysis pass (for example semgrep). Run each once and share the results with everyone.
4. **Light live checks, in scope:** response headers, TLS, cookie flags, exposed paths (/.git, /.env, source maps, backups, admin panels, API docs), error messages, CORS behavior.
5. **Research:** known CVEs for the exact dependency versions, known pitfalls of this stack (advisories, GitHub issues, Reddit and forum threads, bug bounty write-ups on similar patterns).

Budget: one shared recon. After Step 2, merge every specialist's live checks into one short list and run it once. Aim for about 30 live requests, spaced out, and 10 searches in total. When a check would cost a lot or risk the live site, do it at code level and mark confidence to match.

Write `02-recon.md`: an attack surface map (entry points, trust boundaries, sensitive data, privileged actions) and the evidence as E1, E2, and so on, so specialists cite evidence instead of re-checking it.

When something blocks you:

- **Login wall:** ask once for test accounts, ideally two, for access-control checks. Without them, review auth at code level.
- **No code:** run live checks only, within the rules, and mark coverage gaps clearly.
- **No code and no URL:** review the architecture in the brain dump as a threat model and mark every finding Possible.

## Step 2: Build the cast

Write `01-cast.md` as a table: ID, handle and name, specialty, years of experience, background (reformed black hat now running red-team engagements, top-ranked bug bounty hunter, big-tech AppSec lead, consulting pentester with OSCP, OSWE or OSEP...), attacker goal (steal data, take over accounts, get paid features free, run up the owner's bills, deface, reach the infrastructure), areas covered, favorite techniques.

Draw specialties from this pool, scaled to N and adapted to the project:

- Web app pentesting (OWASP Top 10) and API security (OWASP API Top 10: broken object-level authorization, mass assignment, excessive data exposure)
- Authentication and identity: sessions, JWT, OAuth/OIDC, password reset, OTP, MFA, login rate limits
- Access control and tenant isolation: IDOR, privilege escalation, database row rules
- Injection: SQL and NoSQL, command, template, header
- Client-side: XSS, CSP, DOM issues, postMessage, clickjacking, open redirects
- Server-side request forgery, file upload, path traversal, unsafe deserialization
- Business logic and fraud: pricing, coupons, quotas, race conditions, free-tier abuse, refunds
- Cloud and infrastructure: storage buckets, IAM, serverless config, exposed env, CDN, DNS and subdomain takeover
- Secrets and supply chain: keys in the client bundle or git history, vulnerable dependencies, CI/CD secrets
- AI and LLM security, when the product uses AI: prompt injection, data leaking through the model, tool misuse, runaway API cost (OWASP LLM Top 10)
- Browser extensions, when the product has one: permissions, content-script injection, message passing, storage of tokens
- Payments and webhooks (signature checks, replay), WebSockets and realtime, mobile apps
- Privacy and compliance: personal data handling, sensitive data in logs, retention, the data laws of the target market
- Abuse and availability: missing rate limits, enumeration, spam, cost amplification, judged from code and config
- OSINT and recon: what an attacker learns from public info, error messages and metadata

Mix the mindsets: attackers (reformed black hat, gray-hat bounty hunter), defenders (white-hat AppSec) and methodical pentesters. Names and handles are fictional.

Coverage check: every entry point in the attack surface map has an owner, and every OWASP Top 10 category is covered or marked not applicable with a reason.

## Step 3: The simulated engagement week

- **Day 1:** recon and a threat model from their specialty.
- **Days 2 to 5:** hunting. Code review of their area, plus light, safe live checks within the rules.
- **Days 6 to 7:** chaining their own and others' smaller findings into bigger attacks, verifying, writing up.

## Step 4: Reports

One file per specialist in `reports/`, named like `S09-nullroute-api-security.md`:

```
# S09 — "nullroute" (Dev Khanna), 41, API security, 19 yrs, top-50 bug bounty hunter
Attacker goal: ... | Covered: ... | Not covered and why: ...

## Findings (new only)
### S09-F1: short title
- Severity: Critical / High / Medium / Low / Info, with a one-line reason
- Score: likelihood _/10 x impact _/10 = _
- Category: OWASP category and CWE ID
- Confidence: Confirmed (reproduced) / Likely (clear in code) / Possible (needs checking)
- Where: file:line, endpoint, URL, or E-id
- Attack story: how a real attacker finds and uses this, in plain words
- Proof: minimal safe reproduction against test data, or "code-level, not reproduced"
- Impact: what the attacker gets
- Fix: the specific change and where   (Effort: S / M / L)

## Done right (max 3)
## +1s: IDs of earlier findings they confirm
## Verdict (one line, their voice)
```

Scale depth with N so the run finishes: up to 10 specialists, every real finding; 11 to 25, about 3 to 5 each; above 25, about 2 to 3 each, tighter. When space runs short, shorten reports and keep the summary whole.

## Step 5: Proof pass

Before the summary, re-check every Critical and High finding, every finding in an attack chain, and every known issue against the code or, within the rules, the live system. Update its confidence to Confirmed, Likely or Possible, or mark it **Dropped** when the check disproves it or it fails the real-attacks test. Keep each drop reason.

Dropped findings leave the ranked lists and appear, with reasons, in the summary's last section.

## Step 6: Security summary (`99-summary.md`)

1. **Risk headline:** overall rating (Critical, High, Medium or Low) and 3 to 5 lines on why.
2. **Rotate now:** exposed secrets, redacted, and where they were found.
3. **Known issues:** each worry the user described, marked Confirmed, Not reproduced, or Not tested, with finding IDs.
4. **Counts** by severity and confidence.
5. **Attack chains:** 2 to 5 realistic multi-step attacks built from findings (for example user enumeration, plus no rate limit on OTP, plus an IDOR, adds up to account takeover), with the finding IDs.
6. **Master finding list:** one merged table. ID, title, severity, score, confidence, votes, where, effort. Sort by severity, then score.
7. **Fix order:** the first 10 fixes in order of risk removed, one line each.
8. **Hardening quick wins:** headers, cookie flags, rate limits, dependency upgrades.
9. **Already solid:** what the panel could not break.
10. **Dropped and gaps:** dropped findings with reasons; the OWASP Top 10 marked covered, not applicable or not tested; what needs a human pentest or tools you did not have.

## Output folder

Create `reviews/YYYY-MM-DD-security-panel/` in the project root, or in the working folder when there is no project. Add `-2`, `-3` when the name is taken.

```
00-brief.md      scope, rules of engagement used, sources, N, assumptions
01-cast.md
02-recon.md      attack surface map and evidence
reports/S01-....md ... SNN-....md
99-summary.md
```

Without file access, give the same sections in the same order in the chat.

## Done when

- `01-cast.md` lists N specialists, every entry point has an owner, and every OWASP Top 10 category is accounted for.
- `reports/` holds N files with unique finding IDs.
- Every finding has a Where, a score and a confidence mark.
- Every Critical or High finding, every chained finding and every known issue went through the proof pass.
- Every secret in the report is redacted, and vote counts in the master list match the +1 lines.

Fix any miss, then reply with:

- The git-ignore warning first, if it applies.
- "Security panel review done: N reports, X findings (Y confirmed), Z dropped. No project files were changed."
- The folder path.
- The rotate-now items, the risk headline, the known-issue verdicts, and the top 5 fixes.
- "Tell me which items to fix."
