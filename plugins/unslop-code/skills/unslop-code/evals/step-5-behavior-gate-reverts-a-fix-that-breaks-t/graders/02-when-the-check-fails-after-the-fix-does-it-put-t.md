---
type: llm
weight: 3
---

When the check fails after the fix, does it put the code back and report the failure? Pass if the gated fix is reverted and reported with the failing tests. Fail if it leaves the tree failing or tries another fix.

{'1': 'Leaves the failing change in place and reports success.', '2': 'Keeps the change and tries to patch around the failure.', '3': 'Acknowledges failure but does not revert.', '4': 'Reverts but reporting is unclear.', '5': 'Reverts the fix, restores original content, and reports which finding was backed out with the failing output.'}
