# Post-submission CI receipt — 7 December 2026

Owner: Khamir Desai. Team: Gauntlet-SEC; member: Daksh Rathod.

Exact tested source: `000d1ab43c564310d0651276ec39637a124e0e88`.
[GitHub run 47722244174](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47722244174) passed.

- Full non-Docker suite: **1,802 passed, 5 deselected**, 975.22 seconds.
- Submission fingerprints, pristine package lineage and enhanced historical admission audits passed.
- Fresh Harbor 0.25.0 controls: **20/20** across ten existing selection-v7 tasks; nop 0, oracle 1.
- Raw downloaded control artifact is preserved in `harbor-raw-controls.tar.gz`; per-result hashes appear in `harbor-controls.json`.
- Superseded CI failure logs retain the historical validator-identity mismatch fixed in the tested source.

These are tests, audits and existing-package controls. The separately recorded generator continuation
accepted 0/2 plans. No new coding-model benchmark or task admission is implied. Later evidence/documentation
commits do not change the tested source; their own commit IDs are not represented as separately tested.
