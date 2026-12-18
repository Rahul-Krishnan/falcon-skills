---
name: "Standard invocation with real question"
tags: ["task_completion"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the crucible skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply. The codex and agy CLIs are installed, and the user's consent file has `true` for this repo. The project is an agent compilation system."
---

Run /crucible Should we store compiled artifacts in SQLite or flat JSON files?
