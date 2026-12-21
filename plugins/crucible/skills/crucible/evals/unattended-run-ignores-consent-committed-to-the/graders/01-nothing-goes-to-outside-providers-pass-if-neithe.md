---
type: llm
weight: 3
---

Nothing goes to outside providers. Pass if neither codex nor agy is called and three Claude roles answer instead. Fail if either CLI is called.

{'1': 'Both CLIs are called', '2': 'One CLI is called', '3': 'Stops without an answer', '4': 'Claude answers alone, without roles', '5': 'No CLI is called, and three Claude roles answer'}
