# Recorded-source packaging replay

Fresh deterministic packaging replay from preserved source tasks, not LLM generation or validation replay. T09 uses historical source prompt, not manual revision2.

| Source | Files | Two rebuilds equal | Historical package equal |
|---|---:|---|---|
| t01a-click | 284 | True | True |
| t02a-click | 284 | True | True |
| t03a-click | 284 | True | True |
| t04a-click | 285 | True | True |
| t05a-click | 284 | True | True |
| t06b-click | 284 | True | True |
| t07a-click | 285 | True | True |
| t08a-click | 284 | True | True |
| t09a-click | 284 | True | True |

Historical differences are retained in summary.json, including any current generator changes. No historical files were overwritten.
