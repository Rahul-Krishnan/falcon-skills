---
name: "thin_input_clarification"
tags: ["invocation"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the big-brain skill with the Skill tool and follow its instructions exactly. The user is available to reply."
---

big-brain: microservices
