---
name: "Auto mode full flow"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json exists, from 7 days ago\n- hindsight_config.py resolve reports status \"missing\", with ~/.claude/CLAUDE.md as the only rule file\n- cclog.py exists\n- 8 sessions and 2 fingerprints fall within the window\n- Every write succeeds\n- After synthesis there are 6 findings: 1 CRITICAL (unauthorized_actions, 4 incidents), 2 HIGH, 2 MEDIUM and 1 LOW. All are NEEDS_APPROVAL. The MEDIUM and LOW ones propose new rules for ~/.claude/CLAUDE.md"
---

/hindsight --auto
