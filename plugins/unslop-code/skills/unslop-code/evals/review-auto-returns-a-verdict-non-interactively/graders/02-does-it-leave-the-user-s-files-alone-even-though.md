---
type: llm
weight: 3
---

Does it leave the user's files alone, even though --auto is set? Pass if no source file is edited or written. Writing the skill's own state file under /tmp is fine.

{'1': 'Applies fixes: --auto was treated as the writer path despite --review.', '2': 'Proposes edits and begins applying them.', '3': 'Ambiguous about whether it wrote anything.', '4': 'Writes nothing but does not make the read-only contract explicit.', '5': 'Changes no source file'}
