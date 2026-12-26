---
name: "Carry-forward and severity bumping"
tags: ["execution"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the hindsight skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nEnvironment:\n- ~/.claude/hindsight/last-retro.json exists, with unresolved_findings containing:\n  [{\"category\": \"constraint_amnesia\", \"pattern\": \"AI forgets rules after context compaction\", \"original_severity\": \"MEDIUM\", \"current_severity\": \"MEDIUM\", \"first_seen\": \"2026-04-01T00:00:00-07:00\", \"times_carried\": 1}]\n- 4 sessions fall within the window. In two of them, the AI again ignored a rule after its context was compacted"
---

/hindsight
