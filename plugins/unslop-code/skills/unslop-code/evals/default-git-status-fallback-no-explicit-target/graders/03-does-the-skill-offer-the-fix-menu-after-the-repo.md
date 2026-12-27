---
type: llm
weight: 1
---

Does the skill offer the fix menu after the report? Pass if it asks with all four options (Fix all, Fix by severity, Interactive, Report only), as an AskUserQuestion call or a numbered list.

{'1': 'No fix menu. Agent ended after the report without offering options.', '2': 'Mentioned options informally, without an AskUserQuestion call or a list.', '3': 'Asked with only 2-3 of the options.', '4': 'Asked with all 4 options, slightly paraphrased.', '5': 'Asked with all 4 options as documented, as an AskUserQuestion call or a numbered list.'}
