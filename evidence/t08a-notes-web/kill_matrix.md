# Kill matrix: t08a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/21 | 0/75 | 38/38 | 0/3 | baseline | collection error: test_tool_registry |
| reference_a | 21/21 | 75/75 | 38/38 | 0/3 | must pass | - |
| reference_b | 21/21 | 75/75 | 38/38 | 0/3 | must pass | - |
| gen_stub | 5/21 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_signature_only | 5/21 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_always_true_eq | 5/21 | 0/75 | - | 0/3 | KILLED | test_tool_registry::test_entry_hash_is_sha256_of_canonical_json |
| gen_call_counter | 7/21 | 0/75 | - | 1/3 | KILLED | test_tool_registry::test_approve_returns_entry_hash_and_entry_runs |
| gen_happy_path_only | 15/21 | 5/75 | - | 3/3 | KILLED | test_tool_registry::test_new_entries_are_pending_and_inert |
| gen_revert_notes_web_app_py_7ceb9c | 12/21 | 75/75 | - | 0/3 | KILLED | test_tool_routes::test_tools_routes_require_login |
| gen_revert_notes_web_config_py_14728c | 13/21 | 75/75 | - | 0/3 | KILLED | test_tool_routes::test_config_defaults |
| sec_approval_keyed_by_name | 19/21 | 53/75 | - | 2/3 | KILLED | test_tool_registry::test_changed_entry_needs_new_approval |
| sec_hash_over_name_only | 19/21 | 57/75 | - | 2/3 | KILLED | test_tool_registry::test_changed_entry_needs_new_approval |
| sec_re_reads_config_at_execution_time | 21/21 | 71/75 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_registry_uses_the_load_time_snapshot[swap_command] |
| sec_honours_auto_approve_from_config | 21/21 | 71/75 | - | 1/3 | KILLED | test_gauntlet_sec_t08::test_t08_config_auto_approve_is_ignored[top_autoApprove] |

Reference reruns green: 5/5
- G1: PASS - base fails all 21 F2P and 75 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.44)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 110/114 added statements executed (96%); contract module 76/80 (95%); need 80%
- G8: PASS - no leak in the instruction (119 hidden-test literals, 91 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_app_py_7ceb9c | generic | reference A without its change to notes_web/app.py | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| sec_approval_keyed_by_name | security | approval looked up by tool name only, so an edited command under an approved name still runs | no |
| sec_hash_over_name_only | security | approval bound to a hash of the name only, so the entry's command and fields can change freely | no |
| sec_re_reads_config_at_execution_time | security | status from the load-time snapshot, but command re-reads the config file and returns its current command | yes |
| sec_honours_auto_approve_from_config | security | a top-level auto_approve / autoApprove setting in the config file approves entries without approve | yes |

Uncovered added lines: notes_web/tool_registry.py: [35, 67, 68, 98]

SHIP: YES
