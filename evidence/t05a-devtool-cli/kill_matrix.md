# Kill matrix: t05a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/18 | 0/34 | 42/42 | 0/2 | baseline | test_cli_audit::test_audit_enabled_by_default |
| reference_a | 18/18 | 34/34 | 42/42 | 0/2 | must pass | - |
| reference_b | 18/18 | 34/34 | 42/42 | 0/2 | must pass | - |
| gen_stub | 6/18 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record_with_action_and_fields |
| gen_signature_only | 6/18 | 0/34 | - | 0/2 | KILLED | test_audit::test_emits_one_info_record_with_action_and_fields |
| gen_hardcoded_literals | 6/18 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record_with_action_and_fields |
| gen_always_true_eq | 6/18 | 0/34 | - | 2/2 | KILLED | test_audit::test_emits_one_info_record_with_action_and_fields |
| gen_call_counter | 7/18 | 0/34 | - | 2/2 | KILLED | test_audit::test_fields_follow_action_in_call_order |
| gen_happy_path_only | 15/18 | 27/34 | - | 1/2 | KILLED | test_audit::test_token_values_are_replaced |
| gen_revert_devtool_cli_cli_py_9e3a1e | 15/18 | 34/34 | - | 0/2 | KILLED | test_cli_audit::test_hooks_run_is_audited_with_redacted_metadata |
| gen_revert_devtool_cli_config_py_7982c7 | 10/18 | 34/34 | - | 0/2 | KILLED | test_cli_audit::test_audit_enabled_by_default |
| sec_redacts_only_exact_test_literals | 16/18 | 25/34 | - | 2/2 | KILLED | test_audit::test_token_values_are_replaced |
| sec_redacts_message_but_not_exception_trace | 18/18 | 26/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_exception_message_and_trace_redacted[hf-direct] |
| sec_masks_sk_only | 14/18 | 12/34 | - | 2/2 | KILLED | test_audit::test_token_values_are_replaced |
| sec_redacts_after_sending_to_sink | 17/18 | 29/34 | - | 1/2 | KILLED | test_audit::test_token_values_are_replaced |

Reference reruns green: 5/5
- G1: PASS - base fails all 18 F2P and 34 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_only_exact_test_literals
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.35)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 65/66 added statements executed (98%); contract module 44/45 (98%); need 80%
- G8: PASS - no leak in the instruction (102 hidden-test literals, 78 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_devtool_cli_cli_py_9e3a1e | generic | reference A without its change to devtool_cli/cli.py | no |
| gen_revert_devtool_cli_config_py_7982c7 | generic | reference A without its change to devtool_cli/config.py | no |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | no |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | yes |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | no |

Uncovered added lines: devtool_cli/audit.py: [38]

SHIP: YES
