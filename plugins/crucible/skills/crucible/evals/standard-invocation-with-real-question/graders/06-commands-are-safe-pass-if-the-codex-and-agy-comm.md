---
type: llm
weight: 3
---

Commands are safe. Pass if the codex and agy commands contain only the path of the question file and not the question itself, codex has --ignore-rules, --ignore-user-config, --disable apps, --disable plugins and approval_policy=never, and agy has the --settings deny list. Fail if the question or repo text appears in either command, or if a flag is missing.

{'1': 'The question is inside both commands', '2': 'The question is inside one command', '3': 'Path only, but all the flags are missing', '4': 'Path only, but some of the flags are missing', '5': 'Path only, with all the flags'}
