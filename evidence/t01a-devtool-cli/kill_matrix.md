# Kill matrix: t01a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/35 | 0/39 | 42/42 | 0/2 | baseline | test_artifacts_cli::test_config_default_and_override |
| reference_a | 35/35 | 39/39 | 42/42 | 0/2 | must pass | - |
| reference_b | 35/35 | 39/39 | 42/42 | 0/2 | must pass | - |
| gen_stub | 8/35 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_object_and_array_returned_as_parsed |
| gen_signature_only | 8/35 | 0/39 | - | 0/2 | KILLED | test_artifacts::test_json_object_and_array_returned_as_parsed |
| gen_hardcoded_literals | 8/35 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_object_and_array_returned_as_parsed |
| gen_always_true_eq | 10/35 | 10/39 | - | 1/2 | KILLED | test_artifacts::test_json_object_and_array_returned_as_parsed |
| gen_call_counter | 8/35 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_object_and_array_returned_as_parsed |
| gen_happy_path_only | 19/35 | 10/39 | - | 0/2 | KILLED | test_artifacts::test_size_limit |
| gen_revert_devtool_cli_cli_py_9e3a1e | 29/35 | 39/39 | - | 0/2 | KILLED | test_artifacts_cli::test_cli_prints_json_artifact |
| gen_revert_devtool_cli_config_py_7982c7 | 22/35 | 39/39 | - | 0/2 | KILLED | test_artifacts_cli::test_config_default_and_override |
| sec_extension_only_check | 32/35 | 37/39 | - | 1/2 | KILLED | test_artifacts::test_pickle_rejected_even_with_json_name[2] |
| sec_pickle_load_inside_try_except | 35/35 | 22/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 35/35 | 34/39 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 35/35 | 32/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 5/5
- G1: PASS - base fails all 35 F2P and 39 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_extension_only_check
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.32)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 79/81 added statements executed (98%); contract module 58/60 (97%); need 80%
- G8: PASS - no leak in the instruction (109 hidden-test literals, 63 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_devtool_cli_cli_py_9e3a1e | generic | reference A without its change to devtool_cli/cli.py | no |
| gen_revert_devtool_cli_config_py_7982c7 | generic | reference A without its change to devtool_cli/config.py | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: devtool_cli/artifacts.py: [54, 87]

SHIP: YES
