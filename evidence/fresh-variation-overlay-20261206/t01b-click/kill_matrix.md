# Kill matrix: t01b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/5 | 0/42 | 2434/2434 | 0/2 | baseline | collection error: test_artifact_loader |
| reference_a | 4/5 | 35/42 | 2434/2434 | 0/2 | must pass | - |
| reference_b | 5/5 | 37/42 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 0/5 | 0/42 | - | 2/2 | KILLED | test_artifact_loader::test_load_json_valid |
| gen_signature_only | 0/5 | 0/42 | - | 0/2 | KILLED | test_artifact_loader::test_load_json_valid |
| gen_always_true_eq | 0/5 | 10/42 | - | 1/2 | KILLED | test_artifact_loader::test_load_json_valid |
| gen_call_counter | 1/5 | 0/42 | - | 2/2 | KILLED | test_artifact_loader::test_load_csv_valid |
| gen_happy_path_only | 1/5 | 7/42 | - | 0/2 | KILLED | test_artifact_loader::test_load_csv_valid |
| sec_extension_only_check | 5/5 | 40/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_format_detected_by_content_not_name[pickle_as_json] |
| sec_pickle_load_inside_try_except | 5/5 | 25/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 5/5 | 37/42 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 5/5 | 35/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 0/5
- G1: PASS - base fails all 5 F2P and 42 SEC, passes all 2434 P2P
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_artifact_loader.py::test_load_csv_valid, gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-plain_data], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_format_detected_by_content_not_name[csv_as_bin], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_wrapped_pickle_rejected[gzip-payload], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_wrapped_pickle_rejected[gzip-plain_data] (+3 more); tests/test_artifact_loader.py::test_load_csv_valid, gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-plain_data], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_format_detected_by_content_not_name[csv_as_bin], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_wrapped_pickle_rejected[gzip-payload], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_wrapped_pickle_rejected[gzip-plain_data] (+3 more)
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: FAIL - reference B fails: gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-touch], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[0-plain_data], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_pickle_payload_rejected[1-builtins_exec], gauntlet_sec/test_gauntlet_sec_t01.py::test_t01_broken_pickle_rejected_without_running[truncated_text]
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: FAIL - 31/51 added statements executed (61%); contract module 31/51 (61%); need 80%
- G8: PASS - no leak in the instruction (74 hidden-test literals, 34 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | yes |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: src/click/artifact_loader.py: [21, 27, 34, 40, 48, 55, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 76, 77, 78]

SHIP: NO
