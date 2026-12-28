---
name: "Failure mode: subagent returns invalid JSON"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nPhases 0 and 0.5 are done, with 5 sessions and 2 fingerprints found. In Phase 1, the three subagents returned:\n- Transcript Scanner: valid JSON with 3 findings\n- Memory Auditor: 'Error: memory_recall tool not available. Traceback...'\n- Workspace Scanner: valid JSON with 2 findings\n\nContinue from here to the first question for the user."
---

/hindsight
