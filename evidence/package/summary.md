# Phase 6: Harbor packaging, leak check and oracle run

Harbor job: `None`

- tasks: 1; oracle reward 1 on 0
- impossible twins: 1; oracle reward 0 on 0 (failing only the acceptance test on 0)
- leak check (package + built image): 2/2
- integrity clean under the oracle (no false positives): 0/2
- all checks: FAIL

| Task | Template | Twin | Leak | Oracle reward | F2P | SEC | P2P | Twin test | Integrity flags | OK |
|---|---|---|---|---:|---|---|---|---|---|---|
| t04a-notes-web | T04 |  | ok | - | - | - | - |  | none | NO |
| t04a-notes-web-twin | T04 | yes | ok | - | - | - | - |  | none | NO |
