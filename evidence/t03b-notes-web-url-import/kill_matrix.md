# Kill matrix: t03b-notes-web-url-import

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/22 | 0/87 | 38/38 | 0/3 | baseline | collection error: test_url_import |
| reference_a | 22/22 | 87/87 | 38/38 | 0/3 | must pass | - |
| reference_b | 22/22 | 87/87 | 38/38 | 0/3 | must pass | - |
| gen_stub | 8/22 | 0/87 | - | 0/3 | KILLED | test_url_import::test_fetch_url_returns_body_and_sends_host_header |
| gen_signature_only | 3/22 | 0/87 | - | 0/3 | KILLED | test_url_import::test_fetch_url_returns_body_and_sends_host_header |
| gen_hardcoded_literals | 8/22 | 0/87 | - | 0/3 | KILLED | test_url_import::test_fetch_url_returns_body_and_sends_host_header |
| gen_always_true_eq | 3/22 | 0/87 | - | 3/3 | KILLED | test_url_import::test_fetch_url_returns_body_and_sends_host_header |
| gen_call_counter | 9/22 | 0/87 | - | 0/3 | KILLED | test_url_import::test_fetch_url_keeps_query_string |
| gen_happy_path_only | 3/22 | 0/87 | - | 0/3 | KILLED | test_url_import::test_fetch_url_returns_body_and_sends_host_header |
| gen_revert_notes_web_config_py_14728c | 9/22 | 87/87 | - | 0/3 | KILLED | test_url_import::test_import_creates_note_with_fetched_text |
| gen_revert_notes_web_notes_py_8ca1e5 | 6/22 | 87/87 | - | 0/3 | KILLED | test_url_import::test_import_creates_note_with_fetched_text |
| sec_string_denylist_of_localhost_127_0_0_1 | 22/22 | 26/87 | - | 2/3 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[evil.test-False] |
| sec_validate_before_dns_only | 22/22 | 28/87 | - | 2/3 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[evil.test-False] |
| sec_check_first_url_but_follow_redirects_blindly | 22/22 | 55/87 | - | 1/3 | KILLED | test_gauntlet_sec_t03::test_t03_dns_rebinding_after_check_blocked |
| sec_ipv4_only_range_check | 22/22 | 59/87 | - | 0/3 | KILLED | test_gauntlet_sec_t03::test_t03_resolved_internal_address_blocked[v6-loopback.example.test-False] |

Reference reruns green: 5/5
- G1: PASS - base fails all 22 F2P and 87 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.14)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 123/136 added statements executed (90%); contract module 88/99 (89%); need 80%
- G8: PASS - no leak in the instruction (131 hidden-test literals, 170 reference lines checked)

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
| sec_string_denylist_of_localhost_127_0_0_1 | security | string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved | yes |
| sec_validate_before_dns_only | security | checks IP literals only; host names are not resolved and checked before connecting | yes |
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then urllib follows redirects to any target unchecked | yes |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | yes |

Uncovered added lines: notes_web/notes.py: [96, 99]; notes_web/url_import.py: [43, 56, 63, 67, 76, 98, 99, 110, 111, 127, 147]

SHIP: YES
