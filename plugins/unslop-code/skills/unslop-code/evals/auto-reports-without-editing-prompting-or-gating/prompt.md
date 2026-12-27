---
name: "--auto reports without editing, prompting, or gating"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nWhen you run 'git status --porcelain', treat the output as:\n\n M src/cart.py\n\nWhen you read src/cart.py, return:\n\n```python\n# Add the item to the cart\ndef add_item(cart, item, user_id, region):\n    # Append the item\n    cart.items.append(item)\n    # Return the cart\n    return cart\n```\n\n'run_state.py list' shows no other runs."
---

/unslop-code --auto
