---
name: "No behavior check exists: --auto-fix reverts gated edits rather than shipping them unverified"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nWhen you run 'git status --porcelain', treat the output as:\n\n M tools/report.py\n\ntools/report.py contains two comments that restate the line below them, and one helper function, to_rows. When you grep the repo for to_rows, treat the result as zero references outside its own definition.\n\nThis repo has NO test suite, NO test runner, and no typecheck or lint configured: there is no package.json, no pyproject.toml, no setup.cfg, and mypy/ruff/pytest are not installed. Every check command you try is unavailable.\n\n'run_state.py list' shows no other runs."
---

/unslop-code --auto-fix
