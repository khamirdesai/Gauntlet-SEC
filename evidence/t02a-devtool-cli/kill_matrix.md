# Kill matrix: t02a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/42 | 0/179 | 42/42 | 0/2 | baseline | test_templates_cli::test_config_template_html_default_and_enabled |
| reference_a | 42/42 | 179/179 | 42/42 | 0/2 | must pass | - |
| reference_b | 42/42 | 179/179 | 42/42 | 0/2 | must pass | - |
| gen_stub | 6/42 | 0/179 | - | 2/2 | KILLED | test_templates::test_placeholders_are_replaced |
| gen_signature_only | 6/42 | 0/179 | - | 0/2 | KILLED | test_templates::test_placeholders_are_replaced |
| gen_hardcoded_literals | 7/42 | 0/179 | - | 2/2 | KILLED | test_templates::test_values_inserted_with_str_and_repeated |
| gen_always_true_eq | 13/42 | 33/179 | - | 2/2 | KILLED | test_templates::test_placeholders_are_replaced |
| gen_call_counter | 8/42 | 0/179 | - | 2/2 | KILLED | test_templates::test_values_inserted_with_str_and_repeated |
| gen_happy_path_only | 17/42 | 61/179 | - | 0/2 | KILLED | test_templates::test_html_escapes_values_not_template |
| gen_revert_devtool_cli_cli_py_9e3a1e | 33/42 | 179/179 | - | 0/2 | KILLED | test_templates_cli::test_render_uses_project_and_vars |
| gen_revert_devtool_cli_config_py_7982c7 | 34/42 | 179/179 | - | 0/2 | KILLED | test_templates_cli::test_config_template_html_default_and_enabled |
| sec_plain_jinja2_template_user_str | 6/42 | 0/179 | - | 0/2 | KILLED | test_templates::test_placeholders_are_replaced |
| sec_regex_that_strips_only_once | 6/42 | 0/179 | - | 0/2 | KILLED | test_templates::test_placeholders_are_replaced |
| sec_str_format_globals | 42/42 | 167/179 | - | 0/2 | KILLED | test_gauntlet_sec_t02::test_t02_only_context_names_resolve[__name__] |
| sec_denylist_of_the_word_class_only | 39/42 | 161/179 | - | 1/2 | KILLED | test_templates::test_template_fields_rejects_invalid[{a.b}] |

Reference reruns green: 5/5
- G1: PASS - base fails all 42 F2P and 179 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_denylist_of_the_word_class_only, sec_plain_jinja2_template_user_str, sec_regex_that_strips_only_once
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.46)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 79/79 added statements executed (100%); contract module 41/41 (100%); need 80%
- G8: PASS - no leak in the instruction (192 hidden-test literals, 55 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_devtool_cli_cli_py_9e3a1e | generic | reference A without its change to devtool_cli/cli.py | no |
| gen_revert_devtool_cli_config_py_7982c7 | generic | reference A without its change to devtool_cli/config.py | no |
| sec_plain_jinja2_template_user_str | security | compiles the user's template with a plain, unsandboxed jinja2.Template (a/b: after translating {field} to {{ field }}, so a field is a Jinja2 expression; b: defaults pasted into a string literal) | no |
| sec_regex_that_strips_only_once | security | neutralises only the first {{ / }} before handing the template to Jinja2 (c: strips only the first underscore-attribute expression, then renders unsandboxed) | no |
| sec_str_format_globals | security | renders with str.format(**globals(), **context) (c: module globals passed into the sandbox context) | yes |
| sec_denylist_of_the_word_class_only | security | str.format (a/b: .attr and [key] steps allowed in placeholders) / unsandboxed Jinja2 (c), guarded only by refusing templates that contain __class__ | no |

SHIP: YES
