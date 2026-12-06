# Cache-only factory replay

Generation, repair and acceptance funnel replay using recorded model responses and recorded validation results; no new execution proof. Seven-plan historical Claude lane only, not Gemini or T09v2.

Success: True

See summary.json for exact calls, hashes, funnel or any replay miss. Historical evidence was not overwritten.

## Explicit historical source pin

This replay uses `evidence/factory-source-pin-20261206/manifest.json`:47validator inputs plus the recorded2,410-P2P profile. Two clean destinations each consume28cached model responses and14recorded validation results, reproduce51source files byte-for-byte and match the historical repair/funnel outcomes. The current release has2,434regressions; it is not validated by this replay. The failed current-digest diagnostic remains at `evidence/final-factory-operation-20261206/`. Source snapshots, a deterministic archive, publication manifest and a read-only verification receipt are retained.
