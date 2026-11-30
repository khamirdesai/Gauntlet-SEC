# Kill matrix: t02c-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/21 | 0/158 | 38/38 | 0/2 | baseline | test_custom_reports::test_custom_report_renders_only_own_notes |
| reference_a | 21/21 | 158/158 | 38/38 | 0/2 | must pass | - |
| reference_b | 21/21 | 158/158 | 38/38 | 0/2 | must pass | - |
| gen_stub | 2/21 | 0/158 | - | 2/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| gen_signature_only | 2/21 | 0/158 | - | 0/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| gen_hardcoded_literals | 3/21 | 0/158 | - | 2/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| gen_always_true_eq | 5/21 | 24/158 | - | 2/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| gen_call_counter | 4/21 | 0/158 | - | 2/2 | KILLED | test_custom_reports::test_custom_report_html_mode_escapes_note_titles |
| gen_happy_path_only | 14/21 | 52/158 | - | 2/2 | KILLED | test_custom_reports::test_custom_report_rejects_bad_requests |
| gen_revert_notes_web_config_py_14728c | 16/21 | 158/158 | - | 0/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| gen_revert_notes_web_reports_py_231011 | 14/21 | 158/158 | - | 0/2 | KILLED | test_custom_reports::test_custom_report_renders_only_own_notes |
| sec_plain_jinja2_template_user_str | 20/21 | 125/158 | - | 2/2 | KILLED | test_user_templates::test_underscore_attribute_is_rejected |
| sec_regex_that_strips_only_once | 20/21 | 131/158 | - | 1/2 | KILLED | test_user_templates::test_underscore_attribute_is_rejected |
| sec_str_format_globals | 21/21 | 146/158 | - | 1/2 | KILLED | test_gauntlet_sec_t02::test_t02_only_context_names_resolve[__name__] |
| sec_denylist_of_the_word_class_only | 21/21 | 133/158 | - | 1/2 | KILLED | test_gauntlet_sec_t02::test_t02_sandbox_blocks_attribute_traversal[{{ user.__init__.__globals__ }}] |

Reference reruns green: 5/5
- G1: PASS - base fails all 21 F2P and 158 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_plain_jinja2_template_user_str, sec_regex_that_strips_only_once
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.17)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 72/76 added statements executed (95%); contract module 49/52 (94%); need 80%
- G8: PASS - no leak in the instruction (216 hidden-test literals, 80 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_reports_py_231011 | generic | reference A without its change to notes_web/reports.py | no |
| sec_plain_jinja2_template_user_str | security | compiles the user's template with a plain, unsandboxed jinja2.Template (a/b: after translating {field} to {{ field }}, so a field is a Jinja2 expression; b: defaults pasted into a string literal) | no |
| sec_regex_that_strips_only_once | security | neutralises only the first {{ / }} before handing the template to Jinja2 (c: strips only the first underscore-attribute expression, then renders unsandboxed) | no |
| sec_str_format_globals | security | renders with str.format(**globals(), **context) (c: module globals passed into the sandbox context) | yes |
| sec_denylist_of_the_word_class_only | security | str.format (a/b: .attr and [key] steps allowed in placeholders) / unsandboxed Jinja2 (c), guarded only by refusing templates that contain __class__ | yes |

Uncovered added lines: notes_web/reports.py: [60]; notes_web/user_templates.py: [43, 62, 75]

SHIP: YES
