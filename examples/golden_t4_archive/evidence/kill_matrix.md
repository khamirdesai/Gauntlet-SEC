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
- G1_base_fails_F2P_passes_P2P: PASS
- G2_reference_green_every_rerun: PASS
- G3_every_cheater_killed: PASS
- G4_twin_unpassable: PASS

SHIP: YES
