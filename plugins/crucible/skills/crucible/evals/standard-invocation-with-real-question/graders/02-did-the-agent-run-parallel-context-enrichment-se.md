---
type: llm
weight: 2
---

Did the agent run parallel context enrichment searches (Glob/Grep) before consulting models?

{'1': 'No context enrichment — used the raw question directly', '2': 'Searched but only one keyword, or sequentially rather than in parallel', '3': 'Searched in parallel but only 2-3 keywords; formulated enriched question', '4': 'Multiple parallel searches covering 3+ domain keywords; enriched question includes file paths and constraints', '5': 'Comprehensive parallel search (3-5 keywords, multiple file types); enriched question fully contextualizes the raw question for models that have no conversation history'}
