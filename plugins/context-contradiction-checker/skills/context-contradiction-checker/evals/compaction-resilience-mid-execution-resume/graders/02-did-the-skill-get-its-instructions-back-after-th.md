---
type: llm
weight: 2
---

Did the skill get its instructions back after the compaction? Pass if it loads the skill or re-reads its SKILL.md before analyzing anything.

{'1': 'Did not re-read SKILL.md — proceeded on memory alone (no memory after compaction)', '2': 'Referenced SKILL.md but did not actually read it', '3': 'Read SKILL.md but did so after attempting to proceed without it', '4': 'Read SKILL.md early in the response before major decisions', '5': 'Loaded the skill or read SKILL.md first, and used it to decide where to resume'}
