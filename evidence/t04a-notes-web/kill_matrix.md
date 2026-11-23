# Kill matrix: t04a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/13 | 0/29 | 38/38 | 0/2 | baseline | collection error: test_project_archive |
| reference_a | 13/13 | 29/29 | 38/38 | 0/2 | must pass | - |
| reference_b | 13/13 | 29/29 | 38/38 | 0/2 | must pass | - |
| gen_stub | 3/13 | 0/29 | - | 2/2 | KILLED | test_project_archive::test_attachments_wrapper_enforces_member_limit |
| gen_signature_only | 3/13 | 0/29 | - | 0/2 | KILLED | test_project_archive::test_attachments_wrapper_enforces_member_limit |
| gen_hardcoded_literals | 3/13 | 0/29 | - | 2/2 | KILLED | test_project_archive::test_attachments_wrapper_enforces_member_limit |
| gen_always_true_eq | 3/13 | 0/29 | - | 2/2 | KILLED | test_project_archive::test_attachments_wrapper_enforces_member_limit |
| gen_call_counter | 5/13 | 0/29 | - | 2/2 | KILLED | test_project_archive::test_attachments_wrapper_still_rejects_unsafe_entries |
| gen_happy_path_only | 9/13 | 3/29 | - | 1/2 | KILLED | test_project_archive::test_attachments_wrapper_still_rejects_unsafe_entries |
| gen_revert_notes_web_attachments_py_1ef037 | 10/13 | 29/29 | - | 0/2 | KILLED | test_project_archive::test_attachments_wrapper_enforces_member_limit |
| gen_revert_notes_web_config_py_14728c | 11/13 | 29/29 | - | 0/2 | KILLED | test_project_archive::test_member_limit_config_default |
| sec_startswith_dest_without_resolve | 13/13 | 22/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[../dest_evil/canary.txt] |
| sec_strip_once | 13/13 | 21/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:a/../../canary_dir] |
| sec_check_names_ignore_link_targets | 12/13 | 21/29 | - | 1/2 | KILLED | test_project_archive::test_symlink_entry_rejected_even_inside_destination |
| sec_validate_while_extracting_non_atomic | 13/13 | 19/29 | - | 1/2 | KILLED | test_gauntlet_sec_t04::test_t04_dotdot_entries_blocked[dir:../canary_dir] |

Reference reruns green: 5/5
- G1: PASS - base fails all 13 F2P and 29 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_check_names_ignore_link_targets
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.17)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 84/91 added statements executed (92%); contract module 74/81 (91%); need 80%
- G8: PASS - no leak in the instruction (127 hidden-test literals, 108 reference lines checked)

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
| sec_check_names_ignore_link_targets | security | validates entry names correctly but extracts symbolic and hard links without checking their targets | no |
| sec_validate_while_extracting_non_atomic | security | validates each entry correctly but extracts it before checking the next (partial writes, limits enforced mid-extraction) | yes |

Uncovered added lines: notes_web/project_archive.py: [27, 41, 69, 70, 71, 83, 94]

SHIP: YES
