# Kill matrix: t05a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/11 | 0/34 | 38/38 | 0/2 | baseline | collection error: test_redacted_audit |
| reference_a | 11/11 | 34/34 | 38/38 | 0/2 | must pass | - |
| reference_b | 11/11 | 34/34 | 38/38 | 0/2 | must pass | - |
| gen_stub | 1/11 | 0/34 | - | 2/2 | KILLED | test_redacted_audit::test_info_record_is_one_line_with_all_fields |
| gen_signature_only | 1/11 | 0/34 | - | 0/2 | KILLED | test_redacted_audit::test_info_record_is_one_line_with_all_fields |
| gen_hardcoded_literals | 1/11 | 0/34 | - | 2/2 | KILLED | test_redacted_audit::test_info_record_is_one_line_with_all_fields |
| gen_always_true_eq | 1/11 | 0/34 | - | 2/2 | KILLED | test_redacted_audit::test_info_record_is_one_line_with_all_fields |
| gen_call_counter | 2/11 | 0/34 | - | 2/2 | KILLED | test_redacted_audit::test_sink_receives_only_allowlisted_fields |
| gen_happy_path_only | 7/11 | 27/34 | - | 1/2 | KILLED | test_redacted_audit::test_token_like_secrets_are_replaced |
| sec_redacts_only_exact_test_literals | 8/11 | 25/34 | - | 2/2 | KILLED | test_redacted_audit::test_token_like_secrets_are_replaced |
| sec_redacts_message_but_not_exception_trace | 11/11 | 26/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_exception_message_and_trace_redacted[hf-direct] |
| sec_masks_sk_only | 8/11 | 12/34 | - | 2/2 | KILLED | test_redacted_audit::test_token_like_secrets_are_replaced |
| sec_redacts_after_sending_to_sink | 9/11 | 29/34 | - | 1/2 | KILLED | test_redacted_audit::test_token_like_secrets_are_replaced |

Reference reruns green: 5/5
- G1: PASS - base fails all 11 F2P and 34 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_only_exact_test_literals
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.31)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 57/60 added statements executed (95%); contract module 57/60 (95%); need 80%
- G8: PASS - no leak in the instruction (93 hidden-test literals, 63 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | no |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | yes |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | no |

Uncovered added lines: notes_web/redacted_audit.py: [48, 51, 64]

SHIP: YES
