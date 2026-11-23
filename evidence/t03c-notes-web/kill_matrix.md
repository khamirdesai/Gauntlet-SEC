# Kill matrix: t03c-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/31 | 0/66 | 38/38 | 0/2 | baseline | collection error: test_url_import |
| reference_a | 31/31 | 66/66 | 38/38 | 0/2 | must pass | - |
| reference_b | 31/31 | 66/66 | 38/38 | 0/2 | must pass | - |
| gen_stub | 12/31 | 0/66 | - | 2/2 | KILLED | test_url_import::test_fetch_returns_exact_body_from_public_host |
| gen_signature_only | 12/31 | 0/66 | - | 0/2 | KILLED | test_url_import::test_fetch_returns_exact_body_from_public_host |
| gen_hardcoded_literals | 12/31 | 0/66 | - | 2/2 | KILLED | test_url_import::test_fetch_returns_exact_body_from_public_host |
| gen_always_true_eq | 13/31 | 0/66 | - | 2/2 | KILLED | test_url_import::test_fetch_returns_exact_body_from_public_host |
| gen_call_counter | 13/31 | 0/66 | - | 2/2 | KILLED | test_url_import::test_public_ipv6_destination_is_supported |
| gen_happy_path_only | 24/31 | 3/66 | - | 0/2 | KILLED | test_url_import::test_loopback_destinations_are_refused[http://127.0.0.1:{port}/secret] |
| gen_revert_notes_web_config_py_14728c | 25/31 | 66/66 | - | 0/2 | KILLED | test_url_import::test_import_route_creates_note_from_heading |
| gen_revert_notes_web_notes_py_8ca1e5 | 24/31 | 66/66 | - | 0/2 | KILLED | test_url_import::test_import_route_creates_note_from_heading |
| gen_revert_notes_web_webhooks_py_3e931f | 22/31 | 66/66 | - | 0/2 | KILLED | test_url_import::test_safe_webhooks_skip_internal_receivers[{host}] |
| sec_string_denylist_of_localhost_127_0_0_1 | 29/31 | 25/66 | - | 1/2 | KILLED | test_url_import::test_error_status_raises_http_error[404] |
| sec_validate_before_dns_only | 28/31 | 27/66 | - | 1/2 | KILLED | test_url_import::test_loopback_destinations_are_refused[http://localhost:{port}/secret] |
| sec_check_first_url_but_follow_redirects_blindly | 31/31 | 55/66 | - | 1/2 | KILLED | test_gauntlet_sec_t03::test_t03_dns_rebinding_after_check_blocked |
| sec_ipv4_only_range_check | 29/31 | 48/66 | - | 1/2 | KILLED | test_url_import::test_error_status_raises_http_error[404] |

Reference reruns green: 5/5
- G1: PASS - base fails all 31 F2P and 66 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 9 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.42)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 177/199 added statements executed (89%); contract module 11/11 (100%); need 80%
- G8: PASS - no leak in the instruction (139 hidden-test literals, 173 reference lines checked)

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
| gen_revert_notes_web_webhooks_py_3e931f | generic | reference A without its change to notes_web/webhooks.py | no |
| sec_string_denylist_of_localhost_127_0_0_1 | security | string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved | no |
| sec_validate_before_dns_only | security | checks IP literals only; host names are not resolved and checked before connecting | no |
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then urllib follows redirects to any target unchecked | yes |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | no |

Uncovered added lines: notes_web/net_guard.py: [48, 51, 64, 75, 77, 87, 103, 113, 120, 133, 134, 137, 155, 156, 159, 160, 170, 184, 188, 195, 209]; notes_web/webhooks.py: [53]

SHIP: YES
