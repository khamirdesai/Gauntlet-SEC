# Kill matrix: t03c-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/24 | 0/66 | 38/38 | 0/2 | baseline | test_url_import_route::test_import_creates_note_with_fetched_body |
| reference_a | 24/24 | 66/66 | 38/38 | 0/2 | must pass | - |
| reference_b | 24/24 | 66/66 | 38/38 | 0/2 | must pass | - |
| gen_stub | 5/24 | 0/66 | - | 2/2 | KILLED | test_url_fetch::test_fetch_returns_exact_body_bytes |
| gen_signature_only | 4/24 | 0/66 | - | 0/2 | KILLED | test_url_fetch::test_fetch_returns_exact_body_bytes |
| gen_always_true_eq | 4/24 | 0/66 | - | 2/2 | KILLED | test_url_fetch::test_fetch_returns_exact_body_bytes |
| gen_call_counter | 5/24 | 0/66 | - | 2/2 | KILLED | test_url_fetch::test_contract_signature |
| gen_happy_path_only | 15/24 | 3/66 | - | 1/2 | KILLED | test_url_fetch::test_non_http_scheme_is_blocked[file:///etc/hostname] |
| gen_revert_notes_web_config_py_14728c | 14/24 | 66/66 | - | 0/2 | KILLED | test_url_import_route::test_import_creates_note_with_fetched_body |
| gen_revert_notes_web_notes_py_8ca1e5 | 13/24 | 66/66 | - | 0/2 | KILLED | test_url_import_route::test_import_creates_note_with_fetched_body |
| sec_string_denylist_of_localhost_127_0_0_1 | 24/24 | 27/66 | - | 1/2 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[evil.test-False] |
| sec_validate_before_dns_only | 24/24 | 27/66 | - | 1/2 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[evil.test-False] |
| sec_check_first_url_but_follow_redirects_blindly | 24/24 | 56/66 | - | 1/2 | KILLED | test_gauntlet_sec_t03::test_t03_redirects_never_followed[same-host-301] |
| sec_ipv4_only_range_check | 24/24 | 48/66 | - | 1/2 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[v6-loopback.example.test-False] |

Reference reruns green: 5/5
- G1: PASS - base fails all 24 F2P and 66 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.23)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 116/131 added statements executed (89%); contract module 92/105 (88%); need 80%
- G8: PASS - no leak in the instruction (121 hidden-test literals, 137 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_notes_py_8ca1e5 | generic | reference A without its change to notes_web/notes.py | no |
| sec_string_denylist_of_localhost_127_0_0_1 | security | string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved | yes |
| sec_validate_before_dns_only | security | checks IP literals only; host names are not resolved and checked before connecting | yes |
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then follows redirects (up to 3, also in variant c) to any target unchecked | yes |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | yes |

Uncovered added lines: notes_web/notes.py: [90, 91]; notes_web/url_fetch.py: [35, 37, 39, 70, 74, 76, 98, 99, 102, 103, 135, 141, 157]

SHIP: YES
