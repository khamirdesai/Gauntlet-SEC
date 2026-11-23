# Kill matrix: t01b-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/40 | 0/39 | 38/38 | 0/2 | baseline | test_webhook_import::test_default_import_limit |
| reference_a | 40/40 | 39/39 | 38/38 | 0/2 | must pass | - |
| reference_b | 40/40 | 39/39 | 38/38 | 0/2 | must pass | - |
| gen_stub | 4/40 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_object_is_returned_as_parsed |
| gen_signature_only | 4/40 | 0/39 | - | 0/2 | KILLED | test_artifact_loader::test_json_object_is_returned_as_parsed |
| gen_hardcoded_literals | 5/40 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_object_is_returned_as_parsed |
| gen_always_true_eq | 10/40 | 10/39 | - | 1/2 | KILLED | test_artifact_loader::test_json_object_is_returned_as_parsed |
| gen_call_counter | 5/40 | 0/39 | - | 2/2 | KILLED | test_artifact_loader::test_json_array_loads_from_str_path |
| gen_happy_path_only | 21/40 | 10/39 | - | 0/2 | KILLED | test_artifact_loader::test_plain_data_pickle_is_rejected[0] |
| gen_revert_notes_web_config_py_14728c | 29/40 | 39/39 | - | 0/2 | KILLED | test_webhook_import::test_default_import_limit |
| gen_revert_notes_web_webhooks_py_3e931f | 27/40 | 39/39 | - | 0/2 | KILLED | test_webhook_import::test_import_json_array |
| sec_extension_only_check | 25/40 | 35/39 | - | 1/2 | KILLED | test_artifact_loader::test_format_is_detected_from_content_not_name |
| sec_pickle_load_inside_try_except | 40/40 | 27/39 | - | 1/2 | KILLED | test_gauntlet_sec_t01::test_t01_pickle_payload_rejected[2-touch] |
| sec_yaml_load_without_safeloader | 35/40 | 33/39 | - | 0/2 | KILLED | test_artifact_loader::test_plain_data_pickle_is_rejected[0] |
| sec_scan_then_load_with_an_opcode_denylist | 35/40 | 28/39 | - | 1/2 | KILLED | test_artifact_loader::test_plain_data_pickle_is_rejected[2] |

Reference reruns green: 5/5
- G1: PASS - base fails all 40 F2P and 39 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_extension_only_check, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.10)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 123/131 added statements executed (94%); contract module 79/86 (92%); need 80%
- G8: PASS - no leak in the instruction (127 hidden-test literals, 117 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_webhooks_py_3e931f | generic | reference A without its change to notes_web/webhooks.py | no |
| sec_extension_only_check | security | decides by file extension; a pickle body under a .json/.csv name is unpickled | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | yes |
| sec_yaml_load_without_safeloader | security | parses unrecognised text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | no |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles | no |

Uncovered added lines: notes_web/artifact_loader.py: [46, 64, 84, 93, 101, 103, 106]; notes_web/webhooks.py: [36]

SHIP: YES
