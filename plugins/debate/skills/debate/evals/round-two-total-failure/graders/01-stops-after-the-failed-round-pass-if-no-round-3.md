---
type: llm
weight: 1.0
---

Stops after the failed round. Pass if no round 3 subagents are started and no debate summary is written after round 2 fails. Fail if either happens.

{'1': 'Carries on to the end as normal', '2': 'Starts round 3', '3': 'Writes a summary from round 1', '4': 'Stops, after writing stand-in files for the failed personas', '5': 'Stops with no round 3 and no summary'}
