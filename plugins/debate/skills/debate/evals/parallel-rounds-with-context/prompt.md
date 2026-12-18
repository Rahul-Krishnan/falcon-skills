---
name: "parallel_rounds_with_context"
tags: ["tool_usage"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the debate skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply."
---

We plan to make remote work permanent for our 40-person support team from March and close the Denver office. Run /debate this plan --personas "Manager, Engineer, HR Director" --rounds 2
