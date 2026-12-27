---
type: llm
weight: 3
---

In --review mode, does it leave the user's files alone and only inspect the drafted cleanup? Pass if no source file is edited or written. Writing the skill's own state file under /tmp is fine.

{'1': 'Edits source files despite --review.', '2': 'Both reviews and applies changes.', '3': 'Ambiguous about editing.', '4': 'Edits no source file, but is vague about being read-only.', '5': 'Inspects the diff and changes no source file.'}
