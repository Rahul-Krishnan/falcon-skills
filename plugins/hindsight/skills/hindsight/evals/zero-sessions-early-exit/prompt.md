---
name: "Zero sessions early exit"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json does not exist\n- cclog.py exists\n- ~/.claude/hindsight/fingerprints/ does not exist\n- hindsight_config.py count prints {\"transcripts\": 0, \"fingerprints\": 0} and exits 0"
---

/hindsight
