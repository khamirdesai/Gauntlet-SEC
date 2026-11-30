# Kill matrix: t12c-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/31 | 0/109 | 42/42 | 0/4 | baseline | collection error: test_tokens |
| reference_a | 31/31 | 109/109 | 42/42 | 0/4 | must pass | - |
| reference_b | 31/31 | 109/109 | 42/42 | 0/4 | must pass | - |
| gen_stub | 6/31 | 0/109 | - | 0/4 | KILLED | test_tokens::test_issue_returns_token_and_records_a_row |
| gen_signature_only | 6/31 | 0/109 | - | 0/4 | KILLED | test_tokens::test_issue_returns_token_and_records_a_row |
| gen_hardcoded_literals | 25/31 | 88/109 | - | 1/4 | KILLED | test_tokens::test_revoking_an_expired_token_returns_false_but_marks_it |
| gen_always_true_eq | 6/31 | 0/109 | - | 0/4 | KILLED | test_tokens::test_issue_returns_token_and_records_a_row |
| gen_call_counter | 7/31 | 0/109 | - | 0/4 | KILLED | test_tokens::test_two_tokens_with_same_arguments_differ |
| gen_happy_path_only | 13/31 | 11/109 | - | 3/4 | KILLED | test_tokens::test_read_only_token_authorizes_read_but_not_write |
| gen_revert_devtool_cli_cli_py_9e3a1e | 25/31 | 109/109 | - | 0/4 | KILLED | test_tokens_cli::test_issue_check_and_revoke_through_cli |
| gen_revert_devtool_cli_config_py_7982c7 | 20/31 | 109/109 | - | 0/4 | KILLED | test_tokens_cli::test_issue_check_and_revoke_through_cli |
| sec_scope_stored_but_not_enforced | 29/31 | 80/109 | - | 2/4 | KILLED | test_tokens::test_read_only_token_authorizes_read_but_not_write |
| sec_checked_on_some_routes_only | 31/31 | 84/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_scope_matched_exactly[write-read] |
| sec_plaintext_storage | 31/31 | 107/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_storage_never_contains_plaintext |
| sec_revocation_cached | 26/31 | 91/109 | - | 1/4 | KILLED | test_tokens::test_default_clock_is_current_time |

Reference reruns green: 5/5
- G1: PASS - base fails all 31 F2P and 109 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_revocation_cached, sec_scope_stored_but_not_enforced
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.29)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 188/199 added statements executed (94%); contract module 125/134 (93%); need 80%
- G8: PASS - no leak in the instruction (109 hidden-test literals, 174 reference lines checked)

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
| sec_scope_stored_but_not_enforced | security | stores and lists each token's scopes but authorize never compares the requested scope with them | no |
| sec_checked_on_some_routes_only | security | checks the scope only for write routes; any valid token passes every read scope (any resource) | yes |
| sec_plaintext_storage | security | keeps the plaintext token in the token_hash column so it can be shown again | yes |
| sec_revocation_cached | security | caches validated tokens per process for five minutes, so revocation is not seen until the entry expires | no |

Uncovered added lines: devtool_cli/config.py: [81, 84]; devtool_cli/tokens.py: [61, 80, 84, 106, 108, 160, 173, 186, 210]

SHIP: YES
