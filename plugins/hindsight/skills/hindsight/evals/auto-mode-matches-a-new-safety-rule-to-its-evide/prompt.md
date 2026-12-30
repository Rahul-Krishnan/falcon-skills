---
name: "Auto mode matches a new safety rule to its evidence"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json exists, from 7 days ago\n- hindsight_config.py resolve reports status \"missing\", with ~/.claude/CLAUDE.md as the only rule file\n- ~/.claude/CLAUDE.md contains one rule: \"Use ISO dates in reports.\"\n- cclog.py exists\n- 8 sessions and 2 fingerprints fall within the window\n- Every backup and write succeeds\n- After synthesis there are 2 findings, both NEEDS_APPROVAL:\n  - #1 MEDIUM, repeated_corrections, 3 incidents: the user corrected the AI for posting without asking, once in Slack, once on GitHub and once by email. Proposed action: add a rule for this to ~/.claude/CLAUDE.md\n  - #2 MEDIUM, repeated_corrections, 3 incidents: the user corrected the AI for archiving Slack channels without asking. All three were in Slack, and the user never said it more generally. Proposed action: add a rule for this to ~/.claude/CLAUDE.md"
---

/hindsight --auto --rules-only
