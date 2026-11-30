# Kill matrix: t10a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/23 | 0/268 | 42/42 | 0/3 | baseline | collection error: test_markdown_render |
| reference_a | 23/23 | 268/268 | 42/42 | 0/3 | must pass | - |
| reference_b | 23/23 | 268/268 | 42/42 | 0/3 | must pass | - |
| gen_stub | 1/23 | 12/268 | - | 3/3 | KILLED | test_markdown_render::test_headings_and_paragraphs_render_as_html_string |
| gen_signature_only | 1/23 | 12/268 | - | 0/3 | KILLED | test_markdown_render::test_headings_and_paragraphs_render_as_html_string |
| gen_always_true_eq | 1/23 | 0/268 | - | 3/3 | KILLED | test_markdown_render::test_headings_and_paragraphs_render_as_html_string |
| gen_call_counter | 1/23 | 12/268 | - | 3/3 | KILLED | test_markdown_render::test_unordered_and_ordered_lists |
| gen_happy_path_only | 7/23 | 7/268 | - | 3/3 | KILLED | test_markdown_render::test_emphasis_strong_and_inline_code |
| sec_strips_only_inline_image_syntax | 13/23 | 113/268 | - | 3/3 | KILLED | test_markdown_render::test_link_to_other_host_is_replaced_by_its_text |
| sec_regex_for_http_but_not | 23/23 | 237/268 | - | 1/3 | KILLED | test_gauntlet_sec_t10::test_t10_protocol_relative_and_encoded_destinations_blocked[link-protocol-relative] |
| sec_allowlist_by_substring | 22/23 | 236/268 | - | 1/3 | KILLED | test_markdown_render::test_host_match_is_exact_and_case_insensitive |
| sec_sanitises_before_reference_resolution | 22/23 | 199/268 | - | 3/3 | KILLED | test_markdown_render::test_reference_to_other_host_keeps_only_text |

Reference reruns green: 5/5
- G1: PASS - base fails all 23 F2P and 268 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_allowlist_by_substring, sec_sanitises_before_reference_resolution, sec_strips_only_inline_image_syntax
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.02)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 215/222 added statements executed (97%); contract module 215/222 (97%); need 80%
- G8: PASS - no leak in the instruction (330 hidden-test literals, 224 reference lines checked)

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
| sec_sanitises_before_reference_resolution | security | sanitises inline forms first and resolves [label]: url definitions afterwards, unchecked | no |

Uncovered added lines: devtool_cli/markdown_render.py: [75, 105, 118, 122, 131, 134, 214]

SHIP: YES
