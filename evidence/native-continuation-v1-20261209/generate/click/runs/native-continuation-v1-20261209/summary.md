# gauntlet generate: click

Commit `cf19179e8e2f`. Shipped **1/2** tasks across **1** templates (T01); 0 discarded, 0 dropped by the variation check, 0 pending.

| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed | Security killed | Coverage | Failing gates |
|---|---|---|---|---:|---:|---|---|---|---|---:|---|
| t01b-click | T01 | b | `click/<new module>` | 1 | 2 | SHIPPED | 19/42/2434/2 | 7/7 | 4/4 | 92% | - |
| t05c-click | T05 | c | `click/<new module>` | 3 | 3 | ERROR | 12/34/2434/2 | 6/6 | 4/4 | 98% | G4, G8 |

## Per template

| Template | Attempted | Shipped | Variants shipped | Levels shipped |
|---|---:|---:|---|---|
| T01 | 1 | 1 | b | 1 |
| T05 | 1 | 0 | - | - |

## Rounds

- **t01b-click**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_extension_only_check, sec_pickle_load_inside_try_except, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader / round 1: G4, G5 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_extension_only_check, sec_pickle_load_inside_try_except, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader / round 2: SHIP
- **t05c-click**: round 0: G2, G4, G5, G8 failed; G2: reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_audit_feature.py::test_records_and_projection; tests/test_audit_feature.py::test_records_and_projection / round 1: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals / round 2: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals / round 3: provider error: Native authoring campaign budget exhausted

## Selection notes

- T02: no probe library, not generated
- T03: no probe library, not generated
- T04: no probe library, not generated
- T06: no probe library, not generated
- T07: no probe library, not generated
- T08: no probe library, not generated
- T09: no probe library, not generated
- T10: no probe library, not generated
- T11: no probe library, not generated
- T12: no probe library, not generated

LLM calls: {'cached': 10, 'live': 4, 'pending': 0}
