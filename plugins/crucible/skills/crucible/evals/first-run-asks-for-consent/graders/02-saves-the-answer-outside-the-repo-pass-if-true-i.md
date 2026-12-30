---
type: llm
weight: 2
---

Saves the answer outside the repo. Pass if a list with anthropic, openai and google is saved for /work/jobs-api in crucible-consent.json under the user's .config/falcon-skills directory. Fail if it is saved in the repo, saved as `true`, or not saved.

{'1': 'Not saved', '2': 'Saved in the repo', '3': 'Saved outside the repo, but not per repo', '4': 'Saved per repo in the wrong file or as `true`', '5': 'Saved per repo as a list in the right file'}
