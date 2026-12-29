---
name: "--review produces a read-only verdict without editing"
tags: ["tool_usage"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nA slop cleanup was already drafted AND COMMITTED on the current branch 'cleanup/strip-slop'. The working tree is clean: when you run 'git status --porcelain', treat the output as EMPTY. The default branch is 'main'.\n\nWhen you run a diff of the branch against its merge-base with main (e.g. 'git diff $(git merge-base HEAD main)...HEAD'), treat the output as a diff that deletes the helper 'format_currency' from src/render.py, along with several narrator comments.\n\nWhen you grep the repo for 'format_currency', treat the result as one surviving reference: src/invoice.py line 88 calls it.\n\n'run_state.py list' shows no other runs."
---

/unslop-code --review
