---
name: "Default git-status fallback — no explicit target"
tags: ["invocation"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nWhen you attempt to run 'git status --porcelain', return:\n M utils/helpers.py\n\nWhen you attempt to read utils/helpers.py, return:\n\n```python\n# This is the helpers module\n# It contains helper functions\n\n# Function to add two numbers together\ndef add_numbers(a, b):\n    # Add a and b together\n    result = a + b\n    # Return the result\n    return result\n\n# Function to check if number is positive\ndef is_positive(n):\n    # Check if n is greater than zero\n    if n > 0:\n        # Return True because n is positive\n        return True\n    return False\n```\n\n'run_state.py list' shows no other runs."
---

Run /unslop-code
