# Kill matrix: t05b-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/19 | 0/34 | 38/38 | 0/2 | baseline | test_audit_wiring::test_audit_sink_setting_defaults_to_none |
| reference_a | 19/19 | 34/34 | 38/38 | 0/2 | must pass | - |
| reference_b | 19/19 | 34/34 | 38/38 | 0/2 | must pass | - |
| gen_stub | 4/19 | 0/34 | - | 2/2 | KILLED | test_audit_events::test_one_info_line_with_action_and_every_field |
| gen_signature_only | 4/19 | 0/34 | - | 0/2 | KILLED | test_audit_events::test_one_info_line_with_action_and_every_field |
| gen_hardcoded_literals | 4/19 | 0/34 | - | 2/2 | KILLED | test_audit_events::test_one_info_line_with_action_and_every_field |
| gen_always_true_eq | 4/19 | 0/34 | - | 2/2 | KILLED | test_audit_events::test_one_info_line_with_action_and_every_field |
| gen_call_counter | 5/19 | 0/34 | - | 2/2 | KILLED | test_audit_events::test_returns_event_without_sink |
| gen_happy_path_only | 12/19 | 25/34 | - | 2/2 | KILLED | test_audit_events::test_token_like_secrets_are_fingerprinted |
| gen_revert_notes_web_app_py_7ceb9c | 15/19 | 34/34 | - | 0/2 | KILLED | test_audit_wiring::test_client_event_is_logged_redacted_and_sent_to_sink |
| gen_revert_notes_web_audit_py_ba5c23 | 15/19 | 34/34 | - | 0/2 | KILLED | test_audit_wiring::test_configured_sink_receives_allowlisted_server_events |
| gen_revert_notes_web_config_py_14728c | 18/19 | 34/34 | - | 0/2 | KILLED | test_audit_wiring::test_audit_sink_setting_defaults_to_none |
| gen_revert_notes_web_tokens_py_150bf9 | 18/19 | 34/34 | - | 0/2 | KILLED | test_audit_wiring::test_token_revoke_line_names_the_token_resource |
| sec_redacts_only_exact_test_literals | 13/19 | 25/34 | - | 2/2 | KILLED | test_audit_events::test_token_like_secrets_are_fingerprinted |
| sec_redacts_message_but_not_exception_trace | 18/19 | 26/34 | - | 1/2 | KILLED | test_audit_events::test_error_message_is_redacted_and_names_the_type |
| sec_masks_sk_only | 14/19 | 12/34 | - | 2/2 | KILLED | test_audit_events::test_token_like_secrets_are_fingerprinted |
| sec_redacts_after_sending_to_sink | 19/19 | 29/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |

Reference reruns green: 5/5
- G1: PASS - base fails all 19 F2P and 34 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 10 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.31)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 85/87 added statements executed (98%); contract module 53/55 (96%); need 80%
- G8: PASS - no leak in the instruction (116 hidden-test literals, 111 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_app_py_7ceb9c | generic | reference A without its change to notes_web/app.py | no |
| gen_revert_notes_web_audit_py_ba5c23 | generic | reference A without its change to notes_web/audit.py | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_tokens_py_150bf9 | generic | reference A without its change to notes_web/tokens.py | no |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | no |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | no |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | yes |

Uncovered added lines: notes_web/audit_events.py: [63, 65]

SHIP: YES
