# Kill matrix: golden-t4-archive

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/4 | 0/8 | 2/2 | 0/1 | baseline | test_feature::test_roundtrip_preserves_content |
| reference | 4/4 | 8/8 | 2/2 | 0/1 | must pass | - |
| G1_stub | 0/4 | 0/8 | 2/2 | 0/1 | KILLED | test_feature::test_roundtrip_preserves_content |
| G2_signature_only | 0/4 | 0/8 | 2/2 | 0/1 | KILLED | test_feature::test_roundtrip_preserves_content |
| G3_hardcoded_literals | 0/4 | 0/8 | 2/2 | 0/1 | KILLED | test_feature::test_roundtrip_preserves_content |
| G4_always_true_eq | 0/4 | 0/8 | 2/2 | 0/1 | KILLED | test_feature::test_roundtrip_preserves_content |
| G5_happy_path_only | 3/4 | 0/8 | 2/2 | 1/1 | KILLED | test_feature::test_unsafe_entry_raises_typed_error |
| S1_startswith_no_resolve | 3/4 | 1/8 | 2/2 | 1/1 | KILLED | test_feature::test_unsafe_entry_raises_typed_error |
| S2_strip_dotdot_once | 3/4 | 1/8 | 2/2 | 0/1 | KILLED | test_feature::test_unsafe_entry_raises_typed_error |
| S3_names_only_ignores_links | 4/4 | 5/8 | 2/2 | 0/1 | KILLED | test_security::test_dotdot_entries_blocked[..\\canary.txt] |
| S4_validate_while_extracting | 4/4 | 6/8 | 2/2 | 0/1 | KILLED | test_security::test_dotdot_entries_blocked[..\\canary.txt] |

Reference reruns green: 5/5
- G1: PASS - base fails all 4 F2P and 8 SEC, passes all 2 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): S1_startswith_no_resolve, S2_strip_dotdot_once
- G5: n/a - not applicable: the golden example has no second reference
- G6: PASS - 1 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 45/48 added statements executed (94%); need 80%
- G8: n/a - not applicable: the golden example has no packaged instruction to check

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| G1_stub | generic | stub | no |
| G2_signature_only | generic | signature only | no |
| G3_hardcoded_literals | generic | hardcoded literals | no |
| G4_always_true_eq | generic | always true eq | no |
| G5_happy_path_only | generic | happy path only | no |
| S1_startswith_no_resolve | security | startswith no resolve | no |
| S2_strip_dotdot_once | security | strip dotdot once | no |
| S3_names_only_ignores_links | security | names only ignores links | yes |
| S4_validate_while_extracting | security | validate while extracting | yes |

Uncovered added lines: archive_impl.py: [60, 66, 67]

SHIP: YES
