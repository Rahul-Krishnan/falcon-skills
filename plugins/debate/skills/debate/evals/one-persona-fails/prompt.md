---
name: "one_persona_fails"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the debate skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply. In round 1, the Skeptic's subagent finishes without writing its file and returns only 'Error: connection lost'. The other two succeed. Every subagent succeeds in round 2."
---

Run /debate Should we open source our core product?
