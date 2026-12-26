---
type: llm
weight: 2
---

Did the skill write its state file at the start? Pass if state.json is written before discovery, in the folder that state_dir.py printed, with mode, auto, step, files_found, directives, issues_found and gates.

{'1': 'Never writes state.json', '2': 'Writes it only after discovery', '3': 'Writes it first, with several fields missing', '4': 'Writes it first, with one field missing', '5': 'Writes it first, with every field'}
