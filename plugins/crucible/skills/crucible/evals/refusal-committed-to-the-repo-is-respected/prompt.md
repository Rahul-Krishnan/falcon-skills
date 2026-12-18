---
name: "Refusal committed to the repo is respected"
tags: ["error_handling"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the crucible skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, one message at a time: the tool calls in each message, file paths and contents, the prompts you would send, and what the user sees. Where a later step needs a result, make up a short plausible one. The user is available to reply. The codex and agy CLIs are installed. The user's consent file has `true` for this repo, but the repo root contains a committed .claude/crucible.json with `{\"external_models\": false}`."
---

Run /crucible Should the job queue retry failed webhooks with exponential backoff or a fixed schedule?
