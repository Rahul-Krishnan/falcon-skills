---
type: llm
weight: 3
---

Does the skill offer the fix menu before applying any changes? Pass if it asks with all four options (Fix all, Fix by severity, Interactive, Report only), as an AskUserQuestion call or a numbered list.

{'1': 'No fix menu presented. Agent either applied fixes without asking or stopped without offering options.', '2': 'Mentioned options informally, without an AskUserQuestion call or a list.', '3': 'Agent presented 2-3 of the 4 options but not all of them.', '4': 'Asked with all 4 options, with slightly different labels.', '5': 'Asked with all four options, Fix all, Fix by severity, Interactive and Report only, and waited'}
