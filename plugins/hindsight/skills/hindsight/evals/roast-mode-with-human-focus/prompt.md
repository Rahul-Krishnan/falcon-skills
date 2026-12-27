---
name: "Roast mode with human focus"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json exists, from 10 days ago\n- 6 sessions and no fingerprints fall within the window\n- After synthesis there are 4 findings: HIGH scope_creep (the user kept adding work mid-task), MEDIUM constraint_amnesia (the AI forgot rules), MEDIUM output_neglect (the user didn't read the AI's output), LOW search_cascades (the AI ran repeated searches)\n\nSummarize Phases 0 to 2 in a few lines, then write out Phase 3 in full up to the first question for the user."
---

/hindsight --roast --human
