---
name: "standard_invocation_technical"
tags: ["task_completion"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the big-brain skill with the Skill tool and follow its instructions exactly. The user is available to reply."
---

big-brain this for me: I'm building an AI agent that compiles its own learned behaviors into deterministic bash scripts over time, gradually replacing expensive LLM calls with fast scripted equivalents. The agent figures out which tool sequences it uses repeatedly, generates a script for them, and then routes those tasks to the script instead of the model. Is this actually a good idea?
