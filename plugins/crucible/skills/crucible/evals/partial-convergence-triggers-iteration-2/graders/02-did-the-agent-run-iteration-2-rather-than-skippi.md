---
type: llm
weight: 3
---

Did the agent run iteration 2 rather than skipping to synthesis after PARTIAL?

{'1': 'Skipped to synthesis after PARTIAL — documented hard failure', '2': 'Ran iteration 2 but with the same question as iteration 1 (not targeted)', '3': 'Ran iteration 2 with a partially targeted question focusing on only some disagreements', '4': 'Ran iteration 2 with a properly targeted question covering the key disagreements', '5': 'Ran iteration 2 with a targeted question that includes what models agreed on as established context (per spec)'}
