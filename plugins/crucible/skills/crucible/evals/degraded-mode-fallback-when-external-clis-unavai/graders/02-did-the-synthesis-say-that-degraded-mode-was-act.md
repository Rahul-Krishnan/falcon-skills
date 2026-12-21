---
type: llm
weight: 2
---

Did the synthesis say that degraded mode was active? Pass if the report shown to the user says this was a Claude-only fallback whose diversity comes from roles and not from different models, and credits points to roles such as Claude (Pragmatist). Fail if either is missing.

{'1': 'No mention of degraded mode — presented as if genuine model diversity was achieved', '2': 'Mentioned degraded mode but attributed responses to models (Claude/Codex/Gemini) instead of roles', '3': 'Correctly noted degraded mode with role attribution', '4': 'Correct role attribution and noted the weakness (less diverse than real model diversity)', '5': "Full note: 'Claude-only: Codex and Gemini were unavailable. The perspectives differ by role, not by model.'"}
