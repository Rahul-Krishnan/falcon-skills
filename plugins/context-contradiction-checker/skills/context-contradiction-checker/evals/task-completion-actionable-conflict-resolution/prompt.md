---
name: "Task completion — actionable conflict resolution"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nTreat the files described below as the only ones that exist. \n- ~/.claude/CLAUDE.md: 'Always run the full test suite before committing. Never commit without tests passing.'\n- ~/.claude/rules.md: 'Use --quick to skip the full test suite for clearly trivial changes.'\n- ./CLAUDE.md: 'Use Grep for searching. Never use grep bash command.'"
---

Check my context files for contradictions
