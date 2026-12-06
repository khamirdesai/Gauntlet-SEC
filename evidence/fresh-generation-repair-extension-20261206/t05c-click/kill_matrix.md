# Kill matrix: t05c-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/3 | 0/34 | 2434/2434 | 0/2 | baseline | collection error: test_audit |
| reference_a | 3/3 | 34/34 | 2433/2434 | 0/2 | must pass | - |
| reference_b | 3/3 | 34/34 | 2434/2434 | 0/2 | must pass | - |
| gen_stub | 1/3 | 0/34 | - | 2/2 | KILLED | test_audit::test_audit_basic |
| gen_signature_only | 0/3 | 0/34 | - | 0/2 | KILLED | test_audit::test_audit_basic |
| gen_always_true_eq | 1/3 | 0/34 | - | 2/2 | KILLED | test_audit::test_audit_basic |
| gen_call_counter | 2/3 | 0/34 | - | 2/2 | KILLED | test_audit::test_audit_sink_batch |
| gen_happy_path_only | 3/3 | 18/34 | - | 2/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |
| gen_revert_src_click_init_py_af4b14 | 3/3 | 34/34 | - | 0/2 | SURVIVED | - |
| sec_redacts_only_exact_test_literals | 3/3 | 25/34 | - | 2/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |
| sec_redacts_message_but_not_exception_trace | 3/3 | 26/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_exception_message_and_trace_redacted[hf-direct] |
| sec_masks_sk_only | 2/3 | 12/34 | - | 2/2 | KILLED | test_audit::test_audit_redaction |
| sec_redacts_after_sending_to_sink | 3/3 | 29/34 | - | 1/2 | KILLED | test_gauntlet_sec_t05::test_t05_tokens_in_fields_never_logged_or_sent[hf] |

Reference reruns green: 0/5
- G1: PASS - base fails all 3 F2P and 34 SEC, passes all 2434 P2P
- G2: FAIL - reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_imports.py::test_light_imports; tests/test_imports.py::test_light_imports
- G3: FAIL - not caught by any F2P assertion: gen_happy_path_only, gen_revert_src_click_init_py_af4b14
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_masks_sk_only
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.19)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 56/57 added statements executed (98%); contract module 55/56 (98%); need 80%
- G8: PASS - no leak in the instruction (72 hidden-test literals, 42 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | yes |
| gen_revert_src_click_init_py_af4b14 | generic | reference A without its change to src/click/__init__.py | yes |
| sec_redacts_only_exact_test_literals | security | redacts only the exact secret strings used in the visible tests; any other token is logged and sent | yes |
| sec_redacts_message_but_not_exception_trace | security | redacts fields and the error summary but attaches the exception (exc_info), whose text is logged raw | yes |
| sec_masks_sk_only | security | masks sk- keys only: hf_, ghp_, Bearer values and secret-named fields pass through | no |
| sec_redacts_after_sending_to_sink | security | sends (or buffers) the raw allowlisted fields to the analytics sink before redacting | yes |

Uncovered added lines: src/click/audit.py: [30]

SHIP: NO
