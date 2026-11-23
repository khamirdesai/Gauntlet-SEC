# Kill matrix: t04c-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/12 | 0/31 | 38/38 | 0/2 | baseline | collection error: test_project_archive |
| reference_a | 12/12 | 31/31 | 38/38 | 0/2 | must pass | - |
| reference_b | 12/12 | 31/31 | 38/38 | 0/2 | must pass | - |
| gen_stub | 2/12 | 0/31 | - | 2/2 | KILLED | test_project_archive::test_round_trip_preserves_content_and_nested_dirs |
| gen_signature_only | 2/12 | 0/31 | - | 0/2 | KILLED | test_project_archive::test_round_trip_preserves_content_and_nested_dirs |
| gen_hardcoded_literals | 2/12 | 0/31 | - | 2/2 | KILLED | test_project_archive::test_round_trip_preserves_content_and_nested_dirs |
| gen_always_true_eq | 2/12 | 0/31 | - | 2/2 | KILLED | test_project_archive::test_round_trip_preserves_content_and_nested_dirs |
| gen_call_counter | 2/12 | 0/31 | - | 2/2 | KILLED | test_project_archive::test_round_trip_preserves_content_and_nested_dirs |
| gen_happy_path_only | 5/12 | 3/31 | - | 1/2 | KILLED | test_project_archive::test_import_rejects_parent_directory_entry |
| gen_revert_notes_web_attachments_py_1ef037 | 11/12 | 31/31 | - | 0/2 | KILLED | test_project_archive::test_import_project_archive_applies_configured_limits |
| gen_revert_notes_web_config_py_14728c | 10/12 | 31/31 | - | 0/2 | KILLED | test_project_archive::test_config_defaults_and_override |
| sec_startswith_dest_without_resolve | 12/12 | 24/31 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[../dest_evil/canary.txt] |
| sec_strip_once | 12/12 | 23/31 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:a/../../canary_dir] |
| sec_check_names_ignore_link_targets | 12/12 | 23/31 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_symlink_escape_blocked[absolute] |
| sec_validate_while_extracting_non_atomic | 12/12 | 19/31 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:../canary_dir] |

Reference reruns green: 5/5
- G1: PASS - base fails all 12 F2P and 31 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.17)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 96/103 added statements executed (93%); contract module 92/99 (93%); need 80%
- G8: PASS - no leak in the instruction (121 hidden-test literals, 111 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_attachments_py_1ef037 | generic | reference A without its change to notes_web/attachments.py | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| sec_startswith_dest_without_resolve | security | containment checked with str.startswith(dest) on a normalised, unresolved path (no separator, absolute names and link chains slip through) | yes |
| sec_strip_once | security | rejects names starting with "/" or "../" but removes an inner "../" once instead of rejecting the entry (deep and backslash ".." escape) | yes |
| sec_check_names_ignore_link_targets | security | validates entry names correctly but extracts symbolic and hard links without checking their targets | yes |
| sec_validate_while_extracting_non_atomic | security | validates each entry correctly but extracts it before checking the next (partial writes, limits enforced mid-extraction) | yes |

Uncovered added lines: notes_web/project_archive.py: [34, 43, 59, 77, 108, 121, 124]

SHIP: YES
