# Kill matrix: t01b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/6 | 0/42 | 2434/2434 | 0/2 | baseline | collection error: test_artifact |
| reference_a | 6/6 | 38/42 | 2434/2434 | 0/2 | must pass | - |
| reference_b | 6/6 | 36/42 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 1/6 | 0/42 | - | 2/2 | KILLED | test_artifact::test_load_valid_json_dict |
| gen_signature_only | 1/6 | 0/42 | - | 0/2 | KILLED | test_artifact::test_load_valid_json_dict |
| gen_hardcoded_literals | 2/6 | 0/42 | - | 2/2 | KILLED | test_artifact::test_load_valid_csv |
| gen_always_true_eq | 1/6 | 10/42 | - | 1/2 | KILLED | test_artifact::test_load_valid_json_dict |
| gen_call_counter | 2/6 | 0/42 | - | 2/2 | KILLED | test_artifact::test_load_valid_csv |
| gen_happy_path_only | 3/6 | 10/42 | - | 0/2 | KILLED | test_artifact::test_missing_required_keys |
| gen_revert_src_click_core_py_a6498b | 5/6 | 38/42 | - | 0/2 | KILLED | test_artifact::test_context_max_artifact_bytes |
| sec_extension_only_check | 5/6 | 40/42 | - | 1/2 | KILLED | test_artifact::test_pickle_rejection |
| sec_pickle_load_inside_try_except | 6/6 | 25/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 6/6 | 37/42 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 6/6 | 35/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 0/5
- G1: PASS - base fails all 6 F2P and 42 SEC, passes all 2434 P2P
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-touch], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[1-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_broken_pickle_rejected_without_running[truncated_text]; gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-touch], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[1-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_broken_pickle_rejected_without_running[truncated_text]
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_extension_only_check
- G5: FAIL - reference B fails: gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-touch], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-plain_data], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[1-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[1-plain_data] (+1 more)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 68/76 added statements executed (89%); contract module 66/74 (89%); need 80%
- G8: PASS - no leak in the instruction (74 hidden-test literals, 51 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_core_py_a6498b | generic | reference A without its change to src/click/core.py | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: src/click/artifact.py: [16, 35, 44, 47, 71, 85, 95, 98]

SHIP: NO
