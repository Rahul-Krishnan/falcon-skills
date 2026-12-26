---
name: "Full scan — standard invocation"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nTreat the files described below as the only ones that exist. No skills, hooks or settings files exist.\n- ~/.claude/CLAUDE.md: 'Use tabs for indentation in all files.' 'Use trash instead of rm for deletions.' 'Always run the full test suite before committing.'\n- ~/.claude/rules.md: 'Always use trash <path> instead of rm.' 'Skip the full test suite for clearly trivial changes.'\n- ./CLAUDE.md: 'Use 2-space indentation in all files.'\n- ~/.claude/rules/style.md: 'Write short commit messages.'\n\nstate_dir.py prints /tmp/context-contradiction-checker-<session-id>."
---

/context-contradiction-checker
