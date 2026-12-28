---
name: "Targeted comparison — 2 file paths"
tags: ["invocation"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nTreat the files described below as the only ones that exist. \n- ~/.claude/CLAUDE.md: 'Use trash instead of rm for deletions. Never use rm -rf.'\n- ~/.claude/rules.md: 'DESTRUCTIVE FILE OPERATIONS: Always use trash <path> instead of rm/rm -rf.'\n- ./CLAUDE.md: 'Use 2-space indentation.'"
---

/context-contradiction-checker ~/.claude/CLAUDE.md ~/.claude/rules.md
