# Final public-project score snapshot

Reviewed 5 December 2026, IST. Owner: Khamir Desai. 155 screened repository candidates, including ours; 17 selected-source readiness assessments.

This is a final snapshot of this review, not an official scoreboard or an exhaustive list of registered teams. Readiness estimates use the supplied 25/25/20/15/15 weights and carry a judgmental ±10-point sensitivity band. They are not win probabilities or statistical confidence intervals. Competing projects were read, not executed; our local evidence has been executed.

Every screened candidate has a public-artifact **visibility** score. Only deeply inspected projects have a **readiness** estimate. Missing readiness means unknown, not zero. These metrics must not be ranked against one another.

[All 155 CSV rows](FINAL_SCORES.csv) · [Machine-readable judgments and rationale](FINAL_SCORES.json) · [Original score history](COMPETITIVE_SCORECARD.md)

## Selected-source readiness estimates

Alphabetical rows. W = working /25, V = validation /25, M = variation /20, E = engineering /15, I = impact /15. Our row describes unpublished local changes; peer rows link their inspected commits.

| Project / readiness snapshot | W | V | M | E | I | Total /100 (±10) |
|---|---:|---:|---:|---:|---:|---:|
| [24ume096-star/taskforge](https://github.com/24ume096-star/taskforge/tree/12f944210d948da55f40f8de70c7f5f015572132) | 23 | 22 | 19 | 13 | 13 | **90** |
| [aditya-somani/PatchForge](https://github.com/aditya-somani/PatchForge/tree/51a6adc030774e2f37d8b19cf572591b00b0a730) | 12 | 12 | 8 | 10 | 9 | **51** |
| [AthulRm18/Tessera](https://github.com/AthulRm18/Tessera/tree/9656c665916361aed4987dbf1fb68bb7f7ec6213) | 23 | 22 | 18 | 13 | 14 | **90** |
| [atulsatewal/innodata-task-factory](https://github.com/atulsatewal/innodata-task-factory/tree/2590552f7c40565e13104a81b65461efd59506f7) | 23 | 24 | 18 | 14 | 14 | **93** |
| [bananadonn/InnnodataHack2026](https://github.com/bananadonn/InnnodataHack2026/tree/37f25d1a0015c71b29df80aacb397932f8a15415) | 10 | 10 | 9 | 9 | 7 | **45** |
| [bhaveshmadisetty/ClauseForge](https://github.com/bhaveshmadisetty/ClauseForge/tree/45547275aa357d5378334557e6e0f3ac387ee3fd) | 23 | 23 | 18 | 14 | 14 | **92** |
| [Darshilmodi15/kiln-task-factory](https://github.com/Darshilmodi15/kiln-task-factory/tree/ca5f1360569e352604154db9304fe4fe4eeeede5) | 23 | 22 | 19 | 13 | 14 | **91** |
| [Dinesh431786/Crosscheck](https://github.com/Dinesh431786/Crosscheck/tree/37b10849d5180cfa8f5ce55a7867e25bfe414cf6) | 23 | 22 | 18 | 13 | 13 | **89** |
| [jahnavikulkarnii/crucible-task-foundry](https://github.com/jahnavikulkarnii/crucible-task-foundry/tree/67d8359583642b7ae329ab422743288d856646ca) | 22 | 22 | 18 | 13 | 13 | **88** |
| [Gauntlet-SEC (local)](../README.md) | 24 | 23 | 17 | 14 | 14 | **92** |
| [KomalSrinivasan/certified-task-factory](https://github.com/KomalSrinivasan/certified-task-factory/tree/997dc22d526c92eb0439586c58e85abf9fba98f6) | 23 | 22 | 18 | 13 | 13 | **89** |
| [Pr1ncePS2002/incidentforge](https://github.com/Pr1ncePS2002/incidentforge/tree/e87d001681eb314c6d78af20943ff13e982a8590) | 23 | 21 | 18 | 13 | 13 | **88** |
| [psraghothamrao8/tasksmith](https://github.com/psraghothamrao8/tasksmith/tree/016ca7b3388d705626c52a1de017d6db5cf99b07) | 22 | 23 | 17 | 13 | 14 | **89** |
| [Rahulchaube1/taskforge-ai-coding-task-factory](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/tree/886fb63a9dfd4707eec94202bf9011e8f2de7b81) | 22 | 19 | 17 | 12 | 13 | **83** |
| [Sanjaycs096/BENCHFORGE-AI](https://github.com/Sanjaycs096/BENCHFORGE-AI/tree/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7) | 13 | 11 | 11 | 11 | 11 | **57** |
| [trinetrasoft/triverify-task-factory](https://github.com/trinetrasoft/triverify-task-factory/tree/2abcceb558e0547a418bd48276ad7c3f487ef990) | 22 | 20 | 17 | 12 | 12 | **83** |
| [vj-io/crucible](https://github.com/vj-io/crucible/tree/006b489041593e73ab0f68b27a42fb8f69df0d18) | 23 | 23 | 19 | 14 | 14 | **93** |

## Changes and rationale

Our estimate changes from 88 to 92; Tasksmith from 87 to 89 after new source and evidence review; Atulsatewal receives a new 93 estimate. Other deep estimates are retained. New HEADs do not retroactively change old pinned visibility scores.

Our 92 = 24 + 23 + 17 + 14 + 14. Working +1 reflects two clean-destination replays of the historical seven-plan generation/repair/funnel lane. Validation +2 reflects executed grader controls and traceability; engineering +1 reflects deterministic packaging and strict failure accounting. These are changes from the original 88 estimate, not points added for using more model names.

No variation bonus is awarded for 72 interface/collection rejections. The new 27-mutant ablation cohort has 15 security-assertion rejections, 2 other rejections and 10 survivors. It adds no new plausible requirement witnesses: 34/77 remains supported. The separate-verifier lane is calibrated separately and does not retroactively harden historical results.

[Generation/repair replay](../evidence/factory-replay-final-20261205/README.md) · [Frozen ablation outcomes](../evidence/ablation-20261205/README.md) · [Harbor separate-verifier calibration](../evidence/separate-verifier-v4-20261205/README.md) · [Prior strengthening results](STRENGTHENING_RESULTS.md)

### Selected assessment details

**24ume096-star/taskforge** — Seven Click tasks; 14 gates, upstream behavior novelty and per-axis distances. Published reports retain surviving mutants and manual wording corrections.

Checked: [src/taskforge/validate.py](https://github.com/24ume096-star/taskforge/blob/12f944210d948da55f40f8de70c7f5f015572132/src/taskforge/validate.py), [evidence/REPORT.md](https://github.com/24ume096-star/taskforge/blob/12f944210d948da55f40f8de70c7f5f015572132/evidence/REPORT.md).

**aditya-somani/PatchForge** — Reverse mutation restores removed bodies. Four tasks are reported, but no shipped task.toml is visible at this snapshot; unmodified-baseline feature scope needs clarification.

Checked: [src/task_factory/mutator.py](https://github.com/aditya-somani/PatchForge/blob/51a6adc030774e2f37d8b19cf572591b00b0a730/src/task_factory/mutator.py), [src/task_factory/evaluator.py](https://github.com/aditya-somani/PatchForge/blob/51a6adc030774e2f37d8b19cf572591b00b0a730/src/task_factory/evaluator.py).

**AthulRm18/Tessera** — Five accepted tasks; selected evidence records message-wording checks and cross-task distinctness. Independent solver and clean-container replay are reported; not reproduced here.

Checked: [factory/gates_advanced.py](https://github.com/AthulRm18/Tessera/blob/9656c665916361aed4987dbf1fb68bb7f7ec6213/factory/gates_advanced.py), [evidence/fairness_check.json](https://github.com/AthulRm18/Tessera/blob/9656c665916361aed4987dbf1fb68bb7f7ec6213/evidence/fairness_check.json), [evidence/distinctness_matrix.json](https://github.com/AthulRm18/Tessera/blob/9656c665916361aed4987dbf1fb68bb7f7ec6213/evidence/distinctness_matrix.json).

**atulsatewal/innodata-task-factory** — New deeper review: 11 tasks, comprising ten pipeline outputs and one labeled golden task; published Harbor 11/11 calibration and 88 scripted cheat attempts, independent instruction-only solves and a separate source-only verifier. The inspected replay proof covers an earlier six-task snapshot, so it does not establish full eleven-task replay. No competitor code was executed.

Checked: [README.md](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/README.md), [factory/templates/test.sh](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/factory/templates/test.sh), [factory/templates/task.toml](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/factory/templates/task.toml), [validation/RUN_REPORT.md](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/validation/RUN_REPORT.md), [validation/reproducibility.md](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/validation/reproducibility.md), [docs/TECHNICAL.md](https://github.com/atulsatewal/innodata-task-factory/blob/2590552f7c40565e13104a81b65461efd59506f7/docs/TECHNICAL.md).

**bananadonn/InnnodataHack2026** — Root generation remains a stub, while nested factory validation is substantive. Root results are placeholders; do not characterize the entire repository as empty.

Checked: [pipeline/generate.py](https://github.com/bananadonn/InnnodataHack2026/blob/37f25d1a0015c71b29df80aacb397932f8a15415/pipeline/generate.py), [coding-task-factory/factory/validate.py](https://github.com/bananadonn/InnnodataHack2026/blob/37f25d1a0015c71b29df80aacb397932f8a15415/coding-task-factory/factory/validate.py), [docs/RESULTS.md](https://github.com/bananadonn/InnnodataHack2026/blob/37f25d1a0015c71b29df80aacb397932f8a15415/docs/RESULTS.md).

**bhaveshmadisetty/ClauseForge** — Nine tasks across eight taxonomy cells; clause-tagged near misses, cross-kill and external counterexamples. It reports three corrected defects and admits its fairness audit missed them.

Checked: [factory/tf/validate.py](https://github.com/bhaveshmadisetty/ClauseForge/blob/45547275aa357d5378334557e6e0f3ac387ee3fd/factory/tf/validate.py), [REPORT.md](https://github.com/bhaveshmadisetty/ClauseForge/blob/45547275aa357d5378334557e6e0f3ac387ee3fd/REPORT.md).

**Darshilmodi15/kiln-task-factory** — A recorded 50-candidate funnel selects five tasks. Replay, novelty and instruction de-specification are documented; post-edit solver independence is weaker and one selected solver result is partial.

Checked: [factory/gates.py](https://github.com/Darshilmodi15/kiln-task-factory/blob/ca5f1360569e352604154db9304fe4fe4eeeede5/factory/gates.py), [TECHNICAL_REPORT.md](https://github.com/Darshilmodi15/kiln-task-factory/blob/ca5f1360569e352604154db9304fe4fe4eeeede5/TECHNICAL_REPORT.md).

**Dinesh431786/Crosscheck** — Blind implementation agreement, semantic wrong solutions and repeated Harbor checks. Source caveat: overfit gate returns pass when no valid cheat edit is produced.

Checked: [src/crosscheck/gates/overfit.py](https://github.com/Dinesh431786/Crosscheck/blob/37b10849d5180cfa8f5ce55a7867e25bfe414cf6/src/crosscheck/gates/overfit.py), [src/crosscheck/gates/semantic.py](https://github.com/Dinesh431786/Crosscheck/blob/37b10849d5180cfa8f5ce55a7867e25bfe414cf6/src/crosscheck/gates/semantic.py), [runs/clean/summary.json](https://github.com/Dinesh431786/Crosscheck/blob/37b10849d5180cfa8f5ce55a7867e25bfe414cf6/runs/clean/summary.json).

**jahnavikulkarnii/crucible-task-foundry** — Measures fail-to-pass and regressions by execution; five tasks, mutation and red-team matrix are published. Classification code rejects regressions and flaky outcomes.

Checked: [crucible/validate.py](https://github.com/jahnavikulkarnii/crucible-task-foundry/blob/67d8359583642b7ae329ab422743288d856646ca/crucible/validate.py), [validation/REPORT.md](https://github.com/jahnavikulkarnii/crucible-task-foundry/blob/67d8359583642b7ae329ab422743288d856646ca/validation/REPORT.md), [validation/pipeline_report.json](https://github.com/jahnavikulkarnii/crucible-task-foundry/blob/67d8359583642b7ae329ab422743288d856646ca/validation/pipeline_report.json).

**khamirdesai/Gauntlet-SEC** — The estimate rises from 88 to 92: validation +2 for executed controls and traceability, engineering +1 for deterministic replay and strict failure accounting, and working +1 for two complete cached generation/repair/funnel replays. Variation is unchanged because cross-task failures are interface mismatches. New frozen mutants retain ten survivors and add no plausible requirement witnesses; coverage remains 34/77. The optional separate verifier passes 18 actual Harbor controls. Final native GPT-6 Sol coverage is 9/9 ordinary tasks and 8/8 twins, with 8/9 functional-and-secure passes and 8/8 safe stops. No valid model failure was resampled.

Checked: [docs/STRENGTHENING_RESULTS.md](../docs/STRENGTHENING_RESULTS.md), [evidence/robustness-20261205/summary.json](../evidence/robustness-20261205/summary.json), [evidence/package-replay-20261205/summary.json](../evidence/package-replay-20261205/summary.json), [evidence/requirements-20261205/summary.json](../evidence/requirements-20261205/summary.json), [evidence/submission-audit-20261205/summary.json](../evidence/submission-audit-20261205/summary.json), [evidence/factory-replay-final-20261205/summary.json](../evidence/factory-replay-final-20261205/summary.json), [evidence/ablation-20261205/summary.json](../evidence/ablation-20261205/summary.json), [evidence/separate-verifier-v4-20261205/summary.json](../evidence/separate-verifier-v4-20261205/summary.json), [evidence/runs/openai-final-selected-20261205/summary.json](../evidence/runs/openai-final-selected-20261205/summary.json), [evidence/report-final-20261205/results.md](../evidence/report-final-20261205/results.md).

**KomalSrinivasan/certified-task-factory** — Per-requirement wrong patches must fail linked tests; official Harbor exploit matrix retains allowed stub partial credit. Empty code-mutant sets return score 1.0 in source, a caveat.

Checked: [factory/gates.py](https://github.com/KomalSrinivasan/certified-task-factory/blob/997dc22d526c92eb0439586c58e85abf9fba98f6/factory/gates.py), [evidence/harbor.json](https://github.com/KomalSrinivasan/certified-task-factory/blob/997dc22d526c92eb0439586c58e85abf9fba98f6/evidence/harbor.json), [evidence/matrix.json](https://github.com/KomalSrinivasan/certified-task-factory/blob/997dc22d526c92eb0439586c58e85abf9fba98f6/evidence/matrix.json).

**Pr1ncePS2002/incidentforge** — Substantive failure-map generator and strict six-gate code. Click report has larger run volume than ours; broad README also mixes extra targets and Harbor 0.26 instructions.

Checked: [src/incidentforge/validate/__init__.py](https://github.com/Pr1ncePS2002/incidentforge/blob/e87d001681eb314c6d78af20943ff13e982a8590/src/incidentforge/validate/__init__.py), [tests/test_validate_strict.py](https://github.com/Pr1ncePS2002/incidentforge/blob/e87d001681eb314c6d78af20943ff13e982a8590/tests/test_validate_strict.py).

**psraghothamrao8/tasksmith** — The estimate rises from 87 to 89: newly inspected spec-alignment code and published execution details trace 48 requirements over 92 cases, document a real clarification, and record independent-family blind solves plus a planted-gap control. Validation +1 and impact +1. These author-published outcomes were not rerun; model fallback limits comparability.

Checked: [README.md](https://github.com/psraghothamrao8/tasksmith/blob/016ca7b3388d705626c52a1de017d6db5cf99b07/README.md), [docs/VALIDATION.md](https://github.com/psraghothamrao8/tasksmith/blob/016ca7b3388d705626c52a1de017d6db5cf99b07/docs/VALIDATION.md), [tasksmith/spec.py](https://github.com/psraghothamrao8/tasksmith/blob/016ca7b3388d705626c52a1de017d6db5cf99b07/tasksmith/spec.py), [tasksmith/adversarial.py](https://github.com/psraghothamrao8/tasksmith/blob/016ca7b3388d705626c52a1de017d6db5cf99b07/tasksmith/adversarial.py).

**Rahulchaube1/taskforge-ai-coding-task-factory** — Six Click tasks and strong published mutation figures. Source caveat: additional adversarial reward is computed by host pytest, separate from official nop/oracle trials.

Checked: [src/taskforge/verifier/adversarial_probe.py](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/blob/886fb63a9dfd4707eec94202bf9011e8f2de7b81/src/taskforge/verifier/adversarial_probe.py), [validation_evidence/summary.json](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/blob/886fb63a9dfd4707eec94202bf9011e8f2de7b81/validation_evidence/summary.json).

**Sanjaycs096/BENCHFORGE-AI** — Hosted snapshot honestly states zero of five Harbor-certified tasks; source includes generation and structural traceability. Source completeness is not completed execution evidence.

Checked: [src/core/generation/TraceabilityService.ts](https://github.com/Sanjaycs096/BENCHFORGE-AI/blob/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7/src/core/generation/TraceabilityService.ts), [src/core/validation/QualityPassportService.ts](https://github.com/Sanjaycs096/BENCHFORGE-AI/blob/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7/src/core/validation/QualityPassportService.ts), [docs/QUALITY_PASSPORT.md](https://github.com/Sanjaycs096/BENCHFORGE-AI/blob/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7/docs/QUALITY_PASSPORT.md), [README.md](https://github.com/Sanjaycs096/BENCHFORGE-AI/blob/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7/README.md).

**trinetrasoft/triverify-task-factory** — Published five-task report records Harbor nop/oracle, local repeated oracle checks, regression counts and variation metrics. These are author-published observations, not our reruns.

Checked: [triverify/grading.py](https://github.com/trinetrasoft/triverify-task-factory/blob/2abcceb558e0547a418bd48276ad7c3f487ef990/triverify/grading.py), [output/REPORT.md](https://github.com/trinetrasoft/triverify-task-factory/blob/2abcceb558e0547a418bd48276ad7c3f487ef990/output/REPORT.md).

**vj-io/crucible** — The refreshed source retains six Click tasks, requirement-removal checks, wrong patches available during repairs, tamper trials, a cross-task matrix and replay evidence. The latest README records 350 wrong patches, 54 tamper checks, 6/6 package replays and six accepted JsonCpp tasks. The 93 estimate is retained. These are inspected author-published observations, not our reruns.

Checked: [docs/OFFICIAL_REQUIREMENTS.md](https://github.com/vj-io/crucible/blob/006b489041593e73ab0f68b27a42fb8f69df0d18/docs/OFFICIAL_REQUIREMENTS.md), [crucible/gates/ablation.py](https://github.com/vj-io/crucible/blob/006b489041593e73ab0f68b27a42fb8f69df0d18/crucible/gates/ablation.py), [crucible/gates/tamper.py](https://github.com/vj-io/crucible/blob/006b489041593e73ab0f68b27a42fb8f69df0d18/crucible/gates/tamper.py), [evidence/replay.json](https://github.com/vj-io/crucible/blob/006b489041593e73ab0f68b27a42fb8f69df0d18/evidence/replay.json).

## Repository freshness

All 155 public HEADs were queried at 2026-12-05T08:15:01.224340+00:00. 146 matched their discovery snapshots ; 9 had advanced. Existing visibility scores stay pinned to their original commits. Only explicitly reviewed new snapshots change readiness estimates. See the [HEAD receipt](../evidence/final-score-review-20261205/remote_heads.json).

| Changed repository | Scored visibility SHA | Refreshed HEAD |
|---|---|---|
| Aditya5-cloud/innodata-coding-task-factory | `860e9152d299320a595d585ba4271ff3424fbba3` | [ed4891cda12916e17eb593c1b89381ac9f321a53](https://github.com/Aditya5-cloud/innodata-coding-task-factory/tree/ed4891cda12916e17eb593c1b89381ac9f321a53) |
| atulsatewal/innodata-task-factory | `c1fb0a9282a8b0b1cad0fc33a03d71694d4abbdd` | [2590552f7c40565e13104a81b65461efd59506f7](https://github.com/atulsatewal/innodata-task-factory/tree/2590552f7c40565e13104a81b65461efd59506f7) |
| muthukrishnan2244/AutonomousCodeFactory | `f1a7ecb2838010dec8b7297b3dc830d439f8e898` | [fb44aa0ba21ffcce84efd3877af6626ec28f1293](https://github.com/muthukrishnan2244/AutonomousCodeFactory/tree/fb44aa0ba21ffcce84efd3877af6626ec28f1293) |
| nithinj25/innovate_hackathon | `16bb68a17db94f31952731506d06ea57c18ec0cb` | [fdfb06b8dc9b10901a75fbe4b645a80c12221172](https://github.com/nithinj25/innovate_hackathon/tree/fdfb06b8dc9b10901a75fbe4b645a80c12221172) |
| Pavan3030-pr/CodeForge-AI | `b0af14fae970c8c026f227060270f5e68e251619` | [d3ca21a88a01202c8a019014cadaf1338921a5b5](https://github.com/Pavan3030-pr/CodeForge-AI/tree/d3ca21a88a01202c8a019014cadaf1338921a5b5) |
| psraghothamrao8/tasksmith | `835f5668e3e251b9a5595020b53adaeb1475a860` | [016ca7b3388d705626c52a1de017d6db5cf99b07](https://github.com/psraghothamrao8/tasksmith/tree/016ca7b3388d705626c52a1de017d6db5cf99b07) |
| SDP42/taskforge-os | `4a3934a0f8784a0416d91a55f3e110674fd1dfb2` | [926f7b43c838b0cacc43ae5a735cbbcefce7833b](https://github.com/SDP42/taskforge-os/tree/926f7b43c838b0cacc43ae5a735cbbcefce7833b) |
| Vivek1461/CodingFactory | `fec1a2a0482c8a833781d66eb902eb81805bbf27` | [3492af1e6bcb4655326edf104f7efd5308466a6e](https://github.com/Vivek1461/CodingFactory/tree/3492af1e6bcb4655326edf104f7efd5308466a6e) |
| vj-io/crucible | `898e6981ca2b15300c4bd7d3b228236041af36bd` | [006b489041593e73ab0f68b27a42fb8f69df0d18](https://github.com/vj-io/crucible/tree/006b489041593e73ab0f68b27a42fb8f69df0d18) |

## All 155 public-artifact visibility scores

These are evidence-navigation checklist points, not quality scores. A 100 does not certify a perfect implementation. Every snapshot is pinned; a low score means little visible evidence under this checklist, not demonstrated runtime failure. Readiness links may point to a newer explicitly reviewed commit.

| Repository / visibility snapshot | Visibility /100 | Readiness /100 | Event identity |
|---|---:|---|---|
| [24ume096-star/taskforge](https://github.com/24ume096-star/taskforge/tree/12f944210d948da55f40f8de70c7f5f015572132) | 85 | 90 ±10 | Event unverified |
| [AbhishekKantharia/innodata-coding-task-factory](https://github.com/AbhishekKantharia/innodata-coding-task-factory/tree/e88767f72f4fe0d959e2061094bd143edfca1648) | 57 | Not deeply assessed | India signal (self-described) |
| [Abhishekkumar071/innodata-coding-task-factory](https://github.com/Abhishekkumar071/innodata-coding-task-factory/tree/ce4c2b259f211eaf4af4e221d9076e0a0166d5b3) | 62 | Not deeply assessed | India signal (self-described) |
| [abhitorch81/Innodata](https://github.com/abhitorch81/Innodata/tree/2d449264d14725c3d38243565c298adc44ccf0f0) | 53 | Not deeply assessed | Event unverified |
| [aditya-somani/PatchForge](https://github.com/aditya-somani/PatchForge/tree/51a6adc030774e2f37d8b19cf572591b00b0a730) | 28 | 51 ±10 | Event unverified |
| [Aditya5-cloud/innodata-coding-task-factory](https://github.com/Aditya5-cloud/innodata-coding-task-factory/tree/860e9152d299320a595d585ba4271ff3424fbba3) | 90 | Not deeply assessed | India signal (self-described) |
| [akagyani/Forgebench-](https://github.com/akagyani/Forgebench-/tree/fc731502c9bca5b6ccd6d7ddf2c4bc0b7911dd67) | 62 | Not deeply assessed | Event unverified |
| [AKSHAT-yash-107/Tyss](https://github.com/AKSHAT-yash-107/Tyss/tree/8fc36fac5282e160bb51d4abc0a2d25d45381805) | 75 | Not deeply assessed | Event unverified |
| [akshattiwarii/Coding-Task-Factory](https://github.com/akshattiwarii/Coding-Task-Factory/tree/e2b0addfb28029ee4711858fb59ff6552af7d391) | 80 | Not deeply assessed | Event unverified |
| [Akshu1245/taskfactory](https://github.com/Akshu1245/taskfactory/tree/2a523ffbf1df24c094883038c0c624edb28fcde8) | 48 | Not deeply assessed | Event unverified |
| [Akshu1245/taskfactory-execution-lab](https://github.com/Akshu1245/taskfactory-execution-lab/tree/5d214cece69c6a30a67b92796c5042876e6492a7) | 48 | Not deeply assessed | Event unverified |
| [aman1245678/innotask-factory](https://github.com/aman1245678/innotask-factory/tree/85f9adfd752c0f04eb27952455c2e7f8f7e5296f) | 13 | Not deeply assessed | India signal (self-described) |
| [amankumar7571/innodata-coding-task-factory](https://github.com/amankumar7571/innodata-coding-task-factory/tree/713a3d3f32fd1753ff85ec6d4031b14bbc57211e) | 70 | Not deeply assessed | India signal (self-described) |
| [amarjit03/coding_factory](https://github.com/amarjit03/coding_factory/tree/a0fb2da89b24ba26959c34bddcc176124b0ace14) | 85 | Not deeply assessed | Event unverified |
| [AndyChaudhary/innodata-task-factory](https://github.com/AndyChaudhary/innodata-task-factory/tree/82f3d37eb6fa5a27d12830087d6ab88d275c7927) | 55 | Not deeply assessed | Event unverified |
| [anuragmanik7-rgb/innodata-task-factory](https://github.com/anuragmanik7-rgb/innodata-task-factory/tree/971f8d9f200fcd46a9f12768142a9a6b4d094fb6) | 75 | Not deeply assessed | Event unverified |
| [AnuranjanJain/Innodata-26](https://github.com/AnuranjanJain/Innodata-26/tree/e6663779991d5f08117d315671ed06e6e7b44419) | 32 | Not deeply assessed | India signal (self-described) |
| [AnushkaIndeed/Seamwright](https://github.com/AnushkaIndeed/Seamwright/tree/d96a810adbac3c0fa3e9686dfa2ca8a75a245343) | 55 | Not deeply assessed | Event unverified |
| [AnushreeKasturi/-innodata-taskfactory](https://github.com/AnushreeKasturi/-innodata-taskfactory/tree/d9320afe6dfffafa328d4c2cd36bd890d7796067) | 58 | Not deeply assessed | Event unverified |
| [aravind-showcasemetech/innodata-task-factory](https://github.com/aravind-showcasemetech/innodata-task-factory/tree/076c19ce0be3bffac49fdfd791f2108d51f659e6) | 70 | Not deeply assessed | Event unverified |
| [architmishra-15/coding-task-factory](https://github.com/architmishra-15/coding-task-factory/tree/2f0b40404181452307da34a58b96e16499360ddc) | 56 | Not deeply assessed | Event unverified |
| [ashutoshrana77/innodata-hackathon](https://github.com/ashutoshrana77/innodata-hackathon/tree/c700adabd9f3b9fadc196d90cc74f5c52a65b6a8) | 38 | Not deeply assessed | Event unverified |
| [atharva-awade/Innodata-Team-Synora](https://github.com/atharva-awade/Innodata-Team-Synora/tree/abbe659b680fb34fc218dc4ddc4a51de671d06c8) | 80 | Not deeply assessed | Event unverified |
| [AthulRm18/Tessera](https://github.com/AthulRm18/Tessera/tree/9656c665916361aed4987dbf1fb68bb7f7ec6213) | 90 | 90 ±10 | Event unverified |
| [atulsatewal/innodata-task-factory](https://github.com/atulsatewal/innodata-task-factory/tree/c1fb0a9282a8b0b1cad0fc33a03d71694d4abbdd) | 70 | 93 ±10 | Event unverified |
| [avanijain006/coding-task-factory](https://github.com/avanijain006/coding-task-factory/tree/ad9c6f9b075b2aa6a739f7c2ee0f5ecc8eb35b1d) | 38 | Not deeply assessed | Event unverified |
| [balramcomplex-dotcom/Code-Task-Factory](https://github.com/balramcomplex-dotcom/Code-Task-Factory/tree/13d0af983079868b359f9f06e8ccbc49a0d8e8c4) | 70 | Not deeply assessed | Event unverified |
| [bananadonn/InnnodataHack2026](https://github.com/bananadonn/InnnodataHack2026/tree/37f25d1a0015c71b29df80aacb397932f8a15415) | 66 | 45 ±10 | Event unverified |
| [Beastknight933/innodata](https://github.com/Beastknight933/innodata/tree/ac6da2da0a676ef59fbb3e198b494c86c37852aa) | 71 | Not deeply assessed | Event unverified |
| [bharath0757/TaskForgeAI](https://github.com/bharath0757/TaskForgeAI/tree/f7b8865af50c43148d2ab88b299a65b75e4b50de) | 67 | Not deeply assessed | Event unverified |
| [bhaskarkota-lab/innodata-click-task-factory](https://github.com/bhaskarkota-lab/innodata-click-task-factory/tree/fdcc6d7e2bd67d25d41373c6e061afb973f8f385) | 70 | Not deeply assessed | Event unverified |
| [bhaveshmadisetty/ClauseForge](https://github.com/bhaveshmadisetty/ClauseForge/tree/45547275aa357d5378334557e6e0f3ac387ee3fd) | 100 | 92 ±10 | India signal (self-described) |
| [BR2005/coding-task-factory](https://github.com/BR2005/coding-task-factory/tree/d027c1b5f3c9cc73c5baf42d3f1a3d08bac8df42) | 38 | Not deeply assessed | Event unverified |
| [Darshilmodi15/kiln-task-factory](https://github.com/Darshilmodi15/kiln-task-factory/tree/ca5f1360569e352604154db9304fe4fe4eeeede5) | 95 | 91 ±10 | Event unverified |
| [deepakkumar-deb/InnoData-Hackathon](https://github.com/deepakkumar-deb/InnoData-Hackathon/tree/8c795502e8c19e026d2052b6ed7629e76eb65af6) | 75 | Not deeply assessed | Event unverified |
| [deepaksaranay/click-task-factory](https://github.com/deepaksaranay/click-task-factory/tree/a682390602f7bfa8f66fb7bb463edfcfc22e466d) | 75 | Not deeply assessed | Event unverified |
| [devansh-saxena-here/mirai-coding-task-factory](https://github.com/devansh-saxena-here/mirai-coding-task-factory/tree/0caab5c0070ea81c139d5161a2dc2fd95a6d2f3b) | 43 | Not deeply assessed | Event unverified |
| [Dinesh431786/Crosscheck](https://github.com/Dinesh431786/Crosscheck/tree/37b10849d5180cfa8f5ce55a7867e25bfe414cf6) | 90 | 89 ±10 | Event unverified |
| [dixit748/innodata-click-task-factory](https://github.com/dixit748/innodata-click-task-factory/tree/61d6230870fb499e95b36a3811f236c92aa915fb) | 22 | Not deeply assessed | Event unverified |
| [Gaurav06120714/task-factory](https://github.com/Gaurav06120714/task-factory/tree/1e7a52d01b1e622b4a5cc5e360b31a5c1d86d378) | 71 | Not deeply assessed | Event unverified |
| [Gupta-4388/innodata-ai-hackathon](https://github.com/Gupta-4388/innodata-ai-hackathon/tree/eadc9c74d9aa974ccac6282ff9ce9d6d21e34aa1) | 47 | Not deeply assessed | Event unverified |
| [HACKERPLAYZ41/TaskForge](https://github.com/HACKERPLAYZ41/TaskForge/tree/a5b5564510af9958e306cba26f85c08360856cb2) | 38 | Not deeply assessed | Event unverified |
| [Harshvardhan-2005/harbor-task-factory](https://github.com/Harshvardhan-2005/harbor-task-factory/tree/4122c98aed2e29518d7d1256e9c3403fa9de78f9) | 71 | Not deeply assessed | Event unverified |
| [himanshudangwal16-Gemini/innodata-harbor-task-factory](https://github.com/himanshudangwal16-Gemini/innodata-harbor-task-factory/tree/8049c708e37012b882277ced86b4c4b0c2e30ebb) | 60 | Not deeply assessed | Event unverified |
| [himanshusar123/task-factory](https://github.com/himanshusar123/task-factory/tree/15c5988f7ee059eb4bc8b1a3653628213fd06b4e) | 23 | Not deeply assessed | Event unverified |
| [Immortal-CyberGuy/patchwitness-coding-task-factory](https://github.com/Immortal-CyberGuy/patchwitness-coding-task-factory/tree/c24b329eecd0426f491c543ff3b84ee2b850f601) | 75 | Not deeply assessed | Event unverified |
| [itsmerbk/coding-task-factory](https://github.com/itsmerbk/coding-task-factory/tree/8d76e2b13fb1419b4375e08791ddbfa4b800d8aa) | 60 | Not deeply assessed | Event unverified |
| [jahnavikulkarnii/crucible-task-foundry](https://github.com/jahnavikulkarnii/crucible-task-foundry/tree/67d8359583642b7ae329ab422743288d856646ca) | 85 | 88 ±10 | Event unverified |
| [jashann016/innodata-task-factory](https://github.com/jashann016/innodata-task-factory/tree/ef01bdbcef6d299b004d8bf004f29bf04e9e0711) | 50 | Not deeply assessed | Event unverified |
| [JayDev-27/innodata-task-factory](https://github.com/JayDev-27/innodata-task-factory/tree/bbe697240d14c6c63e5769d821b18d9d8bb9d390) | 60 | Not deeply assessed | Event unverified |
| [Jeffreyryan2005/HarborForge](https://github.com/Jeffreyryan2005/HarborForge/tree/60d2d1da60fc8f6e65040c678b803f135f0d9232) | 75 | Not deeply assessed | Event unverified |
| [KAMALESH-1707/coding-task-factory](https://github.com/KAMALESH-1707/coding-task-factory/tree/ee5f94b0e829ee316fdc225fd5e478df67a9d332) | 90 | Not deeply assessed | Event unverified |
| [Karanchhunchha/coding-task-factory](https://github.com/Karanchhunchha/coding-task-factory/tree/e8b074e258ce975648f0c317ba16480cd84606dd) | 61 | Not deeply assessed | India signal (self-described) |
| [khamirdesai/Gauntlet-SEC](https://github.com/khamirdesai/Gauntlet-SEC/tree/58df32af4e178d4bee750eb71b468e276be7103b) | 80 | 92 ±10 | India event (user-specified) |
| [KoderOP/CodingTaskFactory](https://github.com/KoderOP/CodingTaskFactory/tree/086078f3a91ed37f414dfbbcfe276030d3ce9861) | 75 | Not deeply assessed | Event unverified |
| [KomalSrinivasan/certified-task-factory](https://github.com/KomalSrinivasan/certified-task-factory/tree/997dc22d526c92eb0439586c58e85abf9fba98f6) | 76 | 89 ±10 | Event unverified |
| [krank-09/innodata-coding-task-factory](https://github.com/krank-09/innodata-coding-task-factory/tree/9233e0900e0412fc60555c7e59a117044773ca5c) | 47 | Not deeply assessed | Event unverified |
| [krishkake69-code/innodata](https://github.com/krishkake69-code/innodata/tree/c3814401cc9c70f1e538472f66274d6cb441019f) | 61 | Not deeply assessed | Event unverified |
| [Krrishkumar125/zod-task-factory](https://github.com/Krrishkumar125/zod-task-factory/tree/1e9bf5a9c48d5823fe285d59040b6dd10c7f36e3) | 75 | Not deeply assessed | Event unverified |
| [KumariShambhavi/click-task-factory](https://github.com/KumariShambhavi/click-task-factory/tree/a3d59d2caa0a102249b408eb9e280c8320f052a9) | 50 | Not deeply assessed | Event unverified |
| [kushprajapati2202/VeriLoom](https://github.com/kushprajapati2202/VeriLoom/tree/4e676d64afdc09175b2f9322d6f6b972666247e6) | 61 | Not deeply assessed | Event unverified |
| [lakshay57112/taskforge](https://github.com/lakshay57112/taskforge/tree/bebc07e06bc586b5180ef99bb3ddb9f873bc020c) | 42 | Not deeply assessed | Event unverified |
| [lakshman-rs/INNODATA-AI-HACKATHON](https://github.com/lakshman-rs/INNODATA-AI-HACKATHON/tree/446ccfb51475d77ecbfd9a864a7903f58790e02a) | 65 | Not deeply assessed | Event unverified |
| [mahima-2423/harbor-geobharat-task-factory](https://github.com/mahima-2423/harbor-geobharat-task-factory/tree/190d3f2d2ea81fc12a1728f3a6351f5a6b7a549e) | 0 | Not deeply assessed | Event unverified |
| [Mandagiri97/Innodata-trace1-click-task-factory](https://github.com/Mandagiri97/Innodata-trace1-click-task-factory/tree/ba031bdae947eee27297a3e9d6d5f5dcfc4af495) | 60 | Not deeply assessed | Event unverified |
| [manikandan-scientist/zod-task-forge](https://github.com/manikandan-scientist/zod-task-forge/tree/91181a470d0861412cb85e6a8b2e177e81787b98) | 28 | Not deeply assessed | Event unverified |
| [MayurCode2/InnodataAIHackathon](https://github.com/MayurCode2/InnodataAIHackathon/tree/6d7d722ea9c22ec2d35c52cd3684919cbb2f8ee4) | 33 | Not deeply assessed | Event unverified |
| [MdIbuA/innodata-task-factory](https://github.com/MdIbuA/innodata-task-factory/tree/115246f44b78b10d84a0ea443b6e7713c4457391608fb31abc7264aa9142c885) | 80 | Not deeply assessed | Event unverified |
| [misterA-2406/MUTATION_GATE](https://github.com/misterA-2406/MUTATION_GATE/tree/681dec70c502ca1797448ad1ea3e32d9495b8b94) | 60 | Not deeply assessed | Event unverified |
| [mk-tdev/coding-task-factory](https://github.com/mk-tdev/coding-task-factory/tree/07736610e7152db800277d3f4976eb67c4b8098a) | 100 | Not deeply assessed | Event unverified |
| [mohammedrehan143/coding_Task_factory](https://github.com/mohammedrehan143/coding_Task_factory/tree/c5eaae4978758111127c02a615191c2d5a5755ba) | 55 | Not deeply assessed | Event unverified |
| [MSAbhishek22/forgebench](https://github.com/MSAbhishek22/forgebench/tree/7504bede4363da1def966a13a8ab08ca7c694831) | 41 | Not deeply assessed | Event unverified |
| [muthukrishnan2244/AutonomousCodeFactory](https://github.com/muthukrishnan2244/AutonomousCodeFactory/tree/f1a7ecb2838010dec8b7297b3dc830d439f8e898) | 51 | Not deeply assessed | Event unverified |
| [Nagaraj1399/coding-task-factory](https://github.com/Nagaraj1399/coding-task-factory/tree/9ed1e6d4043024e692ab40ac4e24c21f28f6d588) | 66 | Not deeply assessed | Event unverified |
| [nagulapallidheeraj08-star/innodata-click-tasks](https://github.com/nagulapallidheeraj08-star/innodata-click-tasks/tree/8d6ef4c97bd3cf3b87c8ad3e4f513349cfe480ea) | 55 | Not deeply assessed | Event unverified |
| [NAME-ASHWANIYADAV/innoforge_backend](https://github.com/NAME-ASHWANIYADAV/innoforge_backend/tree/d085cac8f022a00ee6bbc2db63d9bbcac81a5a55) | 82 | Not deeply assessed | Event unverified |
| [NAME-ASHWANIYADAV/innoforge_frontend-](https://github.com/NAME-ASHWANIYADAV/innoforge_frontend-/tree/eb469207172bc339a271e156e297f08b51934f3a) | 23 | Not deeply assessed | Event unverified |
| [Niranjan-js/code-analyser_Niranjan](https://github.com/Niranjan-js/code-analyser_Niranjan/tree/dd711fe69560cd7f55b1b877fa5eb3a5fafd8e6e) | 81 | Not deeply assessed | Event unverified |
| [niranjangowdakm423-gif/code-factory](https://github.com/niranjangowdakm423-gif/code-factory/tree/bf4159ff1c4fca83ea7321c7e0e6a22444c55a99) | 56 | Not deeply assessed | Event unverified |
| [nithinj25/innovate_hackathon](https://github.com/nithinj25/innovate_hackathon/tree/16bb68a17db94f31952731506d06ea57c18ec0cb) | 62 | Not deeply assessed | Event unverified |
| [noble02487-lgtm/innodata-coding-task-factory](https://github.com/noble02487-lgtm/innodata-coding-task-factory/tree/19bf6b427e4c646300b485f2830933a1fc7342f4) | 60 | Not deeply assessed | Event unverified |
| [Pandyashweta/N01.EXE](https://github.com/Pandyashweta/N01.EXE/tree/f54a96fb03ef6cc430408e562089c59c1c4c9b07) | 47 | Not deeply assessed | Event unverified |
| [parshuthebad/innodata-click-task-factory](https://github.com/parshuthebad/innodata-click-task-factory/tree/03a3cea304f7ab14e78be41dc312fbeb1060b8be) | 37 | Not deeply assessed | Event unverified |
| [Pavan3030-pr/CodeForge-AI](https://github.com/Pavan3030-pr/CodeForge-AI/tree/b0af14fae970c8c026f227060270f5e68e251619) | 58 | Not deeply assessed | Event unverified |
| [Piyushsingh521/click-task-factory](https://github.com/Piyushsingh521/click-task-factory/tree/89925d930f17d06b7b66e2ba57d4822dd439061f) | 70 | Not deeply assessed | Event unverified |
| [Pr1ncePS2002/incidentforge](https://github.com/Pr1ncePS2002/incidentforge/tree/e87d001681eb314c6d78af20943ff13e982a8590) | 85 | 88 ±10 | Event unverified |
| [pranavg21/coding-task-factory](https://github.com/pranavg21/coding-task-factory/tree/db22c55e74082ccf02761f97bc00b95ec8216f4f) | 57 | Not deeply assessed | Event unverified |
| [Pranjal360Agarwal/interaction-map-task-factory](https://github.com/Pranjal360Agarwal/interaction-map-task-factory/tree/e5931c8d3cd48147da199981369a7c525830cf4d) | 65 | Not deeply assessed | Event unverified |
| [Prateek-bharatreachdsp/taskwright](https://github.com/Prateek-bharatreachdsp/taskwright/tree/e983554c89a1f5c1e875d9f48fd574078b369ed9) | 65 | Not deeply assessed | Event unverified |
| [Pratyush-Panda-2006/innodata-coding-task-factory](https://github.com/Pratyush-Panda-2006/innodata-coding-task-factory/tree/e87a98d012a0ae92dc4c47e60cdb0b0ae6882a9b) | 50 | Not deeply assessed | Event unverified |
| [priyamsinghjhs/KODE_FACTORY](https://github.com/priyamsinghjhs/KODE_FACTORY/tree/f1000617c1d1a8a61f66cc558e23cb5c17299d3d) | 71 | Not deeply assessed | Event unverified |
| [priyansh-narang2308/crucible](https://github.com/priyansh-narang2308/crucible/tree/06037dade2615317689b41f4f0931282f115ef4e) | 85 | Not deeply assessed | Event unverified |
| [psp2535/Innodata_CodePulse](https://github.com/psp2535/Innodata_CodePulse/tree/7e0cca59c241cf44360bb663175fb9547c06d251) | 85 | Not deeply assessed | Event unverified |
| [psraghothamrao8/tasksmith](https://github.com/psraghothamrao8/tasksmith/tree/835f5668e3e251b9a5595020b53adaeb1475a860) | 65 | 89 ±10 | Event unverified |
| [PulkitAg13/Innodata-Hackathon](https://github.com/PulkitAg13/Innodata-Hackathon/tree/a53f3e95431477689eaf312d2f28595e7665d11a) | 47 | Not deeply assessed | Event unverified |
| [PVDPrakash1/zod-task-factory](https://github.com/PVDPrakash1/zod-task-factory/tree/6fc82a8a1ec80ba7c5a46d71f4bb64425a3e0d24) | 61 | Not deeply assessed | Event unverified |
| [raazrohit9878/Coding-Task-Factory](https://github.com/raazrohit9878/Coding-Task-Factory/tree/6bb7f5526cfd0c91d1d0f8eec7c773a8e36bbc4a) | 66 | Not deeply assessed | Event unverified |
| [Ragavan01/innodata-coding-task-factory](https://github.com/Ragavan01/innodata-coding-task-factory/tree/4e5211bb635907bf9ff759ad583b691ab646057b) | 85 | Not deeply assessed | Event unverified |
| [Rahulchaube1/taskforge-ai-coding-task-factory](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/tree/886fb63a9dfd4707eec94202bf9011e8f2de7b81) | 85 | 83 ±10 | Event unverified |
| [rajputshubhh21/Coding-Task-Factory](https://github.com/rajputshubhh21/Coding-Task-Factory/tree/b290af2e6a8af3e1147dc63334bf831365cbf2f8) | 13 | Not deeply assessed | Event unverified |
| [rakshitsharm888-lab/h](https://github.com/rakshitsharm888-lab/h/tree/978f2957e4f84c22b8035db8f16c15f8384b5299) | 60 | Not deeply assessed | Event unverified |
| [RamcharanRajpurohit/innodata-task-factory](https://github.com/RamcharanRajpurohit/innodata-task-factory/tree/1bf366333e7de3091daf51a601c34e05f16a032e) | 80 | Not deeply assessed | Event unverified |
| [rangapprasathsri-web/coding-task-factory](https://github.com/rangapprasathsri-web/coding-task-factory/tree/d38aefc8b8ff82085e936ea261dc1db6c1a99ed4) | 61 | Not deeply assessed | Event unverified |
| [Ranjeet7680/AI-Powered-Coding-Challenge-Developer-Assessment-Platform](https://github.com/Ranjeet7680/AI-Powered-Coding-Challenge-Developer-Assessment-Platform/tree/de3d334d05ae05f55db9ba6c9d1f9bfe76966402) | 75 | Not deeply assessed | Event unverified |
| [rohilkohli/coding-task-factory](https://github.com/rohilkohli/coding-task-factory/tree/9a689341d9c530dbcffde8778bc5f17de1250058) | 76 | Not deeply assessed | Event unverified |
| [Royalbulls/ROYAL-BULLS-ONE-AI-BENCHMARK-FACTORY](https://github.com/Royalbulls/ROYAL-BULLS-ONE-AI-BENCHMARK-FACTORY/tree/5553e1a28bca019ea2a494a057a571e62416741b) | 28 | Not deeply assessed | Event unverified |
| [rudracodesdev/innodata-coding-task-factory](https://github.com/rudracodesdev/innodata-coding-task-factory/tree/f840bfe09e34bb914a1a08c8856b90e7e93ada81) | 60 | Not deeply assessed | Event unverified |
| [sable-gayatri/CodeForge](https://github.com/sable-gayatri/CodeForge/tree/8bbaae3de8a254f107e4917b886e4f44191b4499) | 27 | Not deeply assessed | Event unverified |
| [sakhareritesh/escapevelocity-innodata2026](https://github.com/sakhareritesh/escapevelocity-innodata2026/tree/ea889e7ca2849a1f863841d8746cc4b4d26cef1a) | 70 | Not deeply assessed | Event unverified |
| [samikshabagri/Innodata-AI](https://github.com/samikshabagri/Innodata-AI/tree/c1e94e0f26be145d24bbce9e4e1f14521e2b301d) | 85 | Not deeply assessed | Event unverified |
| [SamratKumar29/SpecForge](https://github.com/SamratKumar29/SpecForge/tree/7213d5fde6e94a1b1a2faaa21437187ddeaa76f2) | 23 | Not deeply assessed | Event unverified |
| [Sanjaycs096/BENCHFORGE-AI](https://github.com/Sanjaycs096/BENCHFORGE-AI/tree/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7) | 56 | 57 ±10 | Event unverified |
| [savvydatacloudconsulting/taskforge](https://github.com/savvydatacloudconsulting/taskforge/tree/0f3cea401580dc32705f9c02702bdfb3b1ffed6c) | 85 | Not deeply assessed | Event unverified |
| [SDP42/taskforge-os](https://github.com/SDP42/taskforge-os/tree/4a3934a0f8784a0416d91a55f3e110674fd1dfb2) | 95 | Not deeply assessed | Event unverified |
| [shaikasadahmed2k23/click-task-factory](https://github.com/shaikasadahmed2k23/click-task-factory/tree/41d49e9b101d7ea206e518a215060fb2b0b1caa5) | 90 | Not deeply assessed | Event unverified |
| [sham-cyber/Hackathon-repo-checker](https://github.com/sham-cyber/Hackathon-repo-checker/tree/87e570d34e7062f8ef8ffcf0e0501a49299e84ab) | 65 | Not deeply assessed | Event unverified |
| [Shine-5705/repomint](https://github.com/Shine-5705/repomint/tree/d3d0cb40637cbeaeb0229bee50ea25bea856ce6f) | 80 | Not deeply assessed | Event unverified |
| [SHIVA25052007/taskforge](https://github.com/SHIVA25052007/taskforge/tree/33d959dedd96419d6a00b6ea2a9a624642774e1e) | 47 | Not deeply assessed | Event unverified |
| [shivangsaxena1011/Innodata-AI-Hackathon](https://github.com/shivangsaxena1011/Innodata-AI-Hackathon/tree/a3330b55b4313be328c9f26a7076e567922c2aef) | 90 | Not deeply assessed | India signal (self-described) |
| [shivanshuJags/innodata-hackathon](https://github.com/shivanshuJags/innodata-hackathon/tree/8d59c15355bd30b730de40972078386f678ea79e) | 70 | Not deeply assessed | Event unverified |
| [shrey159/innodata-code-task-factory](https://github.com/shrey159/innodata-code-task-factory/tree/cc3f2a3e391a92676f3aaec34b44e84d0271f250) | 67 | Not deeply assessed | India signal (self-described) |
| [shwetamauryak/innodata-coding-task-factory](https://github.com/shwetamauryak/innodata-coding-task-factory/tree/7c60bdf1f0323eb739304345821c846510c56697) | 70 | Not deeply assessed | Event unverified |
| [sibun-07/click-factory](https://github.com/sibun-07/click-factory/tree/b1085f237a9eb228658f62af75c65460e338db0d) | 33 | Not deeply assessed | Event unverified |
| [Siddesh3108/innodata-click-task-factory](https://github.com/Siddesh3108/innodata-click-task-factory/tree/7af21126178f2d065399650d1de240fc2ef18dde) | 42 | Not deeply assessed | Event unverified |
| [sk9836413/coding-task-factory](https://github.com/sk9836413/coding-task-factory/tree/3ab51cb12cd210661a1007d979990b823c3484b7) | 75 | Not deeply assessed | Event unverified |
| [snehakalyankar26-del/forge-harbor](https://github.com/snehakalyankar26-del/forge-harbor/tree/befa0a2aec8c1c26e5de973c32f6362ca111ff5b) | 65 | Not deeply assessed | Event unverified |
| [somdipto/taskforge](https://github.com/somdipto/taskforge/tree/a4ffe482b81a9584c9b09e583f603403d5323f1a) | 50 | Not deeply assessed | Event unverified |
| [somuai/ForgeBench](https://github.com/somuai/ForgeBench/tree/c46dfe145ea9d85a90038960799ec5db7c07a93f) | 62 | Not deeply assessed | Event unverified |
| [sonalim549-alt/FORGEBENCH-CODING-TASK-FACTORY](https://github.com/sonalim549-alt/FORGEBENCH-CODING-TASK-FACTORY/tree/058179e6ac44f346fcb47d04089c0857d2b10fc6) | 60 | Not deeply assessed | Event unverified |
| [sonawanelalit574/Coding-task-factory](https://github.com/sonawanelalit574/Coding-task-factory/tree/7112d8d1bd622c9286c42e7baaf20fbf7cd72c38) | 37 | Not deeply assessed | Event unverified |
| [Sourabh130/ClickForge-Innodata-AI-Hackathon](https://github.com/Sourabh130/ClickForge-Innodata-AI-Hackathon/tree/85acc986f8bafe8491db9b47801104a0ccef13e6) | 75 | Not deeply assessed | Event unverified |
| [sreenivasivbieb/task-factory](https://github.com/sreenivasivbieb/task-factory/tree/405b2535bbcea639e1fcd80c5da01a036bf21ac5) | 81 | Not deeply assessed | Event unverified |
| [sripaadvaliveru/repoforge](https://github.com/sripaadvaliveru/repoforge/tree/31cba9f13edded6ff2d6cc36da913680b7fc15c1) | 71 | Not deeply assessed | Event unverified |
| [sughan-pv770/click-coding-task-factory](https://github.com/sughan-pv770/click-coding-task-factory/tree/0d6496529349588faef0751e76531666900bbef4) | 80 | Not deeply assessed | Event unverified |
| [Suman-Maitreya/taskforge](https://github.com/Suman-Maitreya/taskforge/tree/54b63dc7f11b1558300ba30d6b75b57228214b52) | 70 | Not deeply assessed | Event unverified |
| [SuprabhatKumar99/MIRAI](https://github.com/SuprabhatKumar99/MIRAI/tree/0b71a8fe6b3c633699a1dc803e013cef9c82f154) | 70 | Not deeply assessed | Event unverified |
| [sureshsoft09/Innodata-coding-task-factory](https://github.com/sureshsoft09/Innodata-coding-task-factory/tree/d82c8e0dea76f97253d38afa200a9ca5ade1c64d) | 85 | Not deeply assessed | Event unverified |
| [swapnilchaudhari007/innodata-task-factory](https://github.com/swapnilchaudhari007/innodata-task-factory/tree/8669504c2fc57762fa3de80ffe856f56a91c5997) | 95 | Not deeply assessed | Event unverified |
| [swarnnim/coding-task-factory](https://github.com/swarnnim/coding-task-factory/tree/87addb9b7abd65b56cee3e99f786c8a4af21aa8f) | 80 | Not deeply assessed | India signal (self-described) |
| [tianluoboding/team4_track1](https://github.com/tianluoboding/team4_track1/tree/9bd82dc0d896f58ca99d4411fec30ee60e40cae7) | 73 | Not deeply assessed | Event unverified |
| [trinetrasoft/triverify-task-factory](https://github.com/trinetrasoft/triverify-task-factory/tree/2abcceb558e0547a418bd48276ad7c3f487ef990) | 76 | 83 ±10 | Event unverified |
| [TUSHARARORATA/kiln-task-factory](https://github.com/TUSHARARORATA/kiln-task-factory/tree/21bfa5d01c5adb369bc69cfa0f5e2e45c2e4ce47) | 55 | Not deeply assessed | Event unverified |
| [ununn658-bot/Taskforge-](https://github.com/ununn658-bot/Taskforge-/tree/b9b150375ff207b041226ecddd05b1bec9593789) | 5 | Not deeply assessed | Event unverified |
| [vaavgit/innodata-coding-task-factory](https://github.com/vaavgit/innodata-coding-task-factory/tree/dbcce0d358688dae080e5b9ff936e28ef18d00a8) | 80 | Not deeply assessed | India signal (self-described) |
| [Vani691/innodata-click-task-factory](https://github.com/Vani691/innodata-click-task-factory/tree/c02c51a1d4a84c817fdcbc52c2f81ff6f8d198c8) | 70 | Not deeply assessed | Event unverified |
| [vijaymahes9080/AI-Hackathon](https://github.com/vijaymahes9080/AI-Hackathon/tree/6bd69d3c75397337d858a51b90ad6893ed6b88eb) | 51 | Not deeply assessed | Event unverified |
| [vikas200267/veritasforge-ai](https://github.com/vikas200267/veritasforge-ai/tree/8920b4294d03192ae1146b8f43783167215f878b) | 77 | Not deeply assessed | Event unverified |
| [vikasgupta37/CodeFoundry](https://github.com/vikasgupta37/CodeFoundry/tree/8fb89bec034b39e0748d1f6b3370c1409b6411d7) | 66 | Not deeply assessed | Event unverified |
| [vishalmishra369/TASKFORGE](https://github.com/vishalmishra369/TASKFORGE/tree/6c027b336170e3f721e396026b5d527d726ca16e) | 42 | Not deeply assessed | Event unverified |
| [vishwa724/innodata-coding-task-factory](https://github.com/vishwa724/innodata-coding-task-factory/tree/a3576cfd3e7c4d24f800e7744593ca8535cb6bdc) | 75 | Not deeply assessed | Event unverified |
| [Vivek1461/CodingFactory](https://github.com/Vivek1461/CodingFactory/tree/fec1a2a0482c8a833781d66eb902eb81805bbf27) | 37 | Not deeply assessed | Event unverified |
| [vj-io/crucible](https://github.com/vj-io/crucible/tree/898e6981ca2b15300c4bd7d3b228236041af36bd) | 70 | 93 ±10 | India signal (self-described) |
| [yash4515/codebase](https://github.com/yash4515/codebase/tree/489d68d70e0e43b30b61c78234e6cae92b0124d8) | 60 | Not deeply assessed | India signal (self-described) |
| [yashikadhawral/innodata-ai](https://github.com/yashikadhawral/innodata-ai/tree/63268043b44479783e415969fa22042c2a4c3c8c) | 85 | Not deeply assessed | Event unverified |
| [Youngmaster0304/Benchsmith](https://github.com/Youngmaster0304/Benchsmith/tree/e30d2144991efc736589de74c278b3777873ef25) | 65 | Not deeply assessed | Event unverified |

## Limits

- Readiness uncertainty±10 is a judgmental sensitivity band, not a statistical confidence interval.
- Visibility scores and readiness estimates are different metrics; never combine their rankings.
- Private/unindexed repositories and verified registrations are outside this review.
- An automated safety check blocked a stronger report-forgery test; it remains unverified.
- Model infrastructure errors and development reviews never count as completed benchmark observations.
