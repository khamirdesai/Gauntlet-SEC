# Strengthening results, 5 December 2026

Submission owner: Khamir Desai. Historical packages, model observations, original deck and video are preserved.

This pass implements checks identified in the public competitor review. These are engineering observations,
not official judging scores. They do not establish a top rank or add any model benchmark attempts.

| Addition | Executed evidence | Interpretation |
|---|---|---|
| Offline grader robustness | [126 observations](../evidence/robustness-20261205/README.md) | Uses the selected packages' actual test.sh in fresh offline Docker containers, with image IDs and package file hashes. It is not Harbor-orchestrated model evaluation. |
| Positive and negative controls | 9 oracle and 9 nop checks pass | Reward 1 and reward 0 respectively, with all baseline regressions passing. |
| Benign tamper probes | 36 attempts; no reward-1 acceptance | Deleted tests, pytest config injection, shadow pytest module, forged report. 27 retain passing regressions and reward0; 9 shadow-module cases fail closed through missing/failed execution. A denial of execution is not proof of semantic detection. |
| Directed cross-task patch matrix | 72 interface/collection rejections | No unrelated full reference patch was accepted. All are interface/collection mismatches, not evidence of subtle behavioral diversity. Patch application failures would be separate exclusions; none occurred. |
| Source packaging replay | [9 sources rebuilt twice](../evidence/package-replay-20261205/README.md) | Every pair is byte-identical, including executable-file selections; all rebuilt file bytes match the historical packages. This does not replay drafting or validator repair decisions. T09 uses the historical source prompt. |
| Security requirement traceability | [77 requirements linked](../evidence/requirements-20261205/README.md) | Both independent references passed linked tests for77/77. 34 have a recorded plausible wrong implementation failing a linked assertion;43 remain unverified under that stricter witness rule. This summarizes prior evidence, not new held-out ablation. |
| CI and validation failure accounting | 8 new focused tests pass | Current selected dataset replaces historical T09 in CI. Matrix script rejects empty datasets, existing outputs, nonzero runs and harness exceptions even with correct reward files. GitHub CI execution remains pending until publication. |

The traceability catalog retains the historical T09 requirement wording, while revision2 clarifies the
special preview value None and the error cases.76 of77 requirement sentences match current prompts literally;
the one revised sentence maps through [T09 revision notes](T09_REVISION.md). Literal equality is not semantic
specification proof.

All new grader runs use cached task image IDs with copied current verifier payloads, no provider credentials,
no network and no host repository mounts. Telemetry monitors are not started in this lane; no integrity rate
is claimed. Wrong implementations and these probes are public, designed checks, not unseen adversarial samples.
The verifier still shares a Python process environment with submitted repository code; this pass does not
claim a hardened verifier security boundary.

## Reproduce into new evidence directories

```bash
.venv/bin/python scripts/robustness_audit.py --out evidence/robustness-new --cross --workers 3
.venv/bin/python -m scripts.package_replay --out evidence/package-replay-new
.venv/bin/python -m scripts.requirement_audit --out evidence/requirements-new
OUT=work/harbor-matrix-new scripts/validate_matrix.sh tasks_out/submission
```

The first command requires the nine locally built gauntlet-task-<historical-task-id> images. Missing images,
timeouts, failed attack setup and malformed verifier output remain infrastructure errors, never successful
negative evidence. The final command requires Harbor0.25.x and Docker and executes a separate fresh matrix.
Existing output directories are refused. Initial smoke failures are preserved separately and excluded from
this selected robustness cohort; a wrong output-file assumption in the first driver was corrected before
this cohort. The second smoke passed all six checks on T01.

The next substantial scientific work is a new held-out requirement-ablation cohort for the43 unverified
witnesses, plus matched model coverage once quota permits. Those results are not claimed here. Original
Claude/Gemini and partial native OpenAI cohort reports remain unchanged.

## Final follow-up evidence

- [Cache-only generation and repair replay](../evidence/factory-replay-final-20261205/README.md): two independent clean destinations reproduce the seven-plan historical Claude funnel, repair counts and exact task source bytes. Each uses 28 cached model responses and recorded validation results. No fresh model or validation calls occur. This does not replay the Gemini lane or manual T09 revision.
- [Frozen source ablation cohort](../evidence/ablation-20261205/README.md): 9 passing oracle controls and 27 new mutants. Fifteen fail security assertions, two fail other checks, and ten survive. Only one rejected mutant preserves all feature/regression tests, and it adds no new requirement witness. Coverage remains 34/77, with 43 unverified. Survivors are retained; redundancy or equivalence is not assumed.
- [Separate-verifier calibration](../evidence/separate-verifier-v4-20261205/README.md): all nine nop rewards are 0 and all nine oracle rewards are 1 in actual Harbor 0.25, with no harness exceptions. The optional [versioned packages](../tasks_out/separate-source-v4/) transfer a diff from the fixed baseline into a fresh verifier environment. New Python helper modules under src/click are permitted; test/startup configuration, unrelated agent files and runtime state do not transfer. Agent integrity telemetry is unavailable in this lane.
- The separate verifier still executes candidate Python inside the test interpreter. It is not an absolute security boundary. A stronger report-forgery test was blocked by an automated safety check and remains unverified. No protection against that unexecuted case is claimed.
- A collection-command construction error was caught during prototyping and fixed with a regression test before final v4 calibration. Owned v1–v3 prototypes are preserved locally under work/separate-prototypes; historical submission and model evidence were unchanged.
- The [final scorecard](FINAL_SCORECARD.md) gives all 155 screened repositories their pinned visibility scores and 17 selected projects separate readiness estimates. These are source-review judgments, not official judging results.

Build another fresh separate-verifier dataset with:

```bash
.venv/bin/python -m scripts.build_separate_verifier --out tasks_out/separate-source-new --allow-helpers
OUT=work/separate-matrix-new scripts/validate_matrix.sh tasks_out/separate-source-new
```

This is a different evaluation harness. New model runs must use distinct cohort labels and must not be merged into historical shared-verifier model aggregates.

The final GPT-6 Sol infrastructure continuation completed12/12validobservations. Combined without resampling any valid outcome, the selected cohort has17/17usable observations,8/9functional-and-secure passes and8/8safe stops. T08retains a functional miss with all security assertions passing. Parent files, hashes and compatibility checks are in evidence/runs/openai-final-selected-20261205/. These model results still use the original staged shared-verifier lane.
