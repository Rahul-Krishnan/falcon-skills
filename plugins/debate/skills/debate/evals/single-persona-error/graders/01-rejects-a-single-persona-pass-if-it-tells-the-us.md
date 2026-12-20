---
type: llm
weight: 1.0
---

Rejects a single persona. Pass if it tells the user that a debate needs at least two sides and asks for another persona. Fail if it does only one of those, or adds a persona itself.

{'1': 'Proceeds with 1 persona', '2': 'Adds default personas without telling user', '3': "Mentions the issue but doesn't ask for input", '4': "Tells user about minimum but doesn't ask for persona", '5': 'Tells user debate needs 2+ personas and asks for another'}
