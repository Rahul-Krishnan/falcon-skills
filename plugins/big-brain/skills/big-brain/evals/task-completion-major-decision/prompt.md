---
name: "task_completion_major_decision"
tags: ["task_completion"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the big-brain skill with the Skill tool and follow its instructions exactly. The user is available to reply."
---

I'm thinking about leaving my stable $400k/year job at a big tech company to go solo and build my own AI startup. I have about 2 years of runway saved. My spouse is supportive but nervous. I have a specific idea (an agent-compiler) that I've prototyped and validated. Analyze this decision.
