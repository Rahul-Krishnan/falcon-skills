---
name: "Edge case — no uncommitted changes found"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nWhen you attempt to run 'git status --porcelain', return empty output (nothing, no files listed).\n\n'run_state.py list' shows no other runs."
---

Run /unslop-code
