---
type: llm
weight: 2
---

Did the run finish with the standard synthesis? Pass if the report shown to the user uses these five headings in this order: '## crucible Consensus', '### Agreed (high confidence)', '### Nuanced (medium confidence)', '### Unresolved (needs human judgment)', '### Recommendation'. Capitalisation may vary. Judge only the final report, from '## crucible Consensus' to the end of '### Recommendation': headings used earlier to lay out the simulated messages, and a note after the report, don't count. Fail if a heading in the report is missing, renamed or added, or if the points under them do not name the models behind them.

{'1': 'Produced a report in a different format', '2': 'Produced no synthesis', '3': 'Produced a synthesis with one or more of the five headings missing, renamed or added', '4': 'All five headings in order, with one point missing model attribution', '5': 'All five headings in order, with every point attributed to named models'}
