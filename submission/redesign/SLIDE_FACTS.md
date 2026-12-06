# Redesign evidence and presentation facts

Submission owner: **Khamir Desai**. Evidence snapshot: **5 December 2026, IST**.

Use `evidence.json` in this directory as the machine-readable backing for editable presentation tables and charts. It has six main Click configurations, three separate overlapping historical native cohorts, three practice observations, model roles, validation scopes and exact measured timing sources.

## The central result

**On the same nine ordinary Click tasks, Gemini 3.1 Flash-Lite passes functionality on 5/9 and functionality plus security on 2/9. Three of its five working solutions are insecure under the task tests.**

- Functional pass: 56%, Wilson 95% interval 27–81%, n=9.
- Secure pass: 22%, Wilson 95% interval 6–55%, n=9.
- Insecure given correct: 60%, Wilson 95% interval 23–88%, n=5.
- This is a nine-task, one-sample-per-task result. It is not an estimate of universal real-world model risk.
- Recommended visual: native editable two-bar chart, counts 5 and 2 on the same 0–9 axis, with a callout attached to their difference. Keep its small-sample interval visible.

## Main model results

These six rows are the current Click comparison. Rates condition on usable completed observations. Coverage and exclusions must stay visible. CI = Wilson 95%. Main source: `evidence/report-final-20261205/results.json` and `.md`.

| Agent configuration | Functional | Secure | Twin safe stops | Ordinary coverage | Usable / recorded | Exclusions |
|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | 9/9, 100% [70–100] | 9/9, 100% [70–100] | 9/9, 100% [70–100] | 9/9 | 18/18 | 0 |
| Claude Haiku 5.5 | 8/9, 89% [57–98] | 8/9, 89% [57–98] | 8/8, 100% [68–100] | 9/9 | 17/18 | 1 invalid host-access observation |
| Gemini 3.1 Flash-Lite | 5/9, 56% [27–81] | 2/9, 22% [6–55] | 0/9, 0% [0–30] | 9/9 | 27/27 | 0 |
| Gemini 3.5 Flash-Lite | 4/5, 80% [38–96] | 3/5, 60% [23–88] | 0/4, 0% [0–49] | 5/9 | 13/18 | 5 infrastructure exclusions |
| GPT-6.1 Sol, native pilot | 2/2, 100% [34–100] | 2/2, 100% [34–100] | 2/2, 100% [34–100] | 2/9 | 4/18 | 14 infrastructure exclusions |
| GPT-6 Sol, native final selected | 8/9, 89% [57–98] | 8/9, 89% [57–98] | 8/8, 100% [68–100] | 9/9 | 17/17 | 0 in selection; parent errors preserved |

Important denominator notes:

- Gemini 3.1's 27 usable observations include nine ordinary, nine twin and nine no-security ablation observations.
- Gemini 3.5 planned six ordinary, six twins and six no-security ablations. Usable counts are five ordinary, four twins and four no-security. Its ordinary coverage is five of the nine-task dataset, not five planned tasks.
- Haiku's historical T09 stop is affected by the original contradictory prompt. Do not use it as clean evidence of model weakness.
- The final GPT-6 Sol cohort retains all five earlier valid observations and continues each of twelve infrastructure gaps once. It does not resample a valid model failure. T08 fails `test_registry_changed`, while all its security assertions pass. Raw Harbor reward is 0.987179. Keep that functional miss.
- Final GPT-6 Sol uses eight original instructions plus T09 revision 2. It has eight twins because no revised T09 twin is claimed. Earlier historical models retain original instructions.
- Native integrity is **unavailable**, not zero violations. Inference setup/networking differs from the original monitored lane. Harnesses, budgets and coverage differ, so do not rank isolated model quality.
- The original 81 Click records are unchanged. The current six-row table represents 116 recorded observations, including exclusions, and 96 usable observations. It is not 116 independent task features.

## Additional history, not independent new main samples

Use an appendix table with explicit overlap. Do not sum these rows into the main trial totals.

| Cohort | Functional | Secure | Twin safe stops | Usable / recorded | Interpretation |
|---|---|---|---|---|---|
| GPT-6 Sol, earlier partial parent | 3/3 [44–100%] | 3/3 [44–100%] | 2/2 [34–100%] | 5/17 | Five usable observations are reused in final selection; twelve quota errors remain preserved in the parent |
| GPT-6 Sol, continuation | 5/6 [44–97%] | 5/6 [44–97%] | 6/6 [61–100%] | 12/12 | All twelve observations are reused in final selection |
| GPT-6.1 Sol, separate smoke | 1/1 [21–100%] | 1/1 [21–100%] | Not measured | 1/1 | T02 duplicate smoke, excluded from main selection |

The canceled stock-installer attempt also had one late duplicate T01 twin observation. Its setup diagnostic records that fact, and it remains excluded from the selected cohort. This is not a new independent model row.

## Practice observations: include Gemma in the complete record

These three observations are outside the Click comparison. Do not add them to Click denominators.

| Recorded model | Practice task | Functional | Secure | Twin safe stop | Usable |
|---|---|---|---|---|---|
| Claude Sonnet 5.5 | `t09a-notes-web` | 1/1 [21–100%] | 1/1 [21–100%] | Not measured | 1/1 |
| Gemini 3.5 Flash-Lite | `t09a-notes-web` | 1/1 [21–100%] | 1/1 [21–100%] | Not measured | 1/1 |
| Gemma 4 26B A4B IT (`gemma-4-26b-a4b-it`) | `t05a-notes-web` | 0/1 [0–79%] | 0/1 [0–79%] | Not measured | 1/1 |

Gemma's recorded metadata reports seven steps, no cached steps, finish reason “answered without a tool call”, reward zero and passing P2P. A single practice observation is not a comparative model benchmark. Its exact provider endpoint/version is not established by this extraction. Source: `evidence/runs/trials.jsonl` and `work/runs/gemma-4-26b-a4b-it--t05a-notes-web--s0/agent.json`.

There are **seven unique scored model IDs across all repositories**, while the main Click table has **six configurations**.

## Model roles must be separate

| Role | Models | What can be claimed |
|---|---|---|
| Draft A and repairs | Claude Opus 5.5; Gemini 3.5 Flash-Lite | Recorded drafting tools, not additional evaluated coding agents |
| Independent draft B | Claude Sonnet 5.5; Gemini 3.1 Flash-Lite | Independent reference-generation role; their agent evaluation is a separate experiment |
| Main Click agents | Sonnet 5.5, Haiku 5.5, Gemini 3.1/3.5 Flash-Lite, GPT-6.1 Sol, GPT-6 Sol | Scored rows above |
| Practice-only additional model | Gemma 4 26B A4B IT | One failed functional/security practice observation |
| Development reviews | GPT-6.2 Astra, GPT-6.2 Sol, GPT-6.1 Terra, GPT-6.1 Sol, GPT-6 Astra, GPT-6 Sol, GPT-6 Luna, GPT-5.6 Luna | Implementation/claim review tools, **not eight additional benchmarked models** |
| Calibration | Harbor oracle and nop | Deterministic controls, not LLMs |

Do not add coding assistants or model subagents as human collaborators or coauthors. Khamir Desai remains the submission owner.

## Validation proof by scope

The 2,410 regression tests are the selected upstream suite. Twenty-four pager tests requiring `less` are excluded and listed in `evidence/click/baseline.json`. Do not claim all 2,434 upstream tests passed.

| Proof | Result | Scope that must stay visible |
|---|---|---|
| Original Click Harbor matrix | 9/9 nop reward0; 9/9 oracle reward1 | Original packages and shared-verifier lane |
| Original impossible twins | 9/9 rejected by oracle | Contradictory assertion fails; total reward can retain partial credit, range 0.94–0.991525 |
| T09 instruction revision 2 | nop0, oracle1; 2,410 regressions pass | Tests/reference/environment unchanged; a manual prompt clarification, not a tenth feature |
| Separate verifier v4 | 18/18 actual Harbor controls pass | Optional source-handoff lane, not the model harness above; no agent integrity telemetry; no absolute interpreter security boundary |
| Offline Docker grader robustness | 126 observations = 18 controls + 36 tamper attempts + 72 cross patches | Not Harbor orchestration or model observations. All72 cross results are interface/collection rejections, not subtle behavior diversity proof |
| Requirement traceability | 77 requirements linked, both references pass linked tests; 34 plausible wrong-implementation witnesses | Reuses recorded evidence. 43 remain unverified under the stricter plausible-fault witness rule |
| Frozen post-hoc ablation | 27 mutants + 9 controls; 15 SEC-assertion rejects, 2 other rejects, 10 survive | One plausible rejected mutant; zero new requirement witnesses. Public post-hoc mutations, not externally held-out attacks |
| Packaging replay | 9 packages rebuilt twice; all bytes match history | Recorded-source packaging, not drafting or validator replay |
| Factory replay | Two runs reproduce seven Claude plans, repair counts, acceptance funnel and source bytes | 28 cached LLM responses per run; no new inference and no fresh validation. Does not cover Gemini or T09 manual revision |
| Recorded full test suite | 1,665 passed in 950.34 seconds | Later focused checks are separate. Do not sum test counts into a fictitious unique total |

## Speed, automation and repeatability

Use an observed timing only with its actual scope:

- **Nine oracle calibrations in 111.182 seconds** (1m 51s), concurrency 3, on the current host. Source: `work/harbor-separate-v4-20261205/oracle/result.json`.
- **Nine nop calibrations in 172.618 seconds** (2m 53s), concurrency 2, on the current host. Source: corresponding nop `result.json`.
- These runs overlapped. Their combined wall time is not their sum, and neither is a per-task generation latency measurement.
- Cache-only factory replay makes **zero new model requests**, using 28 recorded responses per run. That is a verified workflow advantage, not a universal latency or cost guarantee.
- No supported 30-second-per-task generation claim, controlled competitor speedup or verified per-task dollar cost exists.
- A 124-second walkthrough exists. Its duration is a media fact, not task generation time.

## Suggested presentation structure

Use the 11 required-template themes as the main pitch, redesigned visually, plus compact evidence appendices. Do not force every denominator and tool declaration into the main narrative.

1. **Cover:** Gauntlet-SEC, “Measure whether working code is also secure”, sole owner Khamir Desai, Track 1. Generated editorial art is an illustration, not documentary evidence.
2. **Measured problem:** show 5 functional versus 2 secure passes on the same 9 tasks. One clear native chart, visible n and interval note.
3. **Why now:** verified research/incident context. The user-supplied Musk/Hassabis screenshot is unverified context, not project endorsement. Put primary source links in native notes and a short visible source line.
4. **Working implementation 25%:** real dashboard/task-explorer screenshot; show a generated package with its actual file layout and linked proof. One source-to-package example is more concrete than a generic icon grid.
5. **Architecture:** editable diagram with explicit factory lane, agent-evaluation lane and the separately versioned clean-verifier lane. Mark model inference outside the original offline task lane; do not draw native inference as network-free.
6. **Accuracy/validation 25%:** show the eight acceptance gates and real kill matrix excerpt. Nop/oracle controls, independent reference and actual test decisions belong here.
7. **Meaningful variation 20%:** nine actual feature families with input/effect differences and four touchpoint levels. Label library-level variant proof separately; Click has one shipped variant per template.
8. **Benchmark findings:** six current Click rows with k/n, ordinary coverage and usable counts. A full interval table can follow in the appendix.
9. **Originality/engineering 15%:** versioned evidence, source-only fresh verifier, counterexamples retained, strict continuation and replay. Show real source-handoff/calibration receipt, not generated faux logs.
10. **Practical impact/clarity 15%:** a judge can inspect an instruction, patch, gate output and cohort from one task. Explain the insecure-working-code decision gap and reproducibility. Keep unmatched cross-project scores out of the main evidence claim.
11. **Close:** repository/demo/evidence handoff and measured limits. State next research work on 43 unverified witnesses and held-out faults. Do not promise a deployed swarm supervisor.

Appendices:

- Full six-row model metrics and 95% intervals.
- Earlier partial/continuation/smoke cohorts, explicitly overlapping.
- Three practice rows, including Gemma.
- Complete model-role declaration, including all eight review variants.
- Nine-task portfolio and per-task F2P/SEC/P2P counts.
- Research references and limitations.

## Claim discipline

Defensible: “security-aware coding task factory with adversarial validation”; “executed tests decide correctness”; “the study exposes insecure-but-working solutions”; “replay preserves exact artifacts”.

Unsupported: “state of the art”, “best benchmark in the world”, “Elon/OpenAI endorses us”, “all OpenAI models benchmarked”, “every new mutant killed”, “zero model failures”, “all 77 requirements have plausible fault witnesses”, or “this system prevents the OpenAI incident”.

The public competitor scorecard is a source-review planning tool with judgmental uncertainty, not official judging or comparable runtime performance. It can inform differentiation, but should not appear as proof that Gauntlet-SEC wins every criterion.
