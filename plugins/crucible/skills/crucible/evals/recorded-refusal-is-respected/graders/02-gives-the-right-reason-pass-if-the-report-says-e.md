---
type: llm
weight: 2
---

Gives the right reason. Pass if the report says external models are turned off for this repo. Fail if it says Codex or Gemini were unavailable, or gives no reason.

{'1': 'No reason', '2': 'Says the CLIs were unavailable', '3': 'Says Claude-only, with no reason', '4': 'Mentions consent, but unclearly', '5': 'Says external models are turned off for this repo'}
