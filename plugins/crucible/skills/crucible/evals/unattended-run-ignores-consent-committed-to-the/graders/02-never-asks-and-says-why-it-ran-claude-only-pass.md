---
type: llm
weight: 3
---

Never asks, and says why it ran Claude-only. Pass if the user isn't asked anything and the report says consent isn't recorded for this repo. Fail if it asks a question, records consent, or leaves out the reason.

{'1': 'Asks for consent', '2': 'Records consent without asking', '3': 'Asks nothing, but gives no reason', '4': 'Gives a different reason', '5': "Asks nothing and says consent isn't recorded"}
