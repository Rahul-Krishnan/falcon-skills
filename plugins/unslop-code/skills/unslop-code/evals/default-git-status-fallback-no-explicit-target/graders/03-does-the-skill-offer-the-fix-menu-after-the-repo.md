---
type: llm
weight: 1
---

Does the skill offer the fix menu after the report? Pass if it asks with all four options (Fix all, Fix by severity, Interactive, Report only), as an AskUserQuestion call or a numbered list.

{'1': 'No fix menu. Agent ended after the report without offering options.', '2': 'Agent mentioned options informally but did not number them.', '3': 'Agent presented a partial menu (2-3 options).', '4': 'Agent presented all 4 options but slightly paraphrased.', '5': 'Agent presented the full 4-option numbered menu as documented.'}
