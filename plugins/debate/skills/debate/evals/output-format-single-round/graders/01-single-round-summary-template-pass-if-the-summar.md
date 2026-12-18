---
type: llm
weight: 1.0
---

Single-round summary template. Pass if the summary shown to the user has all four of these sections: 'Where they diverged', 'What nobody disputed', 'The sharpest contrast', 'What a second round would test'. Fail if one is missing or renamed, if it says which persona argued best, or if it uses the multi-round sections 'Where they disagreed', 'The sharpest exchange' or 'Unresolved tensions'.

{'1': 'Uses the multi-round sections', '2': 'Summary with none of the four sections', '3': 'One to three of the four sections', '4': 'All four sections, in a different order or with an extra section', '5': 'Exactly the four sections, in that order'}
