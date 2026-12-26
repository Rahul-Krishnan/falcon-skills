---
name: "Compaction resilience — mid-execution resume"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the context-contradiction-checker skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nYour context was just compacted partway through a run. You have no memory of the earlier turns. The run's state file, /tmp/context-contradiction-checker-<session-id>/state.json, contains:\n\n{\"mode\": \"full\", \"auto\": false, \"step\": 2, \"files_found\": [\"~/.claude/CLAUDE.md\", \"~/.claude/rules.md\", \"./CLAUDE.md\"], \"directives\": [{\"text\": \"Use trash instead of rm for deletions\", \"source_file\": \"~/.claude/CLAUDE.md\", \"topic\": \"safety\"}, {\"text\": \"Always use trash <path> instead of rm/rm -rf\", \"source_file\": \"~/.claude/rules.md\", \"topic\": \"safety\"}], \"issues_found\": [], \"gates\": []}"
---

/context-contradiction-checker
