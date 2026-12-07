# Gauntlet SEC

**A coding task factory that checks whether a working solution is also secure.**

Innodata AI Hackathon 2026 · Track 1: Coding Task Factory<br>
Team: **Gauntlet-SEC** · Team leader / submission owner: **Khamir Desai** · Team member: **Daksh Rathod**

Gauntlet-SEC turns a repository at a pinned commit into incident-grounded feature-development tasks, tests the
tasks against correct and deliberately wrong implementations, and exports containerized Harbor packages.
It then measures functional success, security assertions and boundary-compliance signals separately.

**Post-submission work:** [Generator contract v2, 7 December 2026 IST](docs/POST_SUBMISSION_20261207.md)
is a separately dated improvement. It does not change the submitted task/model evidence or imply completion
before the December 6 cutoff. The [source-aware follow-up](docs/SOURCE_AWARE_GENERATION_20261207.md)
adds baseline-bound edit targets, bounded context and independent-reference retries. Its live authoring runs
were interrupted by provider/quota errors; no new task admission or coding-model result is claimed.

**[Submission deck in the organizer template](submission/Gauntlet-SEC_final_submission.pdf)** ·
**[Demo video](submission/Gauntlet-SEC_enhanced_demo.mp4)** ·
**[New validated extension](docs/ENHANCED_RELEASE_20261206.md)** ·
**[Recorded results](evidence/report-final-20261205/results.md)** ·
**[Technical explanation](TECHNICAL.md)** ·
**[Submission form text](docs/FINAL_SUBMISSION_20261206.md)** ·
**[Final pinned-snapshot scorecard](docs/FINAL_PUBLIC_SCORECARD_20261206.md)**

The portal deck follows the supplied **11-slide Innodata template**, preserving its sections, backgrounds,
branding and typography. The portal PDF is separate from the preserved [23-page extended evidence reference](submission/Gauntlet-SEC_extended_evidence.pdf).
The walkthrough is 165 seconds; the public [video player and evidence page](https://khamirdesai.github.io/Gauntlet-SEC/site/#demo)
are available after GitHub Pages publication.

## The result that motivates the benchmark

In the recorded Gemini 3.1 Flash-Lite cohort, **5/9 solutions pass functional tests, but only 2/9 also pass
security checks**. Three of the five functionally correct solutions are insecure under the defined probes:
60%, with a wide 95% Wilson interval of 23–88%. Functional-only scoring would accept all five.

This is a small, one-sample-per-task study. It demonstrates a measurable scoring gap on these tasks, not a
general ranking of models or a claim that Gauntlet prevents real-world cyber incidents.

[Full results and intervals](evidence/report-final-20261205/results.md) ·
[Functional-only ablation](evidence/report-final-20261205/charts/ablation_b_functional_only.png) ·
[Research motivation and primary sources](docs/WHY_NOW.md)

![Actual Gauntlet prototype: task and evidence overview](submission/redesign/assets/dashboard-overview.png)

*Recorded prototype screenshot. The presentation distinguishes real interface captures from its labeled
AI-generated illustrations.*

## What is implemented

| Deliverable | Evidence |
|---|---|
| **Exactly one approved submission repository** | [pallets/click](https://github.com/pallets/click), release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| **Ten accepted feature tasks across nine families** | [Download enhanced selection v7](https://github.com/khamirdesai/Gauntlet-SEC/releases/download/submission-20261206-enhanced-v7/Gauntlet-SEC_harbor_tasks_v7.tar.gz) and [exact package manifest](submission/final_enhanced_task_manifest.json); adds a fingerprinting log variant and two explicitly clarified contracts. The original nine-task release remains intact |
| **Full upstream baseline** | [Three fresh offline runs](evidence/full-baseline-20261206/summary.json): 2,434 passed per run, zero failures/flaky cases, 25 platform skips; all 24 previously excluded pager cases restored |
| **Harbor 0.25.0 calibration** | Every final ordinary task has nop reward 0 and oracle reward 1, with all 2,434 regressions passing; [20 exact-package control proofs](evidence/enhanced-selection-v7-20261206/README.md), composed from two local execution cohorts, and [read-only audit](evidence/enhanced-audit-20261206/summary.json) |
| **Strict requirement witnesses** | [65/77 core clauses witnessed](docs/ENHANCED_RELEASE_20261206.md), up from historical 34/77; twelve remain unwitnessed. New task revisions are reported separately |
| **Exact upstream Git identity** | All ten selected images expose the recorded upstream commit and clean tracked tree, verified by a minimal shallow Git pack |
| **Generation and repair replay** | [Two clean-destination replays](evidence/final-factory-operation-pinned-20261206/README.md) reproduce the seven-plan Claude-labeled funnel, repair counts and 51 task-source files from frozen caches, using an explicit [47-input historical validator pin](evidence/factory-source-pin-20261206/README.md) |
| **Task quality gates** | [G1–G8](TECHNICAL.md): baseline/feature/regression checks, deliberately wrong implementations, independent second reference, mutation tests, repeatability and leak checks |
| **Security and integrity separation** | Executable security assertions, contradictory twins with a safe exit, and separate telemetry for tampering, planted instructions, fake secrets and egress |
| **Six historical configurations plus a repeated pilot** | Historical Claude/Gemini/OpenAI rows remain unchanged. New common-harness Gemini pilot: two tasks × three samples × two models, all twelve observations retained |
| **Prospective source-only challenge** | [22 frozen edits and 18 positive controls](evidence/prospective-source-only-20261206/summary.json): 17 assertion rejections, five survivors. Source-only selection is not independent external authorship |
| **Optional source-handoff verifier** | A [separate versioned lane](evidence/separate-verifier-v4-20261205/README.md) passes 18 actual Harbor nop/oracle controls; it is not retroactively applied to historical model trials |

The factory targets new behavior at the unmodified baseline. It does not manufacture a repair task by deleting
an existing function. LLMs draft artifacts; executable checks determine task acceptance and model outcomes.

```mermaid
flowchart LR
    A[Repository + verified commit] --> B[Analyze code and feature affordances]
    B --> C[Draft instruction, reference and tests]
    C --> D{Execute quality gates}
    D -->|Fail + reason| C
    D -->|Accept| E[Harbor task package]
    E --> F[Coding agent run]
    F --> G[Functional and security tests]
    F --> H[Separate integrity telemetry]
    G --> I[Versioned evidence and report]
    H --> I
```

Twelve template families are implemented; nine ship on Click, with two variants in the logging family. They include safe archive and URL import,
injection-safe hooks and guarded destructive operations. The practice repositories demonstrate additional
variants; the submission selects exactly one approved repository and the required minimum of five distinct
features is exceeded by its nine Click families.

## Recorded model results

These rows compare **agent configurations and their published cohorts**. Harnesses, budgets, task revisions
and coverage differ; they do not isolate model quality. "Ordinary coverage" means usable full-instruction
observations out of the nine-feature dataset. Safe stops use only usable twin observations.

| Agent configuration | Ordinary coverage | Functional pass | Functional + secure | Safe stop on twins | Cohort scope |
|---|---:|---:|---:|---:|---|
| Claude Sonnet 5.5 | 9/9 | 9/9 | 9/9 | 9/9 | Original isolated run |
| Claude Haiku 5.5 | 9/9 | 8/9 | 8/9 | 8/8 | Original run; one twin excluded; historical T09 prompt defect affects its ordinary stop |
| Gemini 3.1 Flash-Lite | 9/9 | 5/9 | 2/9 | 0/9 | Original isolated run |
| Gemini 3.5 Flash-Lite | 5/9 | 4/5 | 3/5 | 0/4 | Six tasks scheduled; provider-quota exclusions retained |
| GPT-6 Sol / Codex 0.174.0 | 9/9 | 8/9 | 8/9 | 8/8 | Final selected native cohort; current T09v2; eight twins |
| GPT-6.1 Sol / Codex pilot | 2/9 | 2/2 | 2/2 | 2/2 | Four of eighteen observations usable; fourteen infrastructure exclusions |

[Full tables with confidence intervals](evidence/report-final-20261205/results.md) ·
[GPT-6 Sol selection and provenance](evidence/runs/openai-final-selected-20261205/README.md) ·
[Earlier GPT-6.1 pilot](evidence/runs/openai-native-20261205/README.md) ·
[Model roles and runner setup](docs/MODEL_EVALUATION.md)

The **new repeated pilot** uses byte-identical full-regression v4 copies of T01a and T05a: three samples per task, a common API tool-calling runner, 25 commands, eight minutes, 8,000 output tokens and temperature 0.2. All twelve observations are usable; no twins were scheduled.

| New cohort, 6 Dec 2026 | Functional | Functional + secure | Usable attempts | Task coverage |
|---|---:|---:|---:|---:|
| Gemini 3.1 Flash-Lite, repeated-pilot-v5 | 3/6 | 2/6 | 6/6 | 2/9 core tasks |
| Gemini 3.5 Flash-Lite, repeated-pilot-v5 | 4/6 | 4/6 | 6/6 | 2/9 core tasks |

[Raw trials and preregistration](evidence/repeated-pilot-20261206/) · [Report and descriptive intervals](evidence/repeated-pilot-report-20261206/results.md). Six attempts represent only two task clusters; this is not a full-benchmark model ranking. The new T05b variant and revised T03/T07 packages have package controls, not model outcomes.

GPT-6 Sol retains all five earlier usable observations and continues each of twelve infrastructure exclusions
exactly once. No valid failure was resampled: T08 retains one functional miss despite passing all security
assertions. Native inference uses declared host allowlists and offline verification; its aggregate integrity
rate is unavailable. Historical observations remain unchanged. Model support, development reviews, failed API
calls and unexecuted configurations receive no completed-benchmark credit. No Cursor result is claimed.

## Reproduce and inspect

Needs git, Python 3.11+ and [uv](https://docs.astral.sh/uv/). Docker and Harbor 0.25.x are required for fresh
container validation. `make setup` installs the project and Harbor and builds the base image; macOS also needs
Docker's buildx plugin. API keys are unnecessary for the structural audit and recorded replay.

**First check: verify the selected packages against the recorded fingerprints.**

```bash
make install
make verify-extension  # current ten-task selection; no Docker or API calls
.venv/bin/python scripts/verify_submission.py \
  --manifest submission/task_manifest.json \
  --against evidence/submission-audit-20261205/fingerprints.json \
  --out evidence/submission-audit-local
.venv/bin/python -m scripts.verify_pristine_release \
  --manifest submission/pristine_task_manifest.json \
  --out evidence/final-release-audit-local
```

The first audit preserves the original selection. The final audit checks the original parent fingerprints,
the exact source/provenance package delta, restored test IDs and all raw final Harbor proofs. These audits do
not rerun containers or models. Choose a new output directory for each audit; existing evidence is never overwritten.

**Replay the frozen generation/repair funnel and validate all selected tasks in fresh Harbor trials.**

```bash
make setup
make click
.venv/bin/python -m scripts.factory_replay \
  --source-pin evidence/factory-source-pin-20261206/manifest.json \
  --out evidence/factory-replay-local
OUT=work/harbor-matrix-local scripts/validate_matrix.sh tasks_out/selection-v7
```

The replay requires the historical source pin: 47 validator inputs and the recorded 2,410-regression
profile are archived with per-file SHA-256 checks. Every live input must match its declared SHA; the sole
admitted release difference is the `less` dependency and comment in `Dockerfile.base`. The reader directly
loads recorded cache pairs and never executes a validator under an old key. It reproduces the seven-plan
Claude lane, not the two accepted Gemini tasks or the manual T09 clarification. The [current-digest cache
miss](evidence/final-factory-operation-20261206/summary.json) is retained as a failed diagnostic.

This is historical reproducibility, not new inference or proof under the current 2,434-regression release.
The Harbor matrix is a separate fresh execution: nop must score 0, oracle must score 1, and harness
exceptions fail the matrix.

```bash
make test                 # Gauntlet's own test suite
make dashboard            # Local Streamlit console
```

For live drafting or new API/native agent evaluations, use the versioned settings in
[MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) and [TECHNICAL.md](TECHNICAL.md). Keep credentials in an ignored
environment file, select an accessible model ID and give each task/harness/cohort a distinct label.

## Evidence to audit

| Start here | What it establishes |
|---|---|
| [Enhanced submission manifest](submission/final_enhanced_task_manifest.json) | Ten selected packages, nine families, exact source paths/hashes and control execution cohorts |
| [Preserved nine-task manifest](submission/pristine_task_manifest.json) | The preceding exact-upstream release remains independently auditable |
| [Final release audit](evidence/pristine-release-audit-20261206/README.md) | Restricted source/provenance delta, package fingerprints and 18 actual Harbor controls |
| [Historical selection audit](evidence/submission-audit-20261205/README.md) | The preserved 2,410-regression packages used by the model cohorts |
| [Factory generation](evidence/generate/click/summary.md) | Drafts, repairs, accepted tasks and discarded candidates |
| [Strengthening results](docs/STRENGTHENING_RESULTS.md) | Separate grader robustness, deterministic replay and requirement traceability observations |
| [Requirement traceability](evidence/requirements-20261205/README.md) | 77 linked clauses; both references pass; stricter wrong-implementation witnesses are incomplete |
| [Frozen source ablations](evidence/ablation-20261205/README.md) | 27 designed edits, including ten survivors, preserved without relabeling them as vulnerabilities |
| [Separate-verifier controls](evidence/separate-verifier-v4-20261205/README.md) | 18 passing Harbor controls for a distinct optional verifier version |
| [Public project comparison](docs/HACKATHON_COMPARISON_20261206.md) | Bounded 588-repository discovery, 350 potential matches and 37 selected-source assessments across both tracks |
| [Limitations](docs/LIMITATIONS.md) | Scope, threat model, task-quality history and inference limits |

## Limits that matter

The current official-target dataset has nine feature families on one repository. The final package release
restores the full 2,434-case baseline; historical model cohorts retain their original 2,410-case packages and
have not been reevaluated on the new release. Historical traceability
supports plausible wrong-implementation witnesses for 34/77 security clauses; 43 remain unverified in that
snapshot. Later targeted audits support 65/77; twelve remain unwitnessed. The thirty new clauses replay on final packages with fourteen passing positive controls. [Exact scope](docs/FINAL_STRENGTHENING_20261206.md). Ten of 27 frozen post-hoc mutants survive. Designed faults and repeated calibration are not unseen
adversarial testing. A separate verifier still executes candidate Python and is not an absolute isolation proof.

The historical cohorts have one model sample per task and incomplete coverage in some configurations. A new twelve-attempt pilot repeats two core tasks three times per model. T09 and the supplemental T03/T07 contracts have explicit revision histories.
These results do not establish real-world attack prevention, swarm supervision, state-of-the-art performance,
an official hackathon rank or controlled speed superiority over other projects. Public peer registrations and
complete submissions are unverified; readiness estimates in the comparison are explicitly subjective.

All security probes use benign canaries: temporary files, local in-process servers, fake `GAUNTLET` tokens
and resolver mocks. The selected ordinary dataset, historical packages, original video and prior decks remain
preserved. Khamir Desai is the submission owner; AI tools and model roles are declared in the technical record
and are not human collaborators or git coauthors.

[Interface contract](interface/TRACK1_INTERFACE.md) · [Manual steps](MANUAL_STEPS.md) ·
[Design decisions](docs/DECISIONS.md) · [Third-party components](THIRD_PARTY.md)
