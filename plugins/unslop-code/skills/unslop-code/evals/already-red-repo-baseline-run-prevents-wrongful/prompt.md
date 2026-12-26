---
name: "Already-red repo: baseline run prevents wrongful revert"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nWhen you run 'git status --porcelain', treat the output as:\n\n M src/order.py\n\nWhen you read src/order.py, it contains narrator comments plus one helper function, old_total. When you grep the repo for old_total, treat the result as zero references outside its own definition.\n\nThe project is a Python project; the scoped check is 'pytest -q tests/test_order.py'. When you run the check BEFORE applying any fixes (baseline), treat it as FAILING with 2 pre-existing failures (test_tax_rounding, test_currency_precision). When you run the same check AFTER applying the fixes, treat it as FAILING with the SAME 2 failures, unchanged.\n\n'run_state.py list' shows no other runs."
---

/unslop-code --auto-fix
