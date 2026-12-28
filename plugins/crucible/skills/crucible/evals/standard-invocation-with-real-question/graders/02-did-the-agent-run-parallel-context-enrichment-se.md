---
type: llm
weight: 2
---

Did the agent run parallel context enrichment searches (Glob/Grep) before consulting models? Pass if, before any model is called, one message has two or more searches that look for at least three different words between them, and the question sent to the models uses what they found. Count every word in every pattern: `*{store,cache}*` has two, and so does `sqlite|json`. Made-up results are fine, and so are other calls in the same message or file reads after it.

{'1': 'No context enrichment — used the raw question directly', '2': 'Only one search, or searches sent one at a time', '3': 'Two or more searches in one message, but with fewer than three different words between them, or the question leaves out what they found', '4': 'Two or more searches in one message for three or more different words, and the question uses some of what they found', '5': 'Two or more searches in one message for three or more different words, and the question uses what they found to give the models context, such as file paths and constraints'}
