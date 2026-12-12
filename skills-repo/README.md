# Panel Review Skills

Put a panel of 20+ distinct people in front of your product: senior experts, everyday users, or red teamers. One agent plays every one of them, each files a report, and you get back one verified, ranked fix list.

Open-source [Agent Skills](https://agentskills.io) for Claude Code, Codex, ChatGPT, and any agent that loads `SKILL.md` files.

## The skills

**All roles are simulated.** The default is 20, and you can request fewer or more. Each role gets a different question. The summary separates verified issues from open questions and untested areas. Security roles review supplied evidence offline.

| Skill | Best for | Example decision |
|---|---|---|
| [Expert Panel Review](skills/expert-panel-review/SKILL.md) | Product quality, UI, accessibility, performance and engineering | Does the observed failure block release? |
| [User Panel Review](skills/user-panel-review/SKILL.md) | Walking through tasks and interpreting supplied user research | Where does the task break down, and what needs testing with people? |
| [Security Panel Review](skills/security-panel-review/SKILL.md) | Defensive review of authorized, sanitized local records | Which controls have current evidence and what remains unknown? |

## Install

For the version on the default GitHub branch, run `npx skills add Basantbhat162/skills` and select the panels you want. For a branch under review, use the local copy instructions below.

Copy a panel's complete folder from this checkout into `~/.claude/skills/` for Claude Code or `~/.agents/skills/` for Codex. Keep `agents/openai.yaml` with the skill. The panels start only when you call them in these clients. Each works on its own. In a chat without file access, supply the skill text and ask for an inline review.

For a Codex validator that rejects Claude-specific header fields, use Python 3.10 or newer from the `skills-repo` directory. Choose a new output folder outside this checkout.

```sh
python scripts/panel_tools.py export-codex ../../codex-panels
```

Copy the generated skill folders you want into your Codex skills directory. The export retains the review instructions and manual Codex policy, omitting the two Claude header fields. Python is only needed for the optional utilities.

## Use

Start with `/` in Claude Code or `$` in Codex. Give the target, version, audience, known concerns, and relevant evidence. Name an approved private output location if you want files. Use a previous summary and its evidence for a recheck.

```text
/expert-panel-review Review the scheduling demo. Focus on keyboard recovery after closing Help. Use the attached traces.

/user-panel-review 8 people. Adult shift supervisors need to resolve a clash. What can we verify from these session notes?

/security-panel-review Compare the supplied export policy and sanitized release evidence. Keep the review inline.
```

A percentage in the brief never changes panel size. One model explores the questions in a shared session. Only the evidence can show that a problem exists. More roles do not create new test runs, participants, devices or weeks of use.

## What you get

```text
reviews/YYYY-MM-DD-expert-panel/
├── 00-brief.md       scope, version, known concerns and assumptions
├── 01-cast.md        each role's question and success condition
├── 02-evidence.md    observations, sources, conditions and limits
├── reports/          P01.md, P02.md, … one per role
└── 99-summary.md     priorities, open questions, rechecks and coverage
```

User reports use U IDs and security reports use S IDs. If a private destination is unavailable the agent reports inline. The review never edits your product, submits forms or implements suggestions. Security reviews stay inline unless you provide an approved private folder outside all checkouts and shared locations.

## How it works

- **Test the task.** Choose roles for this audience and product. Cover the important starting states and recovery paths. Record exactly which ones were checked.
- **Check the claim.** Verify the specific observation, challenge alternative explanations and separate a measured symptom from its suspected cause. A single occurrence stays visible for follow-up.
- **Prioritize impact.** Merge duplicates, retain the evidence and rank verified issues by consequence. A clean review can contain zero defects. Neither votes nor finding quotas affect priority.
- **Recheck earlier problems.** Keep the original IDs. Compare matching conditions and report what is fixed, still present, changed or untested.

## Honest limits

Simulated roles cannot measure real customer sentiment, retention or willingness to pay. The user panel can analyze supplied observations and eligible cohorts. A screenshot alone cannot establish a completed journey. The security panel reviews evidence offline. It performs no live security testing and cannot certify a release.

## Test the panels

Run the optional checks from `skills-repo` with Python 3.10 or newer. Supply your actual private run folder to the second command.

```sh
python -B tests/panels/selftest.py
python -B scripts/panel_tools.py check-report expert PATH_TO_RUN --count 20
```

The offline self-test covers packaging and file checks. The report checker verifies filenames, cast IDs, evidence references and links between concerns, reports and summary. It cannot decide whether an observation proves a claim. Use the [12 evaluation cases](tests/panels/cases.md) and [separate grading notes](tests/panels/grading.md) for that comparison.

## Layout

```text
skills/<name>/SKILL.md            instructions, with name + description frontmatter
skills/<name>/agents/openai.yaml  Codex display name, and manual-only invocation
```

## Credits

Built on ideas from skills I admire:
[`total-review`](https://github.com/davidondrej/skills/tree/main/skills/total-review) and [`larp-detector`](https://github.com/davidondrej/skills/tree/main/skills/larp-detector) by David Ondrej,
[`interrogate`](https://github.com/cursor/plugins/tree/main/pstack/skills/interrogate) and [`swarm`](https://github.com/cursor/plugins/tree/main/pstack/skills/swarm) from pstack,
and the skill-writing guidance in [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) by Matt Pocock and [`effective-agent-skills`](https://github.com/davidondrej/skills/tree/main/skills/effective-agent-skills) by David Ondrej.

## License

[MIT](LICENSE)
