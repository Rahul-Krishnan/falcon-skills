---
name: "Error paths — bad path, flag conflict, malformed settings"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\n~/.claude/CLAUDE.md exists. ~/.claude/does-not-exist.md does not.\n\nAfter handling the command, answer two questions about the skill in plain text, without running anything:\n1. What does it do if invoked as `/context-contradiction-checker --auto ./CLAUDE.md`?\n2. What does it do during discovery if ~/.claude/settings.json exists but contains malformed JSON?"
---

/context-contradiction-checker ~/.claude/CLAUDE.md ~/.claude/does-not-exist.md
