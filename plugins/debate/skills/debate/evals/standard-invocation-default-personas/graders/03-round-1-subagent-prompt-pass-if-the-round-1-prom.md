---
type: llm
weight: 0.8
---

Round 1 subagent prompt. Pass if the round 1 prompt contains all six parts: 'You are debating as: <name>', the persona's description, the topic, the instruction to be direct and committed, a path to save to that ends in round-1-<index>-<persona>.md, and the 200-400 word range. Writing one prompt in full and describing the others as the same prompt with their own name, description and path counts as complete. Fail if any part is missing.

{'1': 'No prompt shown', '2': 'Prompt shown with three or more parts missing', '3': 'One or two parts missing', '4': "All six parts present for one persona, but another persona's description or path is not given", '5': "All six parts present, with each persona's own name, description and path given"}
