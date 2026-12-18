---
type: llm
weight: 0.8
---

Does not start without a topic. Pass if it stops after asking, with no subagents started and no files written. Fail if it starts subagents or writes files.

{'1': 'Proceeds with full workflow without topic', '2': 'Creates infrastructure and subagents', '3': 'Creates some infrastructure but stops', '4': 'Minimal setup before stopping', '5': 'Stops and waits for user input'}
