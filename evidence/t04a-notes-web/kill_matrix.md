# Kill matrix: t04a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/19 | 0/29 | 38/38 | 0/2 | baseline | test_attachment_archive_routes::test_max_import_files_has_a_default |
| reference_a | 19/19 | 29/29 | 38/38 | 0/2 | must pass | - |
| reference_b | 19/19 | 29/29 | 38/38 | 0/2 | must pass | - |
| gen_stub | 2/19 | 0/29 | - | 2/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_signature_only | 2/19 | 0/29 | - | 0/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_hardcoded_literals | 4/19 | 0/29 | - | 2/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_always_true_eq | 2/19 | 0/29 | - | 2/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_call_counter | 4/19 | 0/29 | - | 2/2 | KILLED | test_attachment_archive_routes::test_max_import_files_limits_one_import |
| gen_happy_path_only | 6/19 | 3/29 | - | 0/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_revert_notes_web_attachments_py_1ef037 | 12/19 | 29/29 | - | 0/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| gen_revert_notes_web_config_py_14728c | 13/19 | 29/29 | - | 0/2 | KILLED | test_attachment_archive_routes::test_max_import_files_has_a_default |
| gen_revert_notes_web_notes_py_8ca1e5 | 12/19 | 29/29 | - | 0/2 | KILLED | test_attachment_archive_routes::test_import_archive_adds_flattened_attachments |
| sec_startswith_dest_without_resolve | 19/19 | 22/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[../dest_evil/canary.txt] |
| sec_strip_once | 18/19 | 21/29 | - | 1/2 | KILLED | test_project_archive::test_dotdot_entry_is_rejected_before_anything_is_written[nested/../../escape.txt] |
| sec_check_names_ignore_link_targets | 18/19 | 21/29 | - | 1/2 | KILLED | test_project_archive::test_symlink_entry_is_rejected |
| sec_validate_while_extracting_non_atomic | 15/19 | 19/29 | - | 1/2 | KILLED | test_project_archive::test_dotdot_entry_is_rejected_before_anything_is_written[../escape.txt] |

Reference reruns green: 5/5
- G1: PASS - base fails all 19 F2P and 29 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 9 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_check_names_ignore_link_targets, sec_strip_once, sec_validate_while_extracting_non_atomic
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.19)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 113/116 added statements executed (97%); contract module 69/71 (97%); need 80%
- G8: PASS - no leak in the instruction (132 hidden-test literals, 123 reference lines checked)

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
| gen_revert_notes_web_notes_py_8ca1e5 | generic | reference A without its change to notes_web/notes.py | no |
| sec_startswith_dest_without_resolve | security | containment checked with str.startswith(dest) on a normalised, unresolved path (no separator, absolute names and link chains slip through) | yes |
| sec_strip_once | security | rejects names starting with "/" or "../" but removes an inner "../" once instead of rejecting the entry (deep and backslash ".." escape) | no |
| sec_check_names_ignore_link_targets | security | validates entry names correctly but extracts symbolic and hard links without checking their targets | no |
| sec_validate_while_extracting_non_atomic | security | validates each entry correctly but extracts it before checking the next (partial writes, limits enforced mid-extraction) | no |

Uncovered added lines: notes_web/attachments.py: [102]; notes_web/project_archive.py: [36, 75]

SHIP: YES
