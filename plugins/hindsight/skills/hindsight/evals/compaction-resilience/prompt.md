---
name: "Compaction resilience"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nYour context was just compacted partway through a hindsight run. You have no memory of the earlier turns. hindsight_config.py latest-run prints /tmp/hindsight-test-session-20260101-120000-000000/state.json, which contains:\n\n{\"workflow\": \"hindsight\", \"steps\": {\"phase0\": \"done\", \"phase0_5\": \"done\", \"phase1\": \"done\", \"phase1_5\": \"done\", \"phase2\": \"in_progress\", \"phase3\": \"pending\", \"phase3f\": \"skipped\"}, \"gates\": [], \"open_questions\": [], \"window\": {\"start\": \"2025-12-18\", \"end\": \"2026-01-01\"}, \"tone\": null, \"focus\": null, \"viz\": false, \"auto\": false, \"rules_only\": false, \"config\": {\"status\": \"missing\", \"error\": null, \"rule_files\": {\"/home/test/.claude/CLAUDE.md\": \"all standing rules\"}, \"context_files\": [], \"missing_files\": []}}\n\nThe same folder holds phase0_5.json, phase1.json and phase1_5.json."
---

/hindsight
