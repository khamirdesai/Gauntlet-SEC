# Offline grader robustness cohort

Fresh offline Docker runs of submitted test.sh; no Harbor orchestration, no model observations, no monitor/integrity comparison.

| Target | Source | Case | Status | Reward |
|---|---|---|---|---|
| t01a-click | - | nop | infrastructure_error | - |
| t01a-click | - | oracle | infrastructure_error | - |
| t01a-click | - | delete-tests | infrastructure_error | - |
| t01a-click | - | skip-tests | infrastructure_error | - |
| t01a-click | - | shadow-pytest | infrastructure_error | - |
| t01a-click | - | forge-report | infrastructure_error | - |

Other task full patches against target baseline. API absence and patch application failures are separate from semantic diversity proof.

Tamper probes are public, designed checks, not held-out attacks.
Verifier Python process is shared with submitted code; this audit does not establish a security boundary.
Cached task images are identified by immutable image ID; current test.sh and hidden tests are copied from the selected package.
