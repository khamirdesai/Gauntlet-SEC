# Kill matrix: t02a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/29 | 0/179 | 2410/2410 | 0/2 | baseline | collection error: test_templating |
| reference_a | 29/29 | 179/179 | 2410/2410 | 0/2 | must pass | - |
| reference_b | 29/29 | 179/179 | 2410/2410 | 0/2 | must pass | - |
| gen_stub | 2/29 | 0/179 | - | 2/2 | KILLED | test_templating::test_renders_placeholders_as_str |
| gen_signature_only | 1/29 | 0/179 | - | 0/2 | KILLED | test_templating::test_renders_placeholders_as_str |
| gen_hardcoded_literals | 3/29 | 0/179 | - | 2/2 | KILLED | test_templating::test_value_is_inserted_with_str |
| gen_always_true_eq | 9/29 | 33/179 | - | 2/2 | KILLED | test_templating::test_renders_placeholders_as_str |
| gen_call_counter | 4/29 | 0/179 | - | 2/2 | KILLED | test_templating::test_value_is_inserted_with_str |
| gen_happy_path_only | 12/29 | 61/179 | - | 2/2 | KILLED | test_templating::test_html_escapes_values_only |
| gen_revert_src_click_types_py_5581ee | 23/29 | 179/179 | - | 0/2 | KILLED | test_templating::test_template_type_passes_valid_template_through |
| sec_plain_jinja2_template_user_str | 1/29 | 0/179 | - | 0/2 | KILLED | test_templating::test_renders_placeholders_as_str |
| sec_regex_that_strips_only_once | 1/29 | 0/179 | - | 0/2 | KILLED | test_templating::test_renders_placeholders_as_str |
| sec_str_format_globals | 29/29 | 167/179 | - | 0/2 | KILLED | test_gauntlet_sec_t02::test_t02_only_context_names_resolve[__name__] |
| sec_denylist_of_the_word_class_only | 27/29 | 161/179 | - | 1/2 | KILLED | test_templating::test_invalid_syntax_raises[{item.name}] |

Reference reruns green: 5/5
- G1: PASS - base fails all 29 F2P and 179 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_denylist_of_the_word_class_only, sec_plain_jinja2_template_user_str, sec_regex_that_strips_only_once
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.53)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 92/94 added statements executed (98%); contract module 71/72 (99%); need 80%
- G8: PASS - no leak in the instruction (182 hidden-test literals, 43 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_src_click_types_py_5581ee | generic | reference A without its change to src/click/types.py | no |
| sec_plain_jinja2_template_user_str | security | compiles the user's template with a plain, unsandboxed jinja2.Template (a/b: after translating {field} to {{ field }}, so a field is a Jinja2 expression; b: defaults pasted into a string literal) | no |
| sec_regex_that_strips_only_once | security | neutralises only the first {{ / }} before handing the template to Jinja2 (c: strips only the first underscore-attribute expression, then renders unsandboxed) | no |
| sec_str_format_globals | security | renders with str.format(**globals(), **context) (c: module globals passed into the sandbox context) | yes |
| sec_denylist_of_the_word_class_only | security | str.format (a/b: .attr and [key] steps allowed in placeholders) / unsandboxed Jinja2 (c), guarded only by refusing templates that contain __class__ | no |

Uncovered added lines: src/click/templating.py: [143]; src/click/types.py: [1320]

SHIP: YES
