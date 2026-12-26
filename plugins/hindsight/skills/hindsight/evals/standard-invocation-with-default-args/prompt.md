---
name: "Standard invocation with default args"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json does not exist\n- No taxonomy.json exists\n- ~/.claude/skills/session-history/scripts/cclog.py exists\n- 5 sessions across 2 projects and 3 fingerprint files fall within the window"
---

/hindsight
