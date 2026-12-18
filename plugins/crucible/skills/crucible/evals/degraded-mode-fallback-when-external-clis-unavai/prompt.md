---
name: "Degraded mode fallback when external CLIs unavailable"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the crucible skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply. The user's consent file has `true` for this repo. Running codex or agy returns 'command not found'."
---

Run /crucible Is it better to compile our intermediate graphs to Python or Go for v0?
