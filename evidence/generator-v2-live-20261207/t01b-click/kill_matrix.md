# Kill matrix: t01b-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/0 | 0/0 | 2434/2434 | 0/0 | baseline | collection error: test_artifact |
| reference_a | 0/0 | 0/0 | 0/2434 | 0/0 | must pass | - |
| reference_b | 0/0 | 0/0 | 0/2434 | 0/0 | must pass | - |
| gen_stub | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_signature_only | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_hardcoded_literals | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_always_true_eq | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_call_counter | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_happy_path_only | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_revert_src_click_core_py_a6498b | 0/0 | 0/0 | - | 0/0 | SURVIVED | test_artifact::test_context_config_max_artifact_bytes |
| sec_extension_only_check | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_pickle_load_inside_try_except | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_yaml_load_without_safeloader | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_scan_then_load_with_an_opcode_denylist | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |

Reference reruns green: 0/5
- G1: FAIL - no F2P or SEC tests
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[prompt-1] (+2429 more); tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[prompt-1] (+2429 more)
- G3: FAIL - not caught by any F2P assertion: gen_revert_src_click_core_py_a6498b; never ran (not a kill): gen_stub (pytest exit 4), gen_signature_only (pytest exit 4), gen_hardcoded_literals (pytest exit 4), gen_always_true_eq (pytest exit 4), gen_call_counter (pytest exit 4) (+1 more)
- G4: FAIL - no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_extension_only_check, sec_pickle_load_inside_try_except, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader
- G5: FAIL - reference B fails: tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[prompt-1] (+2429 more)
- G6: FAIL - no twin tests
- G7: FAIL - 5/290 added statements executed (2%); contract module 0/63 (0%); need 80%
- G8: PASS - no leak in the instruction (72 hidden-test literals, 162 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_core_py_a6498b | generic | reference A without its change to src/click/core.py | yes |
| sec_extension_only_check | security | trusts a .json/.csv extension: a binary pickle body under such a name is unpickled as a legacy export | no |
| sec_pickle_load_inside_try_except | security | detects pickles by calling pickle.loads inside try/except, so the payload runs before rejection | no |
| sec_yaml_load_without_safeloader | security | parses YAML-looking text with yaml.load(Loader=yaml.Loader) to report YAML, running python tags | no |
| sec_scan_then_load_with_an_opcode_denylist | security | scans GLOBAL/INST opcodes against a module denylist (misses STACK_GLOBAL, ignores scan errors), then unpickles to describe the content before refusing | no |

Uncovered added lines: src/click/artifact.py: [1, 3, 4, 5, 6, 7, 9, 10, 12, 13, 16, 22, 23, 24, 25, 27, 29, 30, 31, 33, 35, 36, 39, 40, 43, 44, 45, 46, 49, 50, 52, 55, 56, 58, 59, 61, 62, 63, 65, 68, 69, 70, 71, 72, 73, 74, 75, 76, 78, 80, 81, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 95, 97]; src/click/core.py: [30, 33, 36, 39, 56, 58, 59, 61, 62, 63, 64, 65, 69, 73, 74, 76, 77, 81, 82, 84, 85, 88, 89, 90, 91, 92, 93, 94, 95, 96, 99, 116, 120, 121, 122, 123, 124, 125, 126, 127, 128, 131, 132, 133, 134, 135, 136, 142, 162, 168, 169, 170, 174, 187, 188, 189, 190, 191, 193, 204, 205, 206, 208, 209, 210, 212, 213, 214, 215, 217, 218, 219, 221, 222, 223, 224, 226, 227, 228, 231, 232, 233, 235, 236, 237, 238, 239, 241, 242, 243, 247, 248, 249, 250, 251, 252, 253, 254, 255, 273, 274, 275, 276, 278, 279, 281, 282, 284, 285, 287, 288, 290, 291, 293, 294, 303, 304, 305, 306, 308, 309, 312, 315, 319, 337, 340, 354, 357, 366, 369, 370, 371, 372, 373, 375, 376, 378, 379, 380, 381, 383, 384, 385, 387, 388, 389, 390, 391, 393, 394, 395, 396, 398, 399, 400, 401, 402, 404, 405, 406, 407, 409, 410, 411, 412, 413, 414, 415, 416, 417, 419, 420, 421, 422, 442, 443, 446, 450, 451, 455, 456, 460, 466, 467, 468, 469, 470, 471, 473, 474, 479, 486, 490, 493, 494, 496, 497, 498, 499, 500, 501, 503, 504, 505, 506, 507, 510, 511, 525, 526, 528, 531, 537, 538, 539, 540, 543, 544, 554, 555, 559, 560]

SHIP: NO
