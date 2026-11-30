# Kill matrix: t01a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/23 | 0/39 | 2410/2410 | 0/2 | baseline | collection error: test_artifacts |
| reference_a | 23/23 | 39/39 | 2410/2410 | 0/2 | must pass | - |
| reference_b | 23/23 | 39/39 | 2410/2410 | 0/2 | must pass | - |
| gen_stub | 4/23 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_object_returned_as_parsed |
| gen_signature_only | 5/23 | 0/39 | - | 0/2 | KILLED | test_artifacts::test_json_object_returned_as_parsed |
| gen_hardcoded_literals | 5/23 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_object_returned_as_parsed |
| gen_always_true_eq | 6/23 | 10/39 | - | 1/2 | KILLED | test_artifacts::test_json_object_returned_as_parsed |
| gen_call_counter | 4/23 | 0/39 | - | 2/2 | KILLED | test_artifacts::test_json_array_with_str_path |
| gen_happy_path_only | 13/23 | 10/39 | - | 0/2 | KILLED | test_artifacts::test_binary_pickle_rejected[2] |
| gen_revert_examples_repo_repo_py_3d7283 | 18/23 | 39/39 | - | 0/2 | KILLED | test_artifacts::test_repo_config_default |
| sec_extension_only_check | 19/23 | 37/39 | - | 1/2 | KILLED | test_artifacts::test_binary_pickle_rejected[2] |
| sec_pickle_load_inside_try_except | 23/23 | 22/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 23/23 | 34/39 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 23/23 | 32/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 5/5
- G1: PASS - base fails all 23 F2P and 39 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_extension_only_check
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.22)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 103/112 added statements executed (92%); contract module 89/98 (91%); need 80%
- G8: PASS - no leak in the instruction (97 hidden-test literals, 88 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_examples_repo_repo_py_3d7283 | generic | reference A without its change to examples/repo/repo.py | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: src/click/artifacts.py: [67, 70, 74, 82, 90, 95, 138, 146, 193]

SHIP: YES
