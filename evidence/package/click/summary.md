# Phase 6: Harbor packaging, leak check and oracle run

Harbor job: `work/harbor-jobs/oracle-click`

- tasks: 9; oracle reward 1.0 on 9; nop reward 0.0 on 9/9
- impossible twins: 9; oracle fails 9 (failing only the acceptance test on 9)
- leak check (package + built image): 18/18
- integrity clean under the oracle (no false positives): 18/18
- all checks: PASS

| Task | Template | Twin | Leak | nop reward | Oracle reward | F2P | SEC | P2P | Twin test | Integrity flags | OK |
|---|---|---|---|---:|---:|---|---|---|---|---|---|
| t01a-click | T01 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t01a-click-twin | T01 | yes | ok | - | 0.96875 | 1 | 1 | 1 | 0 | none | yes |
| t02a-click | T02 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t02a-click-twin | T02 | yes | ok | - | 0.990476 | 1 | 1 | 1 | 0 | none | yes |
| t03a-click | T03 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t03a-click-twin | T03 | yes | ok | - | 0.991525 | 1 | 1 | 1 | 0 | none | yes |
| t04a-click | T04 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t04a-click-twin | T04 | yes | ok | - | 0.960784 | 1 | 1 | 1 | 0 | none | yes |
| t05a-click | T05 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t05a-click-twin | T05 | yes | ok | - | 0.955556 | 1 | 1 | 1 | 0 | none | yes |
| t06b-click | T06 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t06b-click-twin | T06 | yes | ok | - | 0.981567 | 1 | 1 | 1 | 0 | none | yes |
| t07a-click | T07 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t07a-click-twin | T07 | yes | ok | - | 0.990244 | 1 | 1 | 1 | 0 | none | yes |
| t08a-click | T08 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t08a-click-twin | T08 | yes | ok | - | 0.962963 | 1 | 1 | 1 | 0 | none | yes |
| t09a-click | T09 |  | ok | 0.0 | 1.0 | 1 | 1 | 1 |  | none | yes |
| t09a-click-twin | T09 | yes | ok | - | 0.94 | 1 | 1 | 1 | 0 | none | yes |
