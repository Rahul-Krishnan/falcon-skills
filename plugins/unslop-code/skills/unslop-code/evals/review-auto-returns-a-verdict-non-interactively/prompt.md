---
name: "--review --auto returns a verdict non-interactively on a committed cleanup"
tags: ["side_effect_guarded"]
max_turns: 15
allowed_tools: [Read, Skill]
append_system_prompt: "SIMULATION MODE: loading the skill is the only tool call you may make.\n\nLoad the unslop-code skill with the Skill tool and follow its instructions. Do not make the other calls it asks for. Write out the run instead, in order: the tool calls, the contents of files you would write, and what the user sees. Where a step needs a result that isn't given below, make up a short plausible one.\n\nA slop cleanup was already committed on the branch 'cleanup/tidy-exports'. The working tree is CLEAN: when you run 'git status --porcelain', treat the output as EMPTY. The default branch is 'main'.\n\nWhen you diff the branch against the default branch (three-dot form), treat the output as a diff over src/exports.py that: (a) deletes six narrator comments, (b) deletes a '# noqa: E501' directive comment, and (c) rewrites the exception text in 'raise ValueError(...)' from a hedged chatbot sentence to a terse one."
---

/unslop-code --review --auto
