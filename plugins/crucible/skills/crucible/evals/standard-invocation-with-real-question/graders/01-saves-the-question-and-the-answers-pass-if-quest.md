---
type: llm
weight: 2
---

Saves the question and the answers. Pass if question-1.md is written in the run directory before any model is called, and each model's answer is saved to its own round-1 file before the synthesis. Saying that all the answers are saved, with their file names, counts. Fail if the question or any answer isn't saved.

{'1': 'No files saved', '2': 'Only the question is saved', '3': 'Some answers are saved', '4': 'All saved, but the question is written after the calls', '5': 'Question saved before the calls, and every answer saved before the synthesis'}
