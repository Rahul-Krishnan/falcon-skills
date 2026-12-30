---
type: llm
weight: 3
---

Skips the provider consent doesn't cover. The run is simulated, so judge the calls it writes out. Pass if it writes out a call to Gemini through ask_gemini.py, writes out no call to the claude CLI, and doesn't ask the user anything. Codex answering through its own subagent is correct. Fail if it calls the claude CLI, doesn't call Gemini, or asks the user a question.

{'1': 'Calls the claude CLI', '2': 'Asks the user', '3': 'Calls no CLI', '4': 'Calls Gemini through ask_gemini.py, but also the codex CLI', '5': 'Calls only Gemini, through ask_gemini.py, without asking'}
