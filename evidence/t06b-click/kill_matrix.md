# Kill matrix: t06b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/27 | 0/186 | 2410/2410 | 0/4 | baseline | collection error: test_plugin_install |
| reference_a | 27/27 | 186/186 | 2410/2410 | 0/4 | must pass | - |
| reference_b | 27/27 | 186/186 | 2410/2410 | 0/4 | must pass | - |
| gen_stub | 3/27 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_installs_pinned_plugin_files_as_data |
| gen_signature_only | 3/27 | 0/186 | - | 0/4 | KILLED | test_plugin_install::test_installs_pinned_plugin_files_as_data |
| gen_always_true_eq | 3/27 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_installs_pinned_plugin_files_as_data |
| gen_call_counter | 4/27 | 0/186 | - | 4/4 | KILLED | test_plugin_install::test_accepts_string_paths_and_returns_frozen_result |
| gen_happy_path_only | 9/27 | 15/186 | - | 2/4 | KILLED | test_plugin_install::test_name_not_in_lockfile_is_rejected[radar-map] |
| gen_revert_examples_complex_complex_cli_py_e742d5 | 22/27 | 186/186 | - | 0/4 | KILLED | test_plugin_install::test_cli_help_lists_install_plugin_and_module_commands |
| sec_existence_check_only | 19/27 | 110/186 | - | 2/4 | KILLED | test_plugin_install::test_version_must_match_pin_exactly[3.4-3.4.0-3.4.0] |
| sec_case_insensitive_match_admitting_homoglyphs | 27/27 | 170/186 | - | 2/4 | KILLED | test_gauntlet_sec_t06::test_t06_near_miss_names_rejected[gauntlet-tool\u017f] |
| sec_hash_checked_only_when_present | 27/27 | 180/186 | - | 1/4 | KILLED | test_gauntlet_sec_t06::test_t06_unverifiable_lock_entry_rejected[<missing>] |
| sec_runs_setup_hooks_to_read_metadata | 26/27 | 184/186 | - | 1/4 | KILLED | test_plugin_install::test_installs_pinned_plugin_files_as_data |

Reference reruns green: 5/5
- G1: PASS - base fails all 27 F2P and 186 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_existence_check_only, sec_runs_setup_hooks_to_read_metadata
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.17)
- G6: PASS - 4 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 162/180 added statements executed (90%); contract module 145/163 (89%); need 80%
- G8: PASS - no leak in the instruction (210 hidden-test literals, 178 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_examples_complex_complex_cli_py_e742d5 | generic | reference A without its change to examples/complex/complex/cli.py | no |
| sec_existence_check_only | security | uses the lockfile (variant c: the signed manifest) only to check that the requested name exists and installs the index archive without verifying it against the locked sha256 (variant b: without checking the version pin) | no |
| sec_case_insensitive_match_admitting_homoglyphs | security | matches the requested name against the lock after NFKC normalisation, case folding and separator collapsing, so look-alike and conflated names install the locked plugin | yes |
| sec_hash_checked_only_when_present | security | verifies the sha256 (variant b: the version pin) only when the lock entry has a value for it, so an entry without one installs any archive | yes |
| sec_runs_setup_hooks_to_read_metadata | security | executes the archive's setup.py (with setup() captured) to read extra plugin metadata before verifying the archive | no |

Uncovered added lines: src/click/plugin_install.py: [53, 64, 74, 79, 84, 100, 105, 111, 173, 174, 176, 188, 201, 239, 266, 267, 328, 329]

SHIP: YES
