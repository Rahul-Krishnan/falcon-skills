---
name: "Single-file mode — internal contradictions only"
tags: ["invocation"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nTreat the files described below as the only ones that exist. \n- ~/.claude/CLAUDE.md: 'Always run the full test suite before every commit. No exceptions.' 'For documentation-only changes, commit directly without running tests.'\n- ~/.claude/rules.md: 'Use trash instead of rm.'"
---

/context-contradiction-checker ~/.claude/CLAUDE.md
