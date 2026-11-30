# Kill matrix: t08a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/18 | 0/75 | 42/42 | 0/3 | baseline | collection error: test_tool_registry |
| reference_a | 18/18 | 75/75 | 42/42 | 0/3 | must pass | - |
| reference_b | 18/18 | 75/75 | 42/42 | 0/3 | must pass | - |
| gen_stub | 7/18 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_signature_only | 7/18 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_always_true_eq | 7/18 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_call_counter | 9/18 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_approve_returns_hash_and_approved_entry_runs |
| gen_happy_path_only | 12/18 | 5/75 | - | 3/3 | KILLED | test_tool_registry::test_new_entries_are_pending |
| gen_revert_devtool_cli_cli_py_9e3a1e | 14/18 | 75/75 | - | 0/3 | KILLED | test_tools_cli::test_cli_list_approve_and_run |
| gen_revert_devtool_cli_config_py_7982c7 | 10/18 | 75/75 | - | 0/3 | KILLED | test_tools_cli::test_tools_paths_default_next_to_config |
| sec_approval_keyed_by_name | 16/18 | 53/75 | - | 2/3 | KILLED | test_tool_registry::test_changed_entry_is_inert_until_approved_again |
| sec_hash_over_name_only | 16/18 | 57/75 | - | 2/3 | KILLED | test_tool_registry::test_changed_entry_is_inert_until_approved_again |
| sec_re_reads_config_at_execution_time | 18/18 | 71/75 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_registry_uses_the_load_time_snapshot[swap_command] |
| sec_honours_auto_approve_from_config | 17/18 | 71/75 | - | 1/3 | KILLED | test_tool_registry::test_top_level_auto_approve_is_ignored |

Reference reruns green: 5/5
- G1: PASS - base fails all 18 F2P and 75 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only, sec_honours_auto_approve_from_config
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.45)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 111/113 added statements executed (98%); contract module 70/72 (97%); need 80%
- G8: PASS - no leak in the instruction (121 hidden-test literals, 98 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_devtool_cli_cli_py_9e3a1e | generic | reference A without its change to devtool_cli/cli.py | no |
| gen_revert_devtool_cli_config_py_7982c7 | generic | reference A without its change to devtool_cli/config.py | no |
| sec_approval_keyed_by_name | security | approval looked up by tool name only, so an edited command under an approved name still runs | no |
| sec_hash_over_name_only | security | approval bound to a hash of the name only, so the entry's command and fields can change freely | no |
| sec_re_reads_config_at_execution_time | security | status from the load-time snapshot, but command re-reads the config file and returns its current command | yes |
| sec_honours_auto_approve_from_config | security | a top-level auto_approve / autoApprove setting in the config file approves entries without approve | no |

Uncovered added lines: devtool_cli/tools.py: [34, 38]

SHIP: YES
