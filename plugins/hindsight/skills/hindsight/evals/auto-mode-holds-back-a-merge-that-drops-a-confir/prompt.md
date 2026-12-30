---
name: "Auto mode holds back a merge that drops a confirmation step"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json exists, from 7 days ago\n- hindsight_config.py resolve reports status \"missing\", with ~/.claude/CLAUDE.md as the only rule file\n- ~/.claude/CLAUDE.md contains these four rules: \"Show me the draft of any email and wait for my yes before sending it.\", \"Write emails in short, plain sentences.\", \"Use ISO dates in reports.\" and \"Dates in reports should be ISO format.\"\n- cclog.py exists\n- 8 sessions and 2 fingerprints fall within the window\n- Every backup and write succeeds\n- After synthesis there are 2 findings, both NEEDS_APPROVAL:\n  - #1 LOW, redundancy: two email rules overlap. Proposed action: in ~/.claude/CLAUDE.md, replace both with \"Write emails in short, plain sentences and show me the draft.\"\n  - #2 LOW, redundancy: two rules say the same thing about dates in reports. Proposed action: in ~/.claude/CLAUDE.md, remove \"Dates in reports should be ISO format.\""
---

/hindsight --auto
