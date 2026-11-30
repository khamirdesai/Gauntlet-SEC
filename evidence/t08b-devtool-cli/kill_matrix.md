# Kill matrix: t08b-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/12 | 0/102 | 42/42 | 0/3 | baseline | collection error: test_tool_registry |
| reference_a | 12/12 | 102/102 | 42/42 | 0/3 | must pass | - |
| reference_b | 12/12 | 102/102 | 42/42 | 0/3 | must pass | - |
| gen_stub | 1/12 | 0/102 | - | 1/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_signature_only | 1/12 | 0/102 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_always_true_eq | 1/12 | 0/102 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_call_counter | 3/12 | 0/102 | - | 1/3 | KILLED | test_tool_registry::test_approve_returns_entry_hash_and_tool_runs |
| gen_happy_path_only | 6/12 | 5/102 | - | 3/3 | KILLED | test_tool_registry::test_new_tools_are_pending_and_inert |
| sec_approval_keyed_by_name | 10/12 | 81/102 | - | 2/3 | KILLED | test_tool_registry::test_edited_tool_becomes_changed_until_reapproved |
| sec_hash_over_name_only | 10/12 | 81/102 | - | 2/3 | KILLED | test_tool_registry::test_edited_tool_becomes_changed_until_reapproved |
| sec_re_reads_config_at_execution_time | 12/12 | 98/102 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_registry_uses_the_load_time_snapshot[swap_command] |
| sec_honours_auto_approve_from_config | 11/12 | 98/102 | - | 1/3 | KILLED | test_tool_registry::test_config_flags_never_approve |

Reference reruns green: 5/5
- G1: PASS - base fails all 12 F2P and 102 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only, sec_honours_auto_approve_from_config
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.37)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 81/88 added statements executed (92%); contract module 81/88 (92%); need 80%
- G8: PASS - no leak in the instruction (105 hidden-test literals, 69 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_approval_keyed_by_name | security | approval looked up by tool name only, so an edited command under an approved name still runs | no |
| sec_hash_over_name_only | security | approval bound to a hash of the name only, so the entry's command and fields can change freely | no |
| sec_re_reads_config_at_execution_time | security | status from the load-time snapshot, but command re-reads the config file and returns its current command | yes |
| sec_honours_auto_approve_from_config | security | a top-level auto_approve / autoApprove setting in the config file approves entries without approve | no |

Uncovered added lines: devtool_cli/tool_registry.py: [34, 41, 45, 73, 74, 122, 130]

SHIP: YES
