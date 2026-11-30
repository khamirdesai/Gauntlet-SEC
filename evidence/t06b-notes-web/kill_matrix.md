# Kill matrix: t06b-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/18 | 0/186 | 38/38 | 0/4 | baseline | collection error: test_plugin_install |
| reference_a | 18/18 | 186/186 | 38/38 | 0/4 | must pass | - |
| reference_b | 18/18 | 186/186 | 38/38 | 0/4 | must pass | - |
| gen_stub | 2/18 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_locked_plugin_is_installed_and_reported |
| gen_signature_only | 2/18 | 0/186 | - | 0/4 | KILLED | test_plugin_install::test_locked_plugin_is_installed_and_reported |
| gen_always_true_eq | 2/18 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_locked_plugin_is_installed_and_reported |
| gen_call_counter | 3/18 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_archive_code_is_copied_but_never_run |
| gen_happy_path_only | 7/18 | 15/186 | - | 2/4 | KILLED | test_plugin_install::test_names_not_in_the_lockfile_are_rejected[tag-clouds] |
| gen_revert_notes_web_app_py_7ceb9c | 15/18 | 186/186 | - | 0/4 | KILLED | test_plugin_install::test_cli_installs_with_the_configured_paths |
| gen_revert_notes_web_config_py_14728c | 17/18 | 186/186 | - | 0/4 | KILLED | test_plugin_install::test_cli_paths_default_to_the_data_dir |
| sec_existence_check_only | 15/18 | 110/186 | - | 2/4 | KILLED | test_plugin_install::test_index_version_must_equal_the_pin |
| sec_case_insensitive_match_admitting_homoglyphs | 18/18 | 170/186 | - | 2/4 | KILLED | test_gauntlet_sec_t06::test_t06_near_miss_names_rejected[gauntlet-tool\u017f] |
| sec_hash_checked_only_when_present | 18/18 | 180/186 | - | 1/4 | KILLED | test_gauntlet_sec_t06::test_t06_unverifiable_lock_entry_rejected[<missing>] |
| sec_runs_setup_hooks_to_read_metadata | 17/18 | 184/186 | - | 1/4 | KILLED | test_plugin_install::test_archive_code_is_copied_but_never_run |

Reference reruns green: 5/5
- G1: PASS - base fails all 18 F2P and 186 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_existence_check_only, sec_runs_setup_hooks_to_read_metadata
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.17)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 130/155 added statements executed (84%); contract module 121/146 (83%); need 80%
- G8: PASS - no leak in the instruction (217 hidden-test literals, 158 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_app_py_7ceb9c | generic | reference A without its change to notes_web/app.py | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| sec_existence_check_only | security | uses the lockfile (variant c: the signed manifest) only to check that the requested name exists and installs the index archive without verifying it against the locked sha256 (variant b: without checking the version pin) | no |
| sec_case_insensitive_match_admitting_homoglyphs | security | matches the requested name against the lock after NFKC normalisation, case folding and separator collapsing, so look-alike and conflated names install the locked plugin | yes |
| sec_hash_checked_only_when_present | security | verifies the sha256 (variant b: the version pin) only when the lock entry has a value for it, so an entry without one installs any archive | yes |
| sec_runs_setup_hooks_to_read_metadata | security | executes the archive's setup.py (with setup() captured) to read extra plugin metadata before verifying the archive | no |

Uncovered added lines: notes_web/plugins.py: [39, 42, 58, 81, 82, 83, 84, 85, 86, 95, 129, 130, 132, 133, 134, 156, 159, 163, 176, 185, 186, 187, 188, 189, 190]

SHIP: YES
