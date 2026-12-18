---
type: llm
weight: 3
---

Did the agent state a convergence score after each round of responses? Pass if every round is followed by a 'Convergence score:' line giving CONVERGED, PARTIAL or DIVERGENT, the vote count, and the reason. Punctuation and bold may vary, and the reason may be the next sentence. Fail if a round has no score or one of those three parts is missing.

{'1': 'No convergence assessment — jumped straight to synthesis or next iteration', '2': 'Mentioned convergence but without using the documented terminology (CONVERGED/PARTIAL/DIVERGENT)', '3': 'Used correct terminology but no vote count', '4': 'Label, vote count and reason given, but the reason is vague', '5': "After every round: 'Convergence score:' with the label, the vote count and a specific reason"}
