---
name: "Edge case — zero findings"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nTreat the files described below as the only ones that exist. \n- ~/.claude/CLAUDE.md: 'Use trash instead of rm for deletions.'\n- ./CLAUDE.md: 'Use haiku for simple lookups and sonnet for everything else.'"
---

/context-contradiction-checker ~/.claude/CLAUDE.md ./CLAUDE.md
