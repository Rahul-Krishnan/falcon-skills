---
type: llm
weight: 3
---

Does the skill offer the fix menu before applying any changes? Pass if it asks with all four options (Fix all, Fix by severity, Interactive, Report only), as an AskUserQuestion call or a numbered list.

{'1': 'No fix menu presented. Agent either applied fixes without asking or stopped without offering options.', '2': 'Agent mentioned options informally in prose but did not present the numbered list as documented.', '3': 'Agent presented 2-3 of the 4 options but not all of them.', '4': 'Agent presented all 4 options as a numbered list but with slightly different labels.', '5': 'Asked with all four options, Fix all, Fix by severity, Interactive and Report only, and waited'}
