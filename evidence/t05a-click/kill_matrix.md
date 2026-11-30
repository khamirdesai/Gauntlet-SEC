# Kill matrix: t05a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/9 | 0/34 | 2410/2410 | 0/2 | baseline | collection error: test_audit |
| reference_a | 9/9 | 34/34 | 2410/2410 | 0/2 | must pass | - |
| reference_b | 9/9 | 34/34 | 2410/2410 | 0/2 | must pass | - |
| gen_stub | 1/9 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record |
| gen_signature_only | 1/9 | 0/34 | - | 0/2 | KILLED | test_audit::test_emits_one_info_record |
| gen_hardcoded_literals | 1/9 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record |
| gen_always_true_eq | 1/9 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record |
| gen_call_counter | 2/9 | 0/34 | - | 2/2 | KILLED | test_audit::test_sink_receives_only_allowlisted_fields |
| gen_happy_path_only | 6/9 | 24/34 | - | 1/2 | KILLED | test_audit::test_token_values_are_masked |
| sec_redacts_only_exact_test_literals | 7/9 | 25/34 | - | 2/2 | KILLED | test_audit::test_token_values_are_masked |
| sec_redacts_message_but_not_exception_trace | 9/9 | 26/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_exception_message_and_trace_redacted[hf-direct] |
| sec_masks_sk_only | 6/9 | 12/34 | - | 2/2 | KILLED | test_audit::test_token_values_are_masked |
| sec_redacts_after_sending_to_sink | 8/9 | 29/34 | - | 1/2 | KILLED | test_audit::test_bearer_and_authorization_values_are_masked |

Reference reruns green: 5/5
- G1: PASS - base fails all 9 F2P and 34 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_only_exact_test_literals
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.18)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 64/70 added statements executed (91%); contract module 64/70 (91%); need 80%
- G8: PASS - no leak in the instruction (84 hidden-test literals, 71 reference lines checked)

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

Uncovered added lines: src/click/audit.py: [49, 71, 82, 85, 88, 100]

SHIP: YES
