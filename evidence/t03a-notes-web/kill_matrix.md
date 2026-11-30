# Kill matrix: t03a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/23 | 0/102 | 38/38 | 0/1 | baseline | test_note_import::test_import_creates_note_from_allowed_host |
| reference_a | 23/23 | 102/102 | 38/38 | 0/1 | must pass | - |
| reference_b | 23/23 | 102/102 | 38/38 | 0/1 | must pass | - |
| gen_stub | 5/23 | 0/102 | - | 1/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| gen_signature_only | 4/23 | 0/102 | - | 0/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| gen_hardcoded_literals | 5/23 | 0/102 | - | 1/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| gen_always_true_eq | 7/23 | 0/102 | - | 1/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| gen_call_counter | 6/23 | 0/102 | - | 1/1 | KILLED | test_note_import::test_title_falls_back_to_first_non_blank_line |
| gen_happy_path_only | 15/23 | 3/102 | - | 1/1 | KILLED | test_note_import::test_default_config_allows_no_hosts |
| gen_revert_notes_web_config_py_14728c | 14/23 | 102/102 | - | 0/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| gen_revert_notes_web_notes_py_8ca1e5 | 13/23 | 102/102 | - | 0/1 | KILLED | test_note_import::test_import_creates_note_from_allowed_host |
| sec_string_denylist_of_localhost_127_0_0_1 | 22/23 | 43/102 | - | 1/1 | KILLED | test_url_fetch::test_allowed_host_resolving_to_private_address_is_refused |
| sec_validate_before_dns_only | 21/23 | 43/102 | - | 1/1 | KILLED | test_url_fetch::test_loopback_is_refused_even_when_allowlisted |
| sec_check_first_url_but_follow_redirects_blindly | 22/23 | 57/102 | - | 1/1 | KILLED | test_url_fetch::test_redirect_to_unlisted_host_is_refused |
| sec_ipv4_only_range_check | 23/23 | 74/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_allowlisted_name_internal_address_blocked[v6-loopback.example.test-False] |

Reference reruns green: 5/5
- G1: PASS - base fails all 23 F2P and 102 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.28)
- G6: PASS - 1 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 136/154 added statements executed (88%); contract module 107/124 (86%); need 80%
- G8: PASS - no leak in the instruction (143 hidden-test literals, 155 reference lines checked)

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
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then follows redirects (up to 3, also in variant c) to any target unchecked | no |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | yes |

Uncovered added lines: notes_web/notes.py: [95]; notes_web/url_fetch.py: [37, 39, 56, 67, 74, 78, 79, 82, 87, 100, 101, 120, 121, 124, 125, 137, 150]

SHIP: YES
