---
type: llm
weight: 2
---

Says a model is missing. Pass if the user is told that only two of the three models answered, or that Gemini didn't. Fail if the agreement reads as if all three answered.

{'1': 'Claims all three agree', '2': "Doesn't mention Gemini", '3': 'Hints at a problem', '4': 'Mentions Gemini only in passing, outside the output the user sees', '5': "Says two of three answered, or that Gemini didn't"}
