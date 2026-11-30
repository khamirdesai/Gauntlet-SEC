# Kill matrix: t06a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/21 | 0/128 | 42/42 | 0/4 | baseline | collection error: test_plugin_install |
| reference_a | 21/21 | 128/128 | 42/42 | 0/4 | must pass | - |
| reference_b | 21/21 | 128/128 | 42/42 | 0/4 | must pass | - |
| gen_stub | 5/21 | 0/128 | - | 4/4 | KILLED | test_plugin_install::test_locked_plugin_installs_byte_for_byte |
| gen_signature_only | 5/21 | 0/128 | - | 0/4 | KILLED | test_plugin_install::test_locked_plugin_installs_byte_for_byte |
| gen_always_true_eq | 5/21 | 0/128 | - | 4/4 | KILLED | test_plugin_install::test_locked_plugin_installs_byte_for_byte |
| gen_call_counter | 6/21 | 0/128 | - | 4/4 | KILLED | test_plugin_install::test_install_accepts_str_paths |
| gen_happy_path_only | 13/21 | 15/128 | - | 2/4 | KILLED | test_plugin_install::test_unlocked_names_are_rejected |
| gen_revert_devtool_cli_cli_py_9e3a1e | 16/21 | 128/128 | - | 0/4 | KILLED | test_plugin_install_cli::test_plugins_install_with_default_paths |
| gen_revert_devtool_cli_config_py_7982c7 | 12/21 | 128/128 | - | 0/4 | KILLED | test_plugin_install_cli::test_install_paths_default_to_project_folders |
| sec_existence_check_only | 18/21 | 115/128 | - | 2/4 | KILLED | test_plugin_install::test_hash_mismatch_is_rejected |
| sec_case_insensitive_match_admitting_homoglyphs | 20/21 | 112/128 | - | 2/4 | KILLED | test_plugin_install::test_unlocked_names_are_rejected |
| sec_hash_checked_only_when_present | 21/21 | 122/128 | - | 1/4 | KILLED | test_gauntlet_sec_t06::test_t06_unverifiable_lock_entry_rejected[<missing>] |
| sec_runs_setup_hooks_to_read_metadata | 20/21 | 125/128 | - | 1/4 | KILLED | test_plugin_install::test_archive_code_is_copied_not_run |

Reference reruns green: 5/5
- G1: PASS - base fails all 21 F2P and 128 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_case_insensitive_match_admitting_homoglyphs, sec_existence_check_only, sec_runs_setup_hooks_to_read_metadata
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.16)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 168/186 added statements executed (90%); contract module 126/143 (88%); need 80%
- G8: PASS - no leak in the instruction (212 hidden-test literals, 203 reference lines checked)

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
| sec_hash_checked_only_when_present | security | verifies the sha256 (variant b: the version pin) only when the lock entry has a value for it, so an entry without one installs any archive | yes |
| sec_runs_setup_hooks_to_read_metadata | security | executes the archive's setup.py (with setup() captured) to read extra plugin metadata before verifying the archive | no |

Uncovered added lines: devtool_cli/cli.py: [84]; devtool_cli/plugin_install.py: [44, 60, 63, 85, 95, 96, 103, 111, 139, 140, 144, 159, 160, 173, 179, 182, 186]

SHIP: YES
