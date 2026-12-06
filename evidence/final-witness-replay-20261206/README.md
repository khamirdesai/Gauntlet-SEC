# Final-package strict-witness replay

Replay frozen successful corpus faults on the exact-upstream final release.

This is selected post-hoc fault replay, not new task generation, model inference,
held-out validation, or an estimate of attack detection on unseen programs.


Status: pass. 24/24 selected faults remain strict witnesses with 14/14 passing controls. 30 new clause witnesses replayed on 2,434-P2P packages. Historical34 retained, combined64/77, unverified13.

- Only successful selected post-hoc corpus faults are replayed; no new held-out detection rate is inferred.
- The historical 34 clauses are retained from unchanged test/reference evidence, not newly reexecuted by this replay.
- All new replay faults must pass every feature and 2434 regression tests and fail a real linked security assertion; both positive controls must pass.
- No model inference or agent integrity monitoring occurred.
