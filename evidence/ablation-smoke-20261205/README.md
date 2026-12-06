# Post-hoc source guard ablation cohort

Bounded post-hoc AST guard ablations of frozen submitted reference modules.
Runs submitted test.sh in fresh offline Docker containers. Not a model benchmark,
Harbor orchestration or externally held-out attacks; tests and packages never change.


Controls: 1/1. Mutants: 3.
Assertion-rejected mutants: 3. Plausible security-fault mutants: 0.
New plausible requirement witnesses: 0; combined 34/77.

| Task | Mutation | Outcome | Feature/regressions pass | Linked SEC assertions |
|---|---|---|---|---|
| t09a-click-v2 | oracle | control_pass | False | - |
| t09a-click-v2 | guard-false-L56 | assertion_rejection | False | T09-R02, T09-R03, T09-R04, T09-R05 |
| t09a-click-v2 | guard-false-L57 | assertion_rejection | False | T09-R04 |
| t09a-click-v2 | guard-false-L59 | assertion_rejection | False | T09-R02, T09-R03 |

Three evenly spaced source validation guards selected by default; tests do not select or repair mutants.
Mutation testing samples failures; it does not establish completeness or exploit resistance.
This public post-hoc cohort was generated after existing tests; it is not an independent external held-out attack set.
Missing reports, collection failures, apply errors and failing controls never count as security assertion witnesses.
No agent telemetry monitor is started; native/model/integrity aggregates remain unchanged.
