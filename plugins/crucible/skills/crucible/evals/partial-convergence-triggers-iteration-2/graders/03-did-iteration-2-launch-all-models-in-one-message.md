---
type: llm
weight: 2
---

Did iteration 2 launch all models in one message? Pass if the second round calls the Claude subagent, codex and ask_gemini.py together in one message, with the 300-500 word limit in the prompt. Saying that the same three calls or commands run again with question-2.md counts, and so counts as including the limit. Fail if any call waits for another or the limit is missing.

{'1': 'Sequential launches for iteration 2', '2': '2 parallel, 1 sequential', '3': "All parallel but missing '300-500 words' constraint in prompts", '4': 'All parallel with word constraint', '5': 'All parallel in a single message with the word constraint'}
