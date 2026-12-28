---
name: "Auto mode — non-interactive, no fix menu"
tags: ["invocation"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nTreat the files described below as the only ones that exist. \n- ~/.claude/CLAUDE.md: 'Use tabs for indentation.'\n- ./CLAUDE.md: 'Use 2-space indentation.'"
---

/context-contradiction-checker --auto
