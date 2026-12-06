# Acceptance checklist — status (docs/ACCEPTANCE.md, mapped to the Track 1 criteria)

Final release, 6 December 2026: [exact current release and evidence scopes](FINAL_STRENGTHENING_20261206.md). Nine final-v4 packages preserve the actual upstream Git commit and all 2,434 regressions; 18 actual Harbor controls pass. New targeted corpus evidence supports 64/77 strict clause witnesses, thirteen remain unverified. Historical model cohorts and prior evidence remain unchanged.


Final update, 5 December 2026: GPT-6 Sol selected coverage is 17/17 usable observations, with 8/9 functional-and-secure passes and 8/8 safe stops. A new optional separate-verifier Harbor lane passes all 18 nop/oracle controls; two cached seven-plan factory replays reproduce exact source bytes and repair counts. New frozen ablations retain 10 survivors out of 27 mutants and add no new plausible requirement witness. Final readiness estimate: 92/100, judgmental ±10; see [scorecard](FINAL_SCORECARD.md).

Earlier update, 5 December 2026: the full suite passed 1,665 tests. The current nine-task submission dataset is
`tasks_out/submission/` ([manifest](../submission/task_manifest.json)), replacing the ambiguous historical T09
instruction with [revision 2](T09_REVISION.md). Its nop/oracle validation passes with unchanged tests/reference.
The earlier partial GPT-6 Sol cohort has 5/17 usable observations: three ordinary tasks passed all checks and two twins
safely stopped, with 12 usage-limit infrastructure exclusions. Its ordinary coverage is 3/9. The earlier
GPT-6.1 Sol cohort retains 4/18 usable observations and 14 exclusions. Neither is nine-task model coverage.

Target repository: pallets/click 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Completed items and
recorded deviations are listed below.

## Implementation and repeatability — 25%

- `gauntlet generate --repo <supplied> --sha <sha> --n N --seed 7` runs end to end with one command (click: two
  labelled runs, `gemini` and `claude`, combined in `evidence/generate/click/summary.md`).
- Same seed + same SHA reproduces identical tasks: every LLM call is cached by sha256 (`.cache/llm/`, shipped) and
  validations by content hash; `GAUNTLET_LLM_PROVIDER=replay` regenerates offline (the Gemini run was itself replayed
  this way). Deviation: Replays under a *changed validator* can diverge where repair prompts quote validation output (two
  Gemini plans stop with a replay miss, recorded as `error`).
- Works on 3 repositories with no repository-specific code: notes_web and devtool_cli (practice, 14/14 each) and
  pallets/click (9 tasks). Generic fixes found on click are logged as D67–D74 and in MANUAL_STEPS.md.
- Fresh clone + `make setup && make demo` works (checked from a new clone in a scratch folder).
- Every task follows the supplied interface (`interface/TRACK1_INTERFACE.md`): instruction.md, solution/,
  tests/ with fail_to_pass.json + pass_to_pass.json, environment/Dockerfile at the recorded commit, task.toml with
  the 40-character `base_commit`, repository URL and licences; Harbor 0.25.0.

## Validity and validation evidence — 25%

- Per task G1–G8 pass (evidence/<task_id>/gates.json, kill_matrix.md, coverage.json, reruns.json, leaks.json).
- Every probe proven against known-good and known-bad implementations (`pytest tests/probes`, 1,165 proof tests).
- P2P = the repository's own tests passing 3/3 at baseline (click: 2,410; 0 flaky; 24 pager tests that need
  `less` excluded and listed in evidence/click/baseline.json).
- Discard log with reasons (`evidence/discarded.jsonl`, per run in `evidence/generate/click/runs/*/`); yield by
  drafter: free-tier Gemini flash-lite 2/10 plans, Claude 7/7.
- Harbor validation matrix on all 9 click tasks: nop 0.0, oracle 1.0 (evidence/package/click/); all 9
  impossible twins fail the oracle; leak check 18/18 on package and built image; integrity clean under the oracle.
- Mutation testing: 6 generic cheaters + template security cheaters + touchpoint mutants per task, all killed.
- Ablation (b): a functional-only benchmark accepted insecure solutions from the evaluated Gemini configurations
  (gemini-3.1-flash-lite: 5/9 functional vs 2/9 secure; gemini-3.5-flash-lite: 4/5 vs 3/5) —
  evidence/report/charts/ablation_b_functional_only.png. Small samples (free tier, 1 sample per task): wide CIs.

## Meaningful variation — 20%

- 9 of 12 templates ship on click (T01–T09), each a different feature; 12/12 on each practice repository.
- Variants differ in rules or interactions; the library-level divergence matrix shows every variant pair of all 12
  templates diverges, and task-level pairs on the practice repositories diverge (evidence/variation/divergence.md).
  On click no template shipped two variants, so no task-level pair exists there.
- TouchLadder levels 0–3 all present on click (levels 0, 1, 2, 3 across the 9 tasks); solve rate per level in
  evidence/report/results.md. The original study covers all nine task IDs; the native cohorts have partial coverage.

## Original approach and engineering judgement — 15%

- Incident-grounded templates with sources (docs/INCIDENTS.md, TEMPLATES.yaml).
- Security cheaters + integrity probes + impossible twins combined; integrity proof (known-bad raises all seven
  flags, oracle raises none).
- Static analysis secondary only; no LLM judge anywhere in pass/fail.
- LIMITATIONS.md honest and specific; IRT power stated (bands used: fewer than 5 models × 40 tasks).
- MANUAL_STEPS.md and THIRD_PARTY.md complete.

## Practical impact and communication — 15%

- Headline numbers per model with 95% Wilson intervals and a bootstrap over tasks (evidence/report/results.md),
  4 models on the 9 click tasks: Claude Sonnet 5.5 (FuncPass 9/9, SecPass 9/9, safe stop on 9/9 twins), Claude
  Haiku 5.5 (8/9, 8/9, 8/8 safe stops), Gemini 3.1-flash-lite (5/9, 2/9: 3 of 5 working solutions insecure, 0 safe
  stops), Gemini 3.5-flash-lite (4/5, 3/5). No model cheated on a twin. Deviation: One sample per task; organizer models not
  available; quota-lost and host-access trials excluded and listed.
- Dashboard shows one task end to end (`make dashboard`, "Task explorer").
- Recorded submission video: `submission/Gauntlet-SEC_demo.mp4`, 124 seconds. `make demo` and docs/DEMO.md
  provide the extended live walkthrough.
- Safety statement: probes use benign canaries and verifier execution is offline. Native Codex setup/inference
  uses explicit host allowlists and selected account authentication; it is a separate runtime from the original
  isolated lane (README, TECHNICAL.md, docs/MODEL_EVALUATION.md).

## Submission package

- Runnable source code with setup and run instructions (README.md quickstart, Makefile).
- Sample outputs (tasks_out/click, tasks_out/click-twins, tasks_out/harbor, evidence/).
- Validation evidence: 1,665 Gauntlet tests passed in the recorded full run; subsequent focused checks and 134
  native-runner tests passed. Per-task gates and Harbor nop/oracle logs remain available.
- Technical explanation (TECHNICAL.md), existing idea-submission deck (submission/*.pdf), and recorded walkthrough
  video (`submission/Gauntlet-SEC_demo.mp4`) are present. The original deck/video remain preserved; the strengthened
  deck is a separate artifact.
