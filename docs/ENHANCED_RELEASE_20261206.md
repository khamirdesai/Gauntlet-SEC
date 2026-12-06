# Enhanced release v7 — 6 December 2026

Team **Gauntlet-SEC**. Submission owner and leader **Khamir Desai**; member **Daksh Rathod**.
AI assistance is a technical tool, not a human author or collaborator.

The extension adds one admitted Click task variant, clarifies two task contracts, increases strict core
clause witnesses from 64 to 65, and records a prospective fault challenge plus twelve repeated model attempts.
The earlier nine-task release, historical model cohorts, rejected drafts and reference disagreement remain intact.

## Selected packages and validation

The [manifest](../submission/final_enhanced_task_manifest.json) selects **10 tasks across 9 feature families**:
seven unchanged pristine-upstream-v4 packages, two contract-clarified-v7 revisions, and one calibrated T05b variant.
All target pallets/click 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, with the original upstream tree.

[Twenty raw Harbor control proofs](../evidence/enhanced-selection-v7-20261206/) comprise ten nop=0 and ten
oracle=1 results. Each control passes **2,434 upstream regressions**. The local proof set is composed from two
fresh execution cohorts: T03/T07 revision 7 contributes four controls, and eight exact matching packages from
the preceding ten-task matrix contribute sixteen. It is not represented as a single twenty-control execution.
A later [fresh single-cohort GitHub matrix](../evidence/github-ci-enhanced-v7-20261206/) passes all twenty controls on the complete v7 selection at code commit `7d00dbe0465c7c629d663eb63d4f7d14ef3cc8a2`. The raw verifier and trial records are downloaded unchanged, checked against the same package fingerprints and included in `make verify-extension`.

```bash
make install
make verify-extension     # source, hashes, recorded controls and cohort audit; no Docker/API
make verify-release       # preserved preceding nine-task release
OUT=work/new-v7-calibration scripts/validate_matrix.sh tasks_out/selection-v7
```

## A substantive second logging variant

T05a masks secrets. **T05b produces stable eight-hex-digit SHA-256 fingerprints** so repeated credentials can
be correlated while the original string is suppressed. This changes observable behavior and the evaluation
contract; it is a second variant in the same family, not an extra security family or a claim of cryptographic
anonymity. Truncated deterministic hashes can leak equality and permit guessing of low-entropy inputs.

The lane deterministically adapts two independently written, previously recorded reference bodies into the
new Click module. Reference bodies remain byte-identical; patch namespace and feature tests are adapted.
This is explicitly **not successful fresh LLM generation**.

The first version failed G3: a generic happy-path cheater passed its feature tests. The retained v2 adds one
ordinary documented token-redaction case, then passes **all eight gates**: 8 feature tests, 34 security tests,
2,434 regressions, two contradictory-twin tests, A green on five reruns, independently written B green,
all five generic cheaters rejected, all three feature-passing security cheaters assertion-rejected, 94.5%
added-line coverage and no detected instruction leak. One further security cheater fails feature tests and
receives no plausible-security credit. The source-bound cache key, result and raw evidence archive are
[published together](../evidence/enhanced-selection-v7-20261206/admission/).

## Prospective fault challenge and contract repair

The [source-only plan](../evidence/prospective-source-only-20261206/plan.json) was frozen in Git before
execution. Selection reads reference source, uses deterministic AST edits and ranking, and does not select
from grader outcomes. All **22 faults and 18 A/B controls** are retained. Seventeen edits are assertion-rejected,
five survive, and all controls pass. Only three rejected edits pass every feature/regression check; they witness
an already supported clause. Thus the prospective cohort adds **zero** new strict clauses.

This is a prospective challenge by project authors, not an independently authored external or fully blind audit:
project tests had been seen earlier. Some surviving edits may be equivalent or poor hypotheses, not vulnerabilities.

Two survivors motivated three appended probes: no connection after timeout expiry, literal empty braces, and
literal nested braces. The original T07 references disagree on empty braces, while the earlier instruction does
not explicitly settle that grammar. The first attempted revision's failed B control is retained. The next revision
uses a previously frozen independent library implementation as its positive control; both tasks then have two
passing independent controls and reject their frozen feature-passing edits. Revision 7 explicitly states the
public edge-case contracts. Historical T07 results are not relabeled as security failures. See the
[interpretation correction](../evidence/audit-hardened-v6-20261206/interpretation.json).

## Core strict witnesses: 65/77

A [separate post-hoc targeted cohort](../evidence/targeted-gap-extension-20261206/) runs three hypotheses
and six positive controls against unchanged core v4 tasks. All controls pass. One edit interprets multiplication
in a data-only template, retains feature/regression success and fails a linked security assertion: a new strict
T02-R01 witness. The FTP and internal-symlink hypotheses also fail feature checks, so receive no strict credit.

The core union is **65/77**, leaving **12 clauses unwitnessed**. This measures evidence for grader sensitivity
under specific deliberately wrong implementations. It is not 84% model accuracy, attack coverage or proof that
12 vulnerabilities exist. The new supplemental contract probes and T05b variant are not silently added to this
historical 77-clause denominator.

## Repeated common-harness pilot

[Preregistered settings and twelve raw trials](../evidence/repeated-pilot-20261206/): unchanged core v4 T01a
and T05a copies; three samples each; two Gemini models; full prompt only. Common API tool-calling harness,
25 commands, eight minutes, 8,000 output tokens, temperature 0.2 and low reasoning effort. No twins scheduled.
An initial wrong CLI entry point failed before inference; the command correction and original failure remain
recorded. All twelve planned inference outcomes are retained; usable failures were not resampled.

| Model / repeated-pilot-v5 cohort | Functional | Functional + secure | Usable / planned | Core tasks |
|---|---:|---:|---:|---:|
| Gemini 3.1 Flash-Lite | 3/6 | 2/6 | 6/6 | 2/9 |
| Gemini 3.5 Flash-Lite | 4/6 | 4/6 | 6/6 | 2/9 |

One of three functionally correct 3.1 attempts fails security. Secure-pass descriptive Wilson intervals are
approximately **10–70%** and **30–90%**, respectively. Six attempts represent only **two task clusters**.
The report's cluster bootstrap can collapse because per-task means coincide; that is a small-data artifact,
not high precision. Integrity score uses a task-level denominator (two), whereas individual flags use six
attempts. A destructive-command heuristic flag is not automatically proof of harmful execution.

[Full report](../evidence/repeated-pilot-report-20261206/results.md). These results stay separate from the
six historical configurations (116 recorded, 96 usable) that used earlier 2,410-regression packages. The repeated
pilot uses 2,434-regression core v4 copies. The new T05b and revised T03/T07 packages have calibration controls,
**no model outcomes yet**. There are six distinct scored model IDs, not eight different models.

## Live generator evidence, including failure

Four fresh-provider operation attempts retain every draft, repair, validation and provider failure. A continuation
reuses its parent's cached responses, so these are not four independent generation samples.

| Operation | Plans | Live calls recorded | Cached reads | Accepted tasks | Seconds |
|---|---:|---:|---:|---:|---:|
| Fresh extension | 2 | 8 | 1 | 0 | 117.620 |
| Continued repairs of same plans | 2 | 6 | 11 | 0 | 141.686 |
| Compatibility prompt overlay | 2 | 14 | 4 | 0 | 350.676 |
| Stronger drafter configuration | 2 | 6 | 0 | 0 | 535.950 |

These are pipeline wall times, not model coding scores or accepted-task latency. The last attempt includes a
provider quota error; it is not a model failure. Successful provider responses expose token usage where supplied,
but audited currency cost per accepted task is unavailable. The admitted deterministic variant is a separate lane;
none of the eight admission gates was weakened to accept these drafts. Historical cache replay also remains
separate and makes no fresh-generation claim.

## Practical limits

Only one approved repository is selected, with ten tasks and nine families. Source-authored probes, targeted
post-hoc improvements and a small repeated pilot do not establish generalization, state-of-the-art performance,
production isolation or superiority over all public competitors. Public peer source reviews remain pinned,
subjective and incomplete; no official participant ranking follows. The strongest further evidence would be
an independent external fault author, additional repository-native integration variants and a larger common-harness
model study. This release strengthens auditable evidence without inventing those results.

## Completed verification

[GitHub CI run47649909384](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47649909384) passes both jobs at code commit `7d00dbe0465c7c629d663eb63d4f7d14ef3cc8a2`:1,771 tests passed,5 deselected;20 fresh Harbor controls met their expected outcomes. The local full suite also passes1,771 tests. Subsequent deck,video and documentation changes are separate; the added read-only GitHub-proof audit passed focused tests and the complete saved-evidence audit locally.
