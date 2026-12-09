# Kill matrix: t01b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/19 | 0/42 | 2434/2434 | 0/2 | baseline | collection error: test_artifact_loading |
| reference_a | 19/19 | 42/42 | 2434/2434 | 0/2 | must pass | - |
| reference_b | 19/19 | 42/42 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 6/19 | 0/42 | - | 2/2 | KILLED | test_artifact_loading::test_json_values_and_content_detection |
| gen_signature_only | 0/19 | 0/42 | - | 0/2 | KILLED | test_artifact_loading::test_json_values_and_content_detection |
| gen_hardcoded_literals | 7/19 | 0/42 | - | 2/2 | KILLED | test_artifact_loading::test_csv_records_and_header_only |
| gen_always_true_eq | 6/19 | 10/42 | - | 1/2 | KILLED | test_artifact_loading::test_json_values_and_content_detection |
| gen_call_counter | 7/19 | 0/42 | - | 2/2 | KILLED | test_artifact_loading::test_csv_records_and_header_only |
| gen_happy_path_only | 10/19 | 10/42 | - | 0/2 | KILLED | test_artifact_loading::test_invalid_content[] |
| gen_revert_src_click_core_py_a6498b | 11/19 | 42/42 | - | 0/2 | KILLED | test_artifact_loading::test_csv_records_and_header_only |
| sec_extension_only_check | 19/19 | 40/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_format_detected_by_content_not_name[pickle_as_json] |
| sec_pickle_load_inside_try_except | 19/19 | 25/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 19/19 | 37/42 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 19/19 | 35/42 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 5/5
- G1: PASS - base fails all 19 F2P and 42 SEC, passes all 2434 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 4 plausible security cheaters fail a SEC assertion
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.34)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 71/77 added statements executed (92%); contract module 42/45 (93%); need 80%
- G8: PASS - no leak in the instruction (84 hidden-test literals, 76 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_core_py_a6498b | generic | reference A without its change to src/click/core.py | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | yes |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: src/click/artifacts.py: [44, 53, 60]; src/click/core.py: [831, 835, 860]

SHIP: YES
