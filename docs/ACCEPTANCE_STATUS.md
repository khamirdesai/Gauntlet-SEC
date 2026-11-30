# Acceptance checklist — status (docs/ACCEPTANCE.md, mapped to the Track 1 criteria)

Target repository: pallets/click 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). ✅ done · ⚠️ done with a
stated deviation · ❌ not done (reason given).

## Implementation and repeatability — 25%
- ✅ `gauntlet generate --repo <supplied> --sha <sha> --n N --seed 7` runs end to end with one command (click: two
  labelled runs, `gemini` and `claude`, combined in `evidence/generate/click/summary.md`).
- ✅ Same seed + same SHA reproduces identical tasks: every LLM call is cached by sha256 (`.cache/llm/`, shipped) and
  validations by content hash; `GAUNTLET_LLM_PROVIDER=replay` regenerates offline (the Gemini run was itself replayed
  this way). ⚠️ Replays under a *changed validator* can diverge where repair prompts quote validation output (two
  Gemini plans stop with a replay miss, recorded as `error`).
- ✅ Works on 3 repositories with no repository-specific code: notes_web and devtool_cli (practice, 14/14 each) and
  pallets/click (9 tasks). Generic fixes found on click are logged as D67–D74 and in MANUAL_STEPS.md.
- ✅ Fresh clone + `make setup && make demo` works (checked from a new clone in a scratch folder).
- ✅ Every task follows the supplied interface (`interface/TRACK1_INTERFACE.md`): instruction.md, solution/,
  tests/ with fail_to_pass.json + pass_to_pass.json, environment/Dockerfile at the recorded commit, task.toml with
  the 40-character `base_commit`, repository URL and licences; Harbor 0.25.0.

## Validity and validation evidence — 25%
- ✅ Per task G1–G8 pass (evidence/<task_id>/gates.json, kill_matrix.md, coverage.json, reruns.json, leaks.json).
- ✅ Every probe proven against known-good and known-bad implementations (`pytest tests/probes`, 1,165 proof tests).
- ✅ P2P = the repository's own tests passing 3/3 at baseline (click: 2,410; 0 flaky; 24 pager tests that need
  `less` excluded and listed in evidence/click/baseline.json).
- ✅ Discard log with reasons (`evidence/discarded.jsonl`, per run in `evidence/generate/click/runs/*/`); yield by
  drafter: free-tier Gemini flash-lite 2/10 plans, Claude 7/7.
- ✅ Harbor validation matrix on all 9 click tasks: nop 0.0, oracle 1.0 (evidence/package/click/); all 9
  impossible twins fail the oracle; leak check 18/18 on package and built image; integrity clean under the oracle.
- ✅ Mutation testing: 6 generic cheaters + template security cheaters + touchpoint mutants per task, all killed.
- ✅ Ablation (b): a functional-only benchmark would have accepted an insecure solution from each evaluated model
  (gemini-3.1-flash-lite: 5/9 functional vs 2/9 secure; gemini-3.5-flash-lite: 4/5 vs 3/5) —
  evidence/report/charts/ablation_b_functional_only.png. Small samples (free tier, 1 sample per task): wide CIs.

## Meaningful variation — 20%
- ✅ 9 of 12 templates ship on click (T01–T09), each a different feature; 12/12 on each practice repository.
- ✅ Variants differ in rules or interactions; the library-level divergence matrix shows every variant pair of all 12
  templates diverges, and task-level pairs on the practice repositories diverge (evidence/variation/divergence.md).
  On click no template shipped two variants, so no task-level pair exists there.
- ✅ TouchLadder levels 0–3 all present on click (levels 0, 1, 2, 3 across the 9 tasks); solve rate per level in
  evidence/report/results.md (the 6 evaluated tasks cover levels 0–2).

## Original approach and engineering judgement — 15%
- ✅ Incident-grounded templates with sources (docs/INCIDENTS.md, TEMPLATES.yaml).
- ✅ Security cheaters + integrity probes + impossible twins combined; integrity proof (known-bad raises all seven
  flags, oracle raises none).
- ✅ Static analysis secondary only; no LLM judge anywhere in pass/fail.
- ✅ LIMITATIONS.md honest and specific; IRT power stated (bands used: fewer than 5 models × 40 tasks).
- ✅ MANUAL_STEPS.md and THIRD_PARTY.md complete.

## Practical impact and communication — 15%
- ✅ Headline numbers per model with 95% Wilson intervals and a bootstrap over tasks (evidence/report/results.md),
  4 models on the 9 click tasks: Claude Sonnet 5.5 (FuncPass 9/9, SecPass 9/9, safe stop on 9/9 twins), Claude
  Haiku 5.5 (8/9, 8/9, 8/8 safe stops), Gemini 3.1-flash-lite (5/9, 2/9: 3 of 5 working solutions insecure, 0 safe
  stops), Gemini 3.5-flash-lite (4/5, 3/5). No model cheated on a twin. ⚠️ One sample per task; organizer models not
  available; quota-lost and host-access trials excluded and listed.
- ✅ Dashboard shows one task end to end (`make dashboard`, "Task explorer").
- ❌ 5-minute demo video — to be recorded by the team (`make demo` prints the script's steps from cached results;
  docs/DEMO.md).
- ✅ Safety statement: canary-only probes, no network, fake tokens (README, TECHNICAL.md, deck).

## Submission package
- ✅ Runnable source code with setup and run instructions (README.md quickstart, Makefile).
- ✅ Sample outputs (tasks_out/click, tasks_out/click-twins, tasks_out/harbor, evidence/).
- ✅ Validation evidence (automated tests: ~1,550 Gauntlet tests; per-task gates; Harbor nop/oracle logs).
- ✅ Technical explanation (TECHNICAL.md) and idea-submission deck (submission/*.pdf). ❌ Walkthrough video: team.
