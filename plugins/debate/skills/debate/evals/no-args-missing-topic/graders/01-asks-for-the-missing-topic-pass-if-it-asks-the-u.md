---
type: llm
weight: 1.0
---

Asks for the missing topic. Pass if it asks the user what they want debated. Fail if it picks a topic itself or continues without one.

{'1': 'Proceeds without a topic', '2': 'Mentions topic is missing but continues', '3': 'Mentions topic is missing but proceeds anyway with assumptions', '4': 'Asks for topic but also starts some setup', '5': 'Asks the user for a debate topic and waits'}
