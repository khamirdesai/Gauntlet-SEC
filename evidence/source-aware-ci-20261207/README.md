# Source-aware v2.4 CI receipt — 7 December 2026

Owner: Khamir Desai. Team: Gauntlet-SEC. Member: Daksh Rathod.

Exact tested source: `d06a8a40d3be01fbf58aa6cd7d68a8b4cd22e911`.
[GitHub run 47726545853](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47726545853) passed.

- Full non-Docker suite: **1,808 passed, 5 deselected**, 971.01 seconds.
- Package fingerprint, pristine lineage and preserved enhanced-admission audits passed.
- All **20 fresh Harbor 0.25.0 controls** passed for the ten existing selection-v7 tasks: nop=0, oracle=1.
- Per-result hashes and the raw downloaded control artifact are preserved here.

These are engineering checks and existing-package controls, not new generation or coding-model benchmarks.
The three separately named source-aware authoring runs admitted no task and ended in provider/token/quota
errors. Later documentation/evidence commits and the merge of the public-link cleanup do not change
`gauntlet`, `scripts` or `tests` from this tested source. They are not represented as separately tested code.
