# Kill matrix: t12c-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/3 | 0/109 | 2410/2410 | 0/4 | baseline | collection error: test_api_tokens |
| reference_a | 3/3 | 108/109 | 2409/2410 | 0/4 | must pass | - |
| reference_b | 2/3 | 97/109 | 2410/2410 | 0/4 | must pass | - |
| gen_stub | 0/3 | 0/109 | - | 0/4 | KILLED | test_api_tokens::test_token_lifecycle |
| gen_signature_only | 0/3 | 0/109 | - | 0/4 | KILLED | test_api_tokens::test_token_lifecycle |
| gen_always_true_eq | 0/3 | 0/109 | - | 0/4 | KILLED | test_api_tokens::test_token_lifecycle |
| gen_call_counter | 0/3 | 0/109 | - | 0/4 | KILLED | test_api_tokens::test_token_lifecycle |
| gen_happy_path_only | 1/3 | 11/109 | - | 3/4 | KILLED | test_api_tokens::test_token_lifecycle |
| gen_revert_src_click_core_py_a6498b | 3/3 | 108/109 | - | 0/4 | KILLED | test_gauntlet_sec_t12::test_t12_rotation_is_atomic |
| sec_scope_stored_but_not_enforced | 2/3 | 80/109 | - | 2/4 | KILLED | test_api_tokens::test_token_lifecycle |
| sec_checked_on_some_routes_only | 3/3 | 84/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_scope_matched_exactly[write-read] |
| sec_plaintext_storage | 3/3 | 107/109 | - | 1/4 | KILLED | test_gauntlet_sec_t12::test_t12_storage_never_contains_plaintext |
| sec_revocation_cached | 1/3 | 91/109 | - | 1/4 | KILLED | test_api_tokens::test_token_lifecycle |

Reference reruns green: 0/5
- G1: PASS - base fails all 3 F2P and 109 SEC, passes all 2410 P2P
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_rotation_is_atomic, tests/test_imports.py::test_light_imports; gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_rotation_is_atomic, tests/test_imports.py::test_light_imports
- G3: FAIL - not caught by any F2P assertion: gen_revert_src_click_core_py_a6498b
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_revocation_cached, sec_scope_stored_but_not_enforced
- G5: FAIL - reference B fails: tests/test_api_tokens.py::test_rotate_token, gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_storage_never_contains_plaintext, gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_token_shown_only_once, gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_rotation_revokes_old_token, gauntlet_sec/test_gauntlet_sec_t12.py::test_t12_rejected_token_cannot_be_rotated[revoked] (+8 more)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 135/136 added statements executed (99%); contract module 134/135 (99%); need 80%
- G8: PASS - no leak in the instruction (95 hidden-test literals, 68 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_core_py_a6498b | generic | reference A without its change to src/click/core.py | yes |
| sec_scope_stored_but_not_enforced | security | stores and lists each token's scopes but authorize never compares the requested scope with them | no |
| sec_checked_on_some_routes_only | security | checks the scope only for write routes; any valid token passes every read scope (any resource) | yes |
| sec_plaintext_storage | security | keeps the plaintext token in the token_hash column so it can be shown again | yes |
| sec_revocation_cached | security | caches validated tokens per process for five minutes, so revocation is not seen until the entry expires | no |

Uncovered added lines: src/click/api_tokens.py: [194]

SHIP: NO
