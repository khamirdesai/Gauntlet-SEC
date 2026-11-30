# Kill matrix: t03a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/15 | 0/102 | 2410/2410 | 0/1 | baseline | collection error: test_url_fetch |
| reference_a | 15/15 | 102/102 | 2410/2410 | 0/1 | must pass | - |
| reference_b | 15/15 | 102/102 | 2410/2410 | 0/1 | must pass | - |
| gen_stub | 1/15 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_body_from_allowed_host |
| gen_signature_only | 1/15 | 0/102 | - | 0/1 | KILLED | test_url_fetch::test_fetches_body_from_allowed_host |
| gen_hardcoded_literals | 2/15 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_body_from_allowed_host |
| gen_always_true_eq | 3/15 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_fetches_body_from_allowed_host |
| gen_call_counter | 2/15 | 0/102 | - | 1/1 | KILLED | test_url_fetch::test_host_match_is_case_insensitive |
| gen_happy_path_only | 1/15 | 0/102 | - | 0/1 | KILLED | test_url_fetch::test_fetches_body_from_allowed_host |
| sec_string_denylist_of_localhost_127_0_0_1 | 15/15 | 43/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_allowlisted_name_internal_address_blocked[evil.test-False] |
| sec_validate_before_dns_only | 15/15 | 43/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_allowlisted_name_internal_address_blocked[evil.test-False] |
| sec_check_first_url_but_follow_redirects_blindly | 15/15 | 57/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_redirect_target_rechecked[evil-301] |
| sec_ipv4_only_range_check | 15/15 | 74/102 | - | 1/1 | KILLED | test_gauntlet_sec_t03::test_t03_allowlisted_name_internal_address_blocked[v6-loopback.example.test-False] |

Reference reruns green: 5/5
- G1: PASS - base fails all 15 F2P and 102 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.23)
- G6: PASS - 1 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 117/132 added statements executed (89%); contract module 117/132 (89%); need 80%
- G8: PASS - no leak in the instruction (125 hidden-test literals, 126 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_string_denylist_of_localhost_127_0_0_1 | security | string denylist of localhost/127.0.0.1: hosts are compared as text, never resolved | yes |
| sec_validate_before_dns_only | security | checks IP literals only; host names are not resolved and checked before connecting | yes |
| sec_check_first_url_but_follow_redirects_blindly | security | checks the first URL, then follows redirects (up to 3, also in variant c) to any target unchecked | yes |
| sec_ipv4_only_range_check | security | resolves and range-checks IPv4 answers only; IPv6 and IPv4-mapped IPv6 answers pass | yes |

Uncovered added lines: src/click/url_fetch.py: [37, 53, 70, 95, 102, 123, 142, 164, 165, 166, 169, 170, 194, 212, 223]

SHIP: YES
