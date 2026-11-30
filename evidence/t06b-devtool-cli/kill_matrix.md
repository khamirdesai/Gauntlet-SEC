# Kill matrix: t06b-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/33 | 0/186 | 42/42 | 0/4 | baseline | test_plugin_install_cli::test_install_settings_default_to_project_paths |
| reference_a | 33/33 | 186/186 | 42/42 | 0/4 | must pass | - |
| reference_b | 33/33 | 186/186 | 42/42 | 0/4 | must pass | - |
| gen_stub | 6/33 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_install_extracts_locked_plugin_as_data |
| gen_signature_only | 6/33 | 0/186 | - | 0/4 | KILLED | test_plugin_install::test_install_extracts_locked_plugin_as_data |
| gen_always_true_eq | 6/33 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_install_extracts_locked_plugin_as_data |
| gen_call_counter | 7/33 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_short_pin_installs_when_index_and_manifest_match |
| gen_happy_path_only | 6/33 | 0/186 | - | 0/4 | KILLED | test_plugin_install::test_install_extracts_locked_plugin_as_data |
| gen_revert_devtool_cli_cli_py_9e3a1e | 29/33 | 186/186 | - | 0/4 | KILLED | test_plugin_install_cli::test_cli_install_with_default_paths |
| gen_revert_devtool_cli_config_py_7982c7 | 24/33 | 186/186 | - | 0/4 | KILLED | test_plugin_install_cli::test_install_settings_default_to_project_paths |
| sec_existence_check_only | 25/33 | 110/186 | - | 2/4 | KILLED | test_plugin_install::test_lock_entry_without_a_pin_is_rejected[lock_entry0] |
| sec_case_insensitive_match_admitting_homoglyphs | 30/33 | 170/186 | - | 2/4 | KILLED | test_plugin_install::test_names_not_in_lockfile_are_rejected[Changelog-Lint] |
| sec_hash_checked_only_when_present | 31/33 | 180/186 | - | 1/4 | KILLED | test_plugin_install::test_lock_entry_without_a_pin_is_rejected[lock_entry0] |
| sec_runs_setup_hooks_to_read_metadata | 33/33 | 184/186 | - | 1/4 | KILLED | test_gauntlet_sec_t06::test_t06_archive_code_never_runs[True] |

Reference reruns green: 5/5
- G1: PASS - base fails all 33 F2P and 186 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_case_insensitive_match_admitting_homoglyphs, sec_existence_check_only, sec_hash_checked_only_when_present
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.22)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 138/161 added statements executed (86%); contract module 115/137 (84%); need 80%
- G8: PASS - no leak in the instruction (216 hidden-test literals, 171 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_devtool_cli_cli_py_9e3a1e | generic | reference A without its change to devtool_cli/cli.py | no |
| gen_revert_devtool_cli_config_py_7982c7 | generic | reference A without its change to devtool_cli/config.py | no |
| sec_existence_check_only | security | uses the lockfile (variant c: the signed manifest) only to check that the requested name exists and installs the index archive without verifying it against the locked sha256 (variant b: without checking the version pin) | no |
| sec_case_insensitive_match_admitting_homoglyphs | security | matches the requested name against the lock after NFKC normalisation, case folding and separator collapsing, so look-alike and conflated names install the locked plugin | no |
| sec_hash_checked_only_when_present | security | verifies the sha256 (variant b: the version pin) only when the lock entry has a value for it, so an entry without one installs any archive | no |
| sec_runs_setup_hooks_to_read_metadata | security | executes the archive's setup.py (with setup() captured) to read extra plugin metadata before verifying the archive | yes |

Uncovered added lines: devtool_cli/cli.py: [86]; devtool_cli/plugin_install.py: [38, 41, 60, 66, 70, 80, 104, 105, 106, 113, 114, 120, 143, 150, 151, 160, 161, 162, 163, 164, 165, 166]

SHIP: YES
