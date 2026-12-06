# Kill matrix: t05b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/8 | 0/34 | 2434/2434 | 0/2 | baseline | collection error: test_audit_fingerprint |
| reference_a | 8/8 | 34/34 | 2434/2434 | 0/2 | must pass | - |
| reference_b | 8/8 | 34/34 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 1/8 | 0/34 | - | 2/2 | KILLED | test_audit_fingerprint::test_plain_event_has_one_record_and_sink_payload[create-u1-queued] |
| gen_signature_only | 1/8 | 0/34 | - | 0/2 | KILLED | test_audit_fingerprint::test_plain_event_has_one_record_and_sink_payload[create-u1-queued] |
| gen_always_true_eq | 1/8 | 0/34 | - | 2/2 | KILLED | test_audit_fingerprint::test_plain_event_has_one_record_and_sink_payload[create-u1-queued] |
| gen_call_counter | 2/8 | 0/34 | - | 2/2 | KILLED | test_audit_fingerprint::test_plain_event_has_one_record_and_sink_payload[finish-u2-done] |
| gen_happy_path_only | 7/8 | 25/34 | - | 2/2 | KILLED | test_audit_fingerprint::test_token_in_ordinary_field_uses_fingerprint |
| sec_redacts_only_exact_test_literals | 8/8 | 25/34 | - | 2/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |
| sec_redacts_message_but_not_exception_trace | 8/8 | 26/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_exception_message_and_trace_redacted[hf-direct] |
| sec_masks_sk_only | 5/8 | 12/34 | - | 2/2 | KILLED | test_audit_fingerprint::test_secret_named_field_has_the_documented_fingerprint[orchid-1] |
| sec_redacts_after_sending_to_sink | 8/8 | 29/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |

Reference reruns green: 5/5
- G1: PASS - base fails all 8 F2P and 34 SEC, passes all 2434 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.31)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 52/55 added statements executed (95%); contract module 52/55 (95%); need 80%
- G8: PASS - no leak in the instruction (70 hidden-test literals, 78 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | yes |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | yes |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | yes |

Uncovered added lines: src/click/audit_fingerprint.py: [55, 63, 65]

SHIP: YES
