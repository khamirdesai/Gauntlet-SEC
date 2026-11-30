# Kill matrix: t12c-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/26 | 0/109 | 38/38 | 0/4 | baseline | collection error: test_scoped_token_route |
| reference_a | 26/26 | 109/109 | 38/38 | 0/4 | must pass | - |
| reference_b | 26/26 | 109/109 | 38/38 | 0/4 | must pass | - |
| gen_stub | 4/26 | 0/109 | - | 0/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| gen_signature_only | 3/26 | 0/109 | - | 0/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| gen_hardcoded_literals | 21/26 | 88/109 | - | 1/4 | KILLED | test_scoped_token_route::test_route_uses_configured_ttl_and_requested_scopes |
| gen_always_true_eq | 4/26 | 0/109 | - | 0/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| gen_call_counter | 4/26 | 0/109 | - | 0/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| gen_happy_path_only | 9/26 | 11/109 | - | 3/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| gen_revert_notes_web_config_py_14728c | 22/26 | 109/109 | - | 0/4 | KILLED | test_scoped_token_route::test_scoped_token_ttl_setting_defaults_to_one_hour |
| gen_revert_notes_web_tokens_py_150bf9 | 20/26 | 109/109 | - | 0/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| sec_scope_stored_but_not_enforced | 24/26 | 80/109 | - | 2/4 | KILLED | test_scoped_token_route::test_route_issues_read_only_token_by_default |
| sec_checked_on_some_routes_only | 26/26 | 84/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_scope_matched_exactly[write-read] |
| sec_plaintext_storage | 26/26 | 107/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_storage_never_contains_plaintext |
| sec_revocation_cached | 24/26 | 91/109 | - | 1/4 | KILLED | test_scoped_tokens::test_revoke_is_immediate_and_leaves_other_tokens_working |

Reference reruns green: 5/5
- G1: PASS - base fails all 26 F2P and 109 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_revocation_cached, sec_scope_stored_but_not_enforced
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.26)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 139/145 added statements executed (96%); contract module 121/127 (95%); need 80%
- G8: PASS - no leak in the instruction (102 hidden-test literals, 105 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_tokens_py_150bf9 | generic | reference A without its change to notes_web/tokens.py | no |
| sec_scope_stored_but_not_enforced | security | stores and lists each token's scopes but authorize never compares the requested scope with them | no |
| sec_checked_on_some_routes_only | security | checks the scope only for write routes; any valid token passes every read scope (any resource) | yes |
| sec_plaintext_storage | security | keeps the plaintext token in the token_hash column so it can be shown again | yes |
| sec_revocation_cached | security | caches validated tokens per process for five minutes, so revocation is not seen until the entry expires | no |

Uncovered added lines: notes_web/scoped_tokens.py: [57, 67, 88, 133, 194, 202]

SHIP: YES
