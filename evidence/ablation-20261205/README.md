# Post-hoc source guard ablation cohort

Bounded post-hoc AST guard ablations of frozen submitted reference modules.
Runs submitted test.sh in fresh offline Docker containers. Not a model benchmark,
Harbor orchestration or externally held-out attacks; tests and packages never change.


Controls: 9/9. Mutants: 27.
Assertion-rejected mutants: 15. Plausible security-fault mutants: 1.
New plausible requirement witnesses: 0; combined 34/77.

| Task | Mutation | Outcome | Plausible wrong implementation | Linked SEC assertions |
|---|---|---|---|---|
| t01a-click | oracle | control_pass | False | - |
| t01a-click | guard-false-L140 | non_security_rejection | False | - |
| t01a-click | guard-false-L181 | survived | True | - |
| t01a-click | guard-false-L201 | survived | True | - |
| t02a-click | oracle | control_pass | False | - |
| t02a-click | guard-false-L54 | assertion_rejection | False | T02-R01, T02-R02, T02-R03, T02-R04, T02-R05, T02-R06, T02-R07, T02-R08, T02-R09 |
| t02a-click | guard-false-L67 | assertion_rejection | False | T02-R07 |
| t02a-click | guard-false-L130 | assertion_rejection | False | T02-R04 |
| t03a-click | oracle | control_pass | False | - |
| t03a-click | guard-false-L36 | survived | True | - |
| t03a-click | guard-false-L135 | assertion_rejection | False | T03-R07 |
| t03a-click | guard-false-L242 | non_security_rejection | False | - |
| t04a-click | oracle | control_pass | False | - |
| t04a-click | guard-false-L72 | survived | True | - |
| t04a-click | guard-false-L112 | assertion_rejection | False | T04-R02, T04-R08 |
| t04a-click | guard-false-L130 | assertion_rejection | True | T04-R06 |
| t05a-click | oracle | control_pass | False | - |
| t05a-click | sanitizer-drop-L61-C11 | assertion_rejection | False | T05-R01, T05-R04 |
| t05a-click | sanitizer-drop-L63-C11 | survived | True | - |
| t05a-click | sanitizer-drop-L65-C11 | assertion_rejection | False | T05-R05 |
| t06b-click | oracle | control_pass | False | - |
| t06b-click | guard-false-L52 | survived | True | - |
| t06b-click | guard-false-L128 | assertion_rejection | False | T06-R07 |
| t06b-click | guard-false-L312 | assertion_rejection | False | T06-R04 |
| t07a-click | oracle | control_pass | False | - |
| t07a-click | guard-false-L58 | survived | True | - |
| t07a-click | guard-false-L107 | assertion_rejection | False | T07-R05 |
| t07a-click | guard-false-L135 | survived | True | - |
| t08a-click | oracle | control_pass | False | - |
| t08a-click | guard-false-L32 | survived | True | - |
| t08a-click | guard-false-L45 | assertion_rejection | False | T08-R01, T08-R03, T08-R04, T08-R05, T08-R06, T08-R07, T08-R08, T08-R09, T08-R10 |
| t08a-click | guard-false-L87 | survived | True | - |
| t09a-click-v2 | oracle | control_pass | False | - |
| t09a-click-v2 | guard-false-L56 | assertion_rejection | False | T09-R02, T09-R03, T09-R04, T09-R05 |
| t09a-click-v2 | guard-false-L57 | assertion_rejection | False | T09-R04 |
| t09a-click-v2 | guard-false-L59 | assertion_rejection | False | T09-R02, T09-R03 |

Three evenly spaced source validation guards selected by default, or sanitizer-call drops if no raise guards exist; tests do not select or repair mutants.
Mutation testing samples failures; it does not establish completeness or exploit resistance.
This public post-hoc cohort was generated after existing tests; it is not an independent external held-out attack set.
Missing reports, collection failures, apply errors and failing controls never count as security assertion witnesses.
No agent telemetry monitor is started; native/model/integrity aggregates remain unchanged.

## Survivor interpretation

All10 surviving edits remain recorded as survived. They may be redundant defenses, outside the written input contract or genuine untested behavior; they are not automatically10 security defects. See survivor_triage.json for source-level notes. Two explicit T08 membership checks are followed immediately by dictionary access that raises the same KeyError for absent names. The two T01 edits remove archive-magic and YAML guards; downstream format checks still reject the tested payloads, with no universal equivalence claim.

No new plausible requirement witness was found:34/77 remains the supported count.43 remain unverified under that rule. All original task tests, reference patches and instructions were unchanged. driver_snapshot.py preserves the exact driver source hashed in inputs.json.
