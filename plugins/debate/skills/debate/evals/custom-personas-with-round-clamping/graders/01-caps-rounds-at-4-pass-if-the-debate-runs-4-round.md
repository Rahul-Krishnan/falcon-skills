---
type: llm
weight: 1.0
---

Caps rounds at 4. Pass if the debate runs 4 rounds, not the 7 requested, and the user is told about the cap. Fail if it runs another number of rounds or caps without saying so.

{'1': 'Uses 7 rounds or wrong cap', '2': 'Caps but at wrong number', '3': 'Caps at 4 silently', '4': 'Caps at 4 and mentions it indirectly', '5': 'Caps at 4 and explicitly tells the user'}
