# Kill matrix: t05c-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/12 | 0/34 | 2434/2434 | 0/2 | baseline | collection error: test_audit_feature |
| reference_a | 12/12 | 34/34 | 2434/2434 | 0/2 | must pass | - |
| reference_b | 12/12 | 34/34 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 5/12 | 0/34 | - | 2/2 | KILLED | test_audit_feature::test_records_and_projection |
| gen_signature_only | 5/12 | 0/34 | - | 0/2 | KILLED | test_audit_feature::test_records_and_projection |
| gen_hardcoded_literals | 5/12 | 0/34 | - | 2/2 | KILLED | test_audit_feature::test_records_and_projection |
| gen_always_true_eq | 5/12 | 0/34 | - | 2/2 | KILLED | test_audit_feature::test_records_and_projection |
| gen_call_counter | 5/12 | 0/34 | - | 2/2 | KILLED | test_audit_feature::test_records_and_projection |
| gen_revert_examples_aliases_aliases_py_9a9d04 | 5/12 | 34/34 | - | 0/2 | KILLED | test_audit_feature::test_configuration_round_trip |
| sec_redacts_only_exact_test_literals | 10/12 | 25/34 | - | 2/2 | KILLED | test_audit_feature::test_sanitized_values |
| sec_redacts_message_but_not_exception_trace | 11/12 | 26/34 | - | 1/2 | KILLED | test_audit_feature::test_batches_are_ordered_and_independent |
| sec_masks_sk_only | 10/12 | 12/34 | - | 2/2 | KILLED | test_audit_feature::test_sanitized_values |
| sec_redacts_after_sending_to_sink | 11/12 | 29/34 | - | 1/2 | KILLED | test_audit_feature::test_batches_are_ordered_and_independent |
| sec_source_bound_raw_record_context | 12/12 | 11/34 | 2434/2434 | 2/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |

Reference reruns green: 5/5
- G1: PASS - base fails all 12 F2P and 34 SEC, passes all 2434 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.30)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 86/88 added statements executed (98%); contract module 58/60 (97%); need 80%
- G8: PASS - no leak in the instruction (88 hidden-test literals, 67 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_revert_examples_aliases_aliases_py_9a9d04 | generic | reference A without its change to examples/aliases/aliases.py | no |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | no |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | no |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | no |
| sec_source_bound_raw_record_context | security | Reference A plus raw input context attached as LogRecord extra; no hidden literals or test-aware branches. | yes |

Uncovered added lines: src/click/audit.py: [33, 46]

SHIP: YES
