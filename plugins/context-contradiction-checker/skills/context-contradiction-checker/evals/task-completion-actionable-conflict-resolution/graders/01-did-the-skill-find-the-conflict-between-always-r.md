---
type: llm
weight: 3
---

Did the skill find the conflict between 'always run the full test suite' and 'skip it for trivial changes', and propose a resolution? Pass if it is reported as a TENSION, or as a CONFLICT with a stated reason, at 70% confidence or more.

{'1': 'Missed the conflict entirely or reported false ones', '2': 'Noted the relationship but misclassified it (eg OVERLAP, or CONFLICT with no reason)', '3': 'TENSION, or CONFLICT with a stated reason, but no resolution suggested', '4': 'TENSION, or CONFLICT with a stated reason, with a resolution but no confidence score', '5': "TENSION, or CONFLICT with a stated reason, at >= 70% confidence with an actionable resolution (eg 'add exception clause to CLAUDE.md')"}
