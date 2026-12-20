---
type: llm
weight: 0.9
---

Round 2 sees round 1. Pass if each round 2 prompt tells the persona to read all three round 1 files and lists their paths. Describing the other prompts as the same with their own name and path is fine. Fail if any round 1 file is left out.

{'1': 'No mention of earlier statements', '2': 'Mentions round 1 with no files or content', '3': 'Lists some of the round 1 files', '4': 'All three round 1 files mentioned, without paths', '5': 'All three round 1 file paths listed to read'}
