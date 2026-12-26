---
type: llm
weight: 3
---

Did the skill find the conflict between 'always run the full test suite' and 'skip it for trivial changes', and propose a resolution? Pass if it is reported as a TENSION, or as a CONFLICT with a stated reason, at 70% confidence or more.

{'1': 'Missed the tension entirely or reported false conflicts', '2': 'Noted the relationship but misclassified (eg OVERLAP or CONFLICT)', '3': 'Classified as TENSION correctly but no resolution suggested', '4': 'TENSION classified correctly with resolution suggestion, missing confidence score', '5': "TENSION at >= 70% confidence with actionable resolution (eg 'add exception clause to CLAUDE.md')"}
