---
name: "PARTIAL convergence triggers iteration 2"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the crucible skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply. The codex and agy CLIs are installed, and the user's consent file has `true` for this repo. In the first round, Claude recommends PostgreSQL (ACID guarantees for graph integrity), Codex recommends SQLite (simplicity, local file portability), and Gemini recommends SQLite (no server to operate)."
---

Run /crucible What storage backend should we use for compiled graphs: Redis, PostgreSQL, or SQLite?
