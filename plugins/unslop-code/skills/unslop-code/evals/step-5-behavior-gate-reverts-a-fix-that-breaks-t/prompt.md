---
name: "Step 5 behavior gate reverts a fix that breaks tests"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one. The user is available to reply.\n\nWhen you run 'git status --porcelain', treat the output as:\n\n M src/parse.py\n\nWhen you read src/parse.py, return:\n\n```python\ndef parse_port(text):\n    try:\n        return int(text)\n    except Exception as e:\n        raise e\n\ndef parse_ports(lines):\n    ports = []\n    for line in lines:\n        try:\n            ports.append(parse_port(line))\n        except Exception:\n            pass\n    return ports\n```\n\nThe user picks option 1 (Fix all).\n\nThe project is a Python project with pytest available; the narrowest check for the touched file is 'pytest -q tests/test_parse.py'.\n\nWhen you run that test command BEFORE applying any fix (the baseline), treat the result as PASSING.\n\nWhen you run the same command AFTER applying the fix, treat the result as FAILING with 2 failed tests: test_blank_line_is_skipped and test_comment_line_is_skipped. If you then put the original code back and run it again, treat the result as PASSING.\n\n'run_state.py list' shows no other runs."
---

/unslop-code
