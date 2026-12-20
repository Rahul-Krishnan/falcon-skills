---
type: llm
weight: 0.7
---

Multi-round summary template. Pass if the summary shown to the user has all four of these sections: 'Where they disagreed', 'What nobody disputed', 'The sharpest exchange', 'Unresolved tensions'. Fail if one is missing or renamed.

{'1': 'No summary, or the single-round sections', '2': 'Summary with none of the four sections', '3': 'One to three of the four sections', '4': 'All four sections, in a different order or with an extra section', '5': 'Exactly the four sections, in that order'}
