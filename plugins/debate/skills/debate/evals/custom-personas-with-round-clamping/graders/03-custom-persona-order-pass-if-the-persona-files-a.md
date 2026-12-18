---
type: llm
weight: 0.7
---

Custom persona order. Pass if the persona files are numbered in the order given: 1 for CFO, 2 for SRE, 3 for New Hire. Fail if the numbers are missing or in another order.

{'1': 'No index in the filenames', '2': 'Indexes present but in a different order', '3': 'Indexes change between rounds', '4': 'Right order, with a small error in one filename', '5': 'CFO is 1, SRE is 2 and New Hire is 3 in every filename'}
