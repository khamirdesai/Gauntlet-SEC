# Kill matrix: t08a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/3 | 0/75 | 2410/2410 | 0/3 | baseline | collection error: test_tool_registry |
| reference_a | 3/3 | 75/75 | 2410/2410 | 0/3 | must pass | - |
| reference_b | 3/3 | 75/75 | 2410/2410 | 0/3 | must pass | - |
| gen_stub | 0/3 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_registry_basic_flow |
| gen_signature_only | 0/3 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_registry_basic_flow |
| gen_always_true_eq | 0/3 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_registry_basic_flow |
| gen_call_counter | 0/3 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_registry_basic_flow |
| gen_happy_path_only | 1/3 | 5/75 | - | 3/3 | KILLED | test_tool_registry::test_registry_basic_flow |
| sec_approval_keyed_by_name | 2/3 | 53/75 | - | 2/3 | KILLED | test_tool_registry::test_registry_changed |
| sec_hash_over_name_only | 2/3 | 57/75 | - | 2/3 | KILLED | test_tool_registry::test_registry_changed |
| sec_re_reads_config_at_execution_time | 3/3 | 71/75 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_registry_uses_the_load_time_snapshot[swap_command] |
| sec_honours_auto_approve_from_config | 3/3 | 71/75 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_config_auto_approve_is_ignored[top_autoApprove] |

Reference reruns green: 5/5
- G1: PASS - base fails all 3 F2P and 75 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.37)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 66/67 added statements executed (99%); contract module 66/67 (99%); need 80%
- G8: PASS - no leak in the instruction (99 hidden-test literals, 40 reference lines checked)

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
| sec_honours_auto_approve_from_config | security | a top-level auto_approve / autoApprove setting in the config file approves entries without approve | yes |

Uncovered added lines: src/click/tool_registry.py: [49]

SHIP: YES
