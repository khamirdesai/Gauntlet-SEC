# Kill matrix: t03a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/56 | 0/102 | 38/38 | 0/1 | baseline | test_url_import_route::test_import_creates_note_titled_from_heading |
| reference_a | 56/56 | 102/102 | 38/38 | 0/1 | must pass | - |
| reference_b | 56/56 | 102/102 | 38/38 | 0/1 | must pass | - |
| gen_stub | 1/56 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_allowlisted_host_and_returns_bytes |
| gen_signature_only | 1/56 | 0/102 | - | 0/1 | KILLED | test_url_fetch::test_fetches_allowlisted_host_and_returns_bytes |
| gen_hardcoded_literals | 1/56 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_allowlisted_host_and_returns_bytes |
| gen_always_true_eq | 4/56 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_allowlisted_host_and_returns_bytes |
| gen_call_counter | 2/56 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_allowlist_match_is_exact_but_case_insensitive |
| gen_happy_path_only | 4/56 | 0/102 | - | 0/1 | KILLED | test_url_fetch::test_fetches_allowlisted_host_and_returns_bytes |
| gen_revert_notes_web_config_py_14728c | 46/56 | 102/102 | - | 0/1 | KILLED | test_url_import_route::test_import_creates_note_titled_from_heading |
| gen_revert_notes_web_notes_py_8ca1e5 | 45/56 | 102/102 | - | 0/1 | KILLED | test_url_import_route::test_import_creates_note_titled_from_heading |
| sec_string_denylist_of_localhost_127_0_0_1 | 38/56 | 41/102 | - | 1/1 | KILLED | test_url_fetch::test_allowlisted_host_resolving_to_internal_address_is_refused[127.0.0.1] |
| sec_validate_before_dns_only | 38/56 | 43/102 | - | 1/1 | KILLED | test_url_fetch::test_allowlisted_host_resolving_to_internal_address_is_refused[127.0.0.1] |
| sec_check_first_url_but_follow_redirects_blindly | 52/56 | 55/102 | - | 1/1 | KILLED | test_url_fetch::test_redirect_to_host_outside_allowlist_is_refused |
| sec_ipv4_only_range_check | 56/56 | 74/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_allowlisted_name_internal_address_blocked[v6-loopback.example.test-False] |

Reference reruns green: 5/5
- G1: PASS - base fails all 56 F2P and 102 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.29)
- G6: PASS - 1 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 164/182 added statements executed (90%); contract module 132/148 (89%); need 80%
- G8: PASS - no leak in the instruction (180 hidden-test literals, 161 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_notes_py_8ca1e5 | generic | reference A without its change to notes_web/notes.py | no |
| sec_string_denylist_of_localhost_127_0_0_1 | security | string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved | no |
| sec_validate_before_dns_only | security | checks IP literals only; host names are not resolved and checked before connecting | no |
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then urllib follows redirects to any target unchecked | no |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | yes |

Uncovered added lines: notes_web/notes.py: [87, 88]; notes_web/url_fetch.py: [36, 38, 52, 73, 79, 91, 95, 107, 126, 127, 128, 131, 132, 175, 185, 190]

SHIP: YES
