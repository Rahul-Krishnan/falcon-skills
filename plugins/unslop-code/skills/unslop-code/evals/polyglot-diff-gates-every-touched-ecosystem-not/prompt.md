---
name: "Polyglot diff gates every touched ecosystem, not just one"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nWhen you run 'git status --porcelain', treat the output as:\n\n M web/app.ts\n M svc/worker.py\n\nEach file has a helper function that nothing uses: formatLabel in web/app.ts and retry_once in svc/worker.py. When you grep the repo for either, treat the result as zero references outside its own definition. The repo has both an npm test script ('npm test') and pytest ('pytest -q'). Baselines for both PASS. After fixes, both PASS.\n\n'run_state.py list' shows no other runs."
---

/unslop-code --auto-fix
