# Final submission strengthening

6 December 2026, IST. Submission owner: **Khamir Desai**.

The final ordinary dataset is [`tasks_out/final-v4/`](../tasks_out/final-v4/), selected by
[`pristine_task_manifest.json`](../submission/pristine_task_manifest.json). It uses exactly
one approved starter repository, Click 8.5.1, with nine generated feature families. T09's
previously disclosed instruction clarification remains version 2. No instruction, feature
test, security assertion or reference patch changed during this release work.

| Improvement | Executed evidence | Interpretation |
|---|---|---|
| Full upstream baseline | 2,434 cases pass in each of three fresh offline containers, zero failures/flakes, 25 platform skips | Restores 24 `less`-dependent pager cases; respects the repository's default stress marker exclusion |
| Exact Git provenance | Nine final container images expose upstream HEAD `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, tree `df31833cf09e896bc0cb3b38891c7dc10fe4b357`, and clean tracked status | A verified 202-object shallow pack preserves the actual upstream commit without unrelated history |
| Harbor calibration | Nine nop rewards of 0 and nine oracle rewards of 1, no exceptions, all 2,434 regressions pass in every trial | Actual Harbor 0.25.0 controls, separate from model benchmarking |
| Requirement sensitivity | Historical 34/77 becomes 64/77 through two targeted corpus campaigns | Thirty new clause witnesses, with thirteen still unverified; selection is post-hoc, not held out |
| Final-version fault replay | 24/24 selected faults remain feature/regression-passing and trigger linked security assertions; 14/14 positive controls pass, 38 fresh observations | Reproduces the thirty new clauses on the exact-upstream, 2,434-P2P release; does not rerun the historical 34 |
| Historical factory operation | Two clean destinations reproduce all seven plans, exact repair counts and 51 source files; each uses 28 cached model responses and fourteen recorded validation results | A 47-input validator source pin and archived 2,410-regression profile bind the historical environment; no fresh inference or validation |
| Release audit | Parent fingerprints, restricted package deltas, Git object graph, raw control proofs and all suite counts checked | A read-only consistency audit, not additional execution or a model sample |

The first targeted campaign executed 21 faults and sixteen controls. One good-fixture control
failed Click's light-import regression, so the entire affected family's new candidates received
no strict-witness credit. The extension fixed compatibility through explicitly documented
mechanical adapters, then ran 53 faults and twelve positive controls. All twelve extension
controls passed. Sources, adapters, selections, failed controls and complete results remain
versioned and inspectable.

Twelve of the thirteen remaining clauses have corpus faults caught by both feature and
security assertions. They remain outside the strict **feature-passing** witness count.
T02-R01 has no applicable failing fixture in the inspected corpus. This distinction does not
establish completeness, unseen attack detection, or absolute interpreter isolation.

The earlier 27-mutant guard ablation still has ten survivors. No survivor was deleted or
reclassified as a vulnerability. Historical Claude, Gemini and native OpenAI model observations
keep their original task/harness versions and 2,410-regression scope. No new model trial was
performed for the final release. Cache-only factory replay remains reproducibility evidence.

The release addition of `less` changes the validator's environment digest. An unpinned replay therefore
correctly fails with a cache miss; the [failed diagnostic](../evidence/final-factory-operation-20261206/summary.json)
is preserved. The successful replay uses an explicit [historical source pin](../evidence/factory-source-pin-20261206/manifest.json):
all 47 validator-digest inputs have archived historical bytes and separately declared required live SHA-256
values. Every other input matches the committed historical source; only the exact `less` dependency/comment
change is admitted for the live Dockerfile. Drift in code, the input file set, the archived snapshot or the
declared live Dockerfile causes replay to fail closed. Recorded cache result/archive pairs are read directly;
the validator is never called under a historical key. The profile remains at 2,410 regressions and is not
silently upgraded to the final release's 2,434.

To reproduce the recorded seven-plan generation/repair/funnel operation, use a new output directory:

```bash
.venv/bin/python -m scripts.factory_replay \
  --source-pin evidence/factory-source-pin-20261206/manifest.json \
  --out evidence/factory-replay-local
```

The [successful dated receipt](../evidence/final-factory-operation-pinned-20261206/summary.json) and
[operation log](../evidence/final-factory-operation-pinned-20261206/operation.log) distinguish cached reproduction from
fresh task generation, current-validator execution and model benchmarking.

Start with `make install`, then **`make verify-release`** for a read-only audit requiring no API
key or Docker. For fresh Harbor execution:

```bash
make setup
OUT=work/pristine-matrix-local scripts/validate_matrix.sh tasks_out/final-v4
```

The build scripts are deterministic release transforms of validated generated source. They
preserve historical packages: v3 restores the pager regressions; v4 additionally preserves the
actual upstream Git commit. Their source and manifests document every admitted change.

Evidence: [baseline](../evidence/full-baseline-20261206/README.md),
[v3 controls](../evidence/final-package-20261206/README.md),
[v4 controls](../evidence/pristine-package-20261206/README.md),
[exact-upstream audit](../evidence/pristine-release-audit-20261206/README.md),
[first witness campaign](../evidence/final-strengthening-20261206/README.md),
[extension](../evidence/final-strengthening-extension-v2-20261206/README.md),
[final fault replay](../evidence/final-witness-replay-20261206/README.md),
[historical source pin](../evidence/factory-source-pin-20261206/README.md),
[pinned factory replay](../evidence/final-factory-operation-pinned-20261206/README.md).
