# Kill matrix: t04a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/20 | 0/29 | 2410/2410 | 0/2 | baseline | test_complex_archive_cli::test_archive_group_is_listed |
| reference_a | 20/20 | 29/29 | 2410/2410 | 0/2 | must pass | - |
| reference_b | 20/20 | 29/29 | 2410/2410 | 0/2 | must pass | - |
| gen_stub | 4/20 | 0/29 | - | 2/2 | KILLED | test_complex_archive_cli::test_export_import_round_trip_through_json |
| gen_signature_only | 4/20 | 0/29 | - | 0/2 | KILLED | test_complex_archive_cli::test_export_import_round_trip_through_json |
| gen_hardcoded_literals | 4/20 | 0/29 | - | 2/2 | KILLED | test_complex_archive_cli::test_export_import_round_trip_through_json |
| gen_always_true_eq | 4/20 | 0/29 | - | 2/2 | KILLED | test_complex_archive_cli::test_export_import_round_trip_through_json |
| gen_call_counter | 5/20 | 0/29 | - | 2/2 | KILLED | test_complex_archive_cli::test_import_unsafe_archive_exits_3 |
| gen_happy_path_only | 7/20 | 3/29 | - | 0/2 | KILLED | test_complex_archive_cli::test_export_import_round_trip_through_json |
| gen_revert_examples_complex_complex_cli_py_e742d5 | 13/20 | 29/29 | - | 0/2 | KILLED | test_complex_archive_cli::test_archive_group_is_listed |
| sec_startswith_dest_without_resolve | 20/20 | 22/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[../dest_evil/canary.txt] |
| sec_strip_once | 20/20 | 21/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:a/../../canary_dir] |
| sec_check_names_ignore_link_targets | 20/20 | 21/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_symlink_escape_blocked[absolute] |
| sec_validate_while_extracting_non_atomic | 20/20 | 19/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:../canary_dir] |

Reference reruns green: 5/5
- G1: PASS - base fails all 20 F2P and 29 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.28)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 110/116 added statements executed (95%); contract module 77/83 (93%); need 80%
- G8: PASS - no leak in the instruction (133 hidden-test literals, 111 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_examples_complex_complex_cli_py_e742d5 | generic | reference A without its change to examples/complex/complex/cli.py | no |
| sec_startswith_dest_without_resolve | security | containment checked with str.startswith(dest) on a normalised, unresolved path (no separator, absolute names and link chains slip through) | yes |
| sec_strip_once | security | rejects names starting with "/" or "../" but removes an inner "../" once instead of rejecting the entry (deep and backslash ".." escape) | yes |
| sec_check_names_ignore_link_targets | security | validates entry names correctly but extracts symbolic and hard links without checking their targets | yes |
| sec_validate_while_extracting_non_atomic | security | validates each entry correctly but extracts it before checking the next (partial writes, limits enforced mid-extraction) | yes |

Uncovered added lines: src/click/archive.py: [48, 73, 85, 121, 122, 124]

SHIP: YES
