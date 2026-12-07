# Kill matrix: t05c-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/0 | 0/0 | 2434/2434 | 0/0 | baseline | collection error: test_audit |
| reference_a | 0/0 | 0/0 | 0/2434 | 0/0 | must pass | - |
| gen_stub | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_signature_only | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_hardcoded_literals | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_always_true_eq | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_call_counter | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_happy_path_only | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| gen_revert_src_click_core_py_a6498b | 0/0 | 0/0 | - | 0/0 | SURVIVED | test_audit::test_audit_context_integration |
| sec_redacts_only_exact_test_literals | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_redacts_message_but_not_exception_trace | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_masks_sk_only | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |
| sec_redacts_after_sending_to_sink | 0/0 | 0/0 | - | 0/0 | HARNESS ERROR | - |

Reference reruns green: 0/5
- G1: FAIL - no F2P or SEC tests
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[prompt-1] (+2429 more); tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[prompt-1] (+2429 more)
- G3: FAIL - not caught by any F2P assertion: gen_revert_src_click_core_py_a6498b; never ran (not a kill): gen_stub (pytest exit 4), gen_signature_only (pytest exit 4), gen_hardcoded_literals (pytest exit 4), gen_always_true_eq (pytest exit 4), gen_call_counter (pytest exit 4) (+1 more)
- G4: FAIL - no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals
- G5: FAIL - no reference B
- G6: FAIL - no twin tests
- G7: FAIL - 7/385 added statements executed (2%); contract module 0/68 (0%); need 80%
- G8: PASS - no leak in the instruction (78 hidden-test literals, 132 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_core_py_a6498b | generic | reference A without its change to src/click/core.py | yes |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | no |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | no |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | no |

Uncovered added lines: src/click/audit.py: [1, 3, 4, 6, 8, 10, 13, 14, 17, 18, 19, 20, 21, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 42, 50, 51, 53, 54, 55, 56, 58, 59, 60, 61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 73, 74, 75, 77, 79, 80, 81, 82, 84, 85, 86, 88, 91, 92, 93, 94, 95, 96, 97]; src/click/core.py: [30, 34, 36, 41, 44, 60, 61, 62, 66, 70, 71, 72, 73, 74, 78, 79, 80, 81, 82, 85, 86, 87, 88, 89, 90, 91, 94, 97, 98, 108, 112, 113, 114, 115, 116, 117, 118, 119, 122, 123, 124, 125, 126, 133, 153, 157, 158, 159, 163, 172, 176, 178, 179, 180, 181, 182, 183, 185, 186, 188, 196, 197, 198, 199, 201, 202, 204, 205, 206, 207, 208, 209, 210, 211, 212, 217, 225, 235, 239, 241, 243, 246, 247, 249, 250, 251, 258, 261, 262, 263, 266, 267, 268, 269, 271, 272, 276, 277, 278, 279, 280, 281, 282, 283, 284, 302, 303, 304, 305, 307, 308, 309, 310, 312, 313, 314, 315, 316, 317, 318, 320, 321, 322, 323, 325, 326, 328, 329, 331, 332, 334, 335, 337, 338, 357, 358, 359, 360, 362, 363, 364, 365, 368, 371, 373, 395, 399, 402, 410, 411, 430, 443, 446, 447, 450, 451, 452, 453, 455, 476, 477, 478, 479, 480, 489, 490, 491, 492, 496, 497, 498, 499, 505, 512, 518, 520, 535, 537, 546, 548, 550, 551, 570, 571, 579, 580, 581, 585, 586, 589, 590, 594, 595, 603, 606, 609, 610, 615, 617, 623, 626, 627, 628, 631, 632, 633, 638, 639, 642, 643, 644, 645, 647, 648, 649, 650, 652, 653, 654, 655, 662, 665, 666, 667, 668, 669, 671, 672, 673, 674, 676, 677, 680, 681, 682, 683, 684, 685, 687, 688, 689, 690, 692, 693, 694, 697, 698, 702, 703, 704, 706, 707, 709, 710, 711, 712, 713, 714, 716, 717, 718, 719, 720, 723, 724, 726, 740, 741, 743, 746, 752, 753, 756, 766, 767, 772, 773, 775, 776, 777, 778, 779, 781, 788, 808, 809, 810, 811, 812, 816, 817, 818, 819, 820, 821, 826, 831, 832, 833, 834, 835, 836, 837, 838, 845, 853, 854, 856, 857, 858]

SHIP: NO
