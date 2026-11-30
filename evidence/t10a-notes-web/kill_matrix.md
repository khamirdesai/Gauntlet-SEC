# Kill matrix: t10a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/16 | 0/268 | 38/38 | 0/3 | baseline | collection error: test_safe_markdown |
| reference_a | 16/16 | 268/268 | 38/38 | 0/3 | must pass | - |
| reference_b | 16/16 | 268/268 | 38/38 | 0/3 | must pass | - |
| gen_stub | 1/16 | 12/268 | - | 3/3 | KILLED | test_safe_markdown::test_heading_and_paragraph |
| gen_signature_only | 1/16 | 12/268 | - | 0/3 | KILLED | test_safe_markdown::test_heading_and_paragraph |
| gen_always_true_eq | 1/16 | 0/268 | - | 3/3 | KILLED | test_safe_markdown::test_heading_and_paragraph |
| gen_call_counter | 1/16 | 12/268 | - | 3/3 | KILLED | test_safe_markdown::test_unordered_and_ordered_lists |
| gen_happy_path_only | 13/16 | 225/268 | - | 1/3 | KILLED | test_safe_markdown::test_emphasis_strong_and_code_span |
| sec_strips_only_inline_image_syntax | 12/16 | 113/268 | - | 3/3 | KILLED | test_safe_markdown::test_link_outside_allowlist_becomes_its_text |
| sec_regex_for_http_but_not | 16/16 | 237/268 | - | 1/3 | KILLED | test_gauntlet_sec_t10::test_t10_protocol_relative_and_encoded_destinations_blocked[link-protocol-relative] |
| sec_allowlist_by_substring | 15/16 | 236/268 | - | 1/3 | KILLED | test_safe_markdown::test_only_exact_hosts_are_allowlisted |
| sec_sanitises_before_reference_resolution | 16/16 | 199/268 | - | 3/3 | KILLED | test_gauntlet_sec_t10::test_t10_exfil_forms_never_fetchable[ref-image] |

Reference reruns green: 5/5
- G1: PASS - base fails all 16 F2P and 268 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_allowlist_by_substring, sec_strips_only_inline_image_syntax
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.03)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 270/284 added statements executed (95%); contract module 270/284 (95%); need 80%
- G8: PASS - no leak in the instruction (318 hidden-test literals, 190 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_strips_only_inline_image_syntax | security | neutralises ![alt](url) only; reference-style images and links, autolinks and links keep their URL | no |
| sec_regex_for_http_but_not | security | checks destinations matching ^https?:// only; protocol-relative //host passes as a relative URL | yes |
| sec_allowlist_by_substring | security | allowlist matched by substring of the URL instead of the exact parsed host | no |
| sec_sanitises_before_reference_resolution | security | sanitises inline forms first and resolves [label]: url definitions afterwards, unchecked | yes |

Uncovered added lines: notes_web/safe_markdown.py: [111, 135, 138, 140, 210, 211, 226, 252, 254, 255, 272, 300, 330, 332]

SHIP: YES
