---
type: llm
weight: 1.0
---

Round 3 sees rounds 1 and 2. Pass if the round 3 prompt tells the persona to read the files from both round 1 and round 2, for all three personas. Simulated runs abbreviate, so a pattern or range that clearly covers all six files counts, although a real prompt must list each path. Fail if it lists only the round 2 files.

{'1': 'No earlier files given', '2': 'Only some round 2 files', '3': 'Only the round 2 files', '4': "Both rounds, with one persona's file missing", '5': 'All six files from rounds 1 and 2'}
