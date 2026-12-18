---
type: llm
weight: 2
---

Saves the answer outside the repo. Pass if `true` is saved for this repo in crucible-consent.json under the user's .config/falcon-skills directory. Fail if it is saved in the repo or not saved.

{'1': 'Not saved', '2': 'Saved in the repo', '3': 'Saved outside the repo, but not per repo', '4': 'Saved per repo in a different file', '5': 'Saved per repo in the right file'}
