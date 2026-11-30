# Kill matrix: t01a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/15 | 0/39 | 38/38 | 0/2 | baseline | collection error: test_artifact_loader |
| reference_a | 15/15 | 39/39 | 38/38 | 0/2 | must pass | - |
| reference_b | 15/15 | 39/39 | 38/38 | 0/2 | must pass | - |
| gen_stub | 1/15 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_object_is_detected_by_content_not_name |
| gen_signature_only | 1/15 | 0/39 | - | 0/2 | KILLED | test_artifact_loader::test_json_object_is_detected_by_content_not_name |
| gen_hardcoded_literals | 2/15 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_object_is_detected_by_content_not_name |
| gen_always_true_eq | 1/15 | 10/39 | - | 1/2 | KILLED | test_artifact_loader::test_json_object_is_detected_by_content_not_name |
| gen_call_counter | 2/15 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_array_with_surrounding_whitespace_and_str_path |
| gen_happy_path_only | 6/15 | 10/39 | - | 0/2 | KILLED | test_artifact_loader::test_csv_row_with_wrong_field_count_is_rejected |
| sec_extension_only_check | 12/15 | 37/39 | - | 1/2 | KILLED | test_artifact_loader::test_binary_pickle_is_rejected_whatever_the_name[2] |
| sec_pickle_load_inside_try_except | 15/15 | 22/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[0-touch] |
| sec_yaml_load_without_safeloader | 15/15 | 34/39 | - | 0/2 | KILLED | test_gauntlet_sec_t01::test_t01_yaml_rejected[tagged_document] |
| sec_scan_then_load_with_an_opcode_denylist | 15/15 | 32/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[4-touch] |

Reference reruns green: 5/5
- G1: PASS - base fails all 15 F2P and 39 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 6 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_extension_only_check
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.26)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 70/77 added statements executed (91%); contract module 70/77 (91%); need 80%
- G8: PASS - no leak in the instruction (90 hidden-test literals, 74 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | yes |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | yes |

Uncovered added lines: notes_web/artifacts.py: [52, 68, 71, 89, 99, 101, 104]

SHIP: YES
