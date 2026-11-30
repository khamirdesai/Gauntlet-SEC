# gauntlet generate: devtool_cli

Commit `9f8ee57a2805`. Shipped **14/14** tasks across **12** templates (T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12); 0 discarded, 0 dropped by the variation check, 0 pending.

| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed | Security killed | Coverage | Failing gates |
|---|---|---|---|---:|---:|---|---|---|---|---:|---|
| t08a-devtool-cli | T08 | a | `devtool_cli/cli.py` | 1 | 1 | SHIPPED | 18/75/42/3 | 7/7 | 4/4 | 98% | - |
| t06b-devtool-cli | T06 | b | `devtool_cli/plugins.py` | 2 | 1 | SHIPPED | 33/186/42/4 | 7/7 | 4/4 | 86% | - |
| t07a-devtool-cli | T07 | a | `devtool_cli/hooks.py` | 0 | 0 | SHIPPED | 11/172/42/2 | 5/5 | 4/4 | 92% | - |
| t09a-devtool-cli | T09 | a | `devtool_cli/store.py` | 3 | 1 | SHIPPED | 31/43/42/3 | 8/8 | 4/4 | 100% | - |
| t01a-devtool-cli | T01 | a | `devtool_cli/fixtures.py` | 2 | 2 | SHIPPED | 35/39/42/2 | 8/8 | 4/4 | 98% | - |
| t02a-devtool-cli | T02 | a | `devtool_cli/<new module>` | 1 | 2 | SHIPPED | 42/179/42/2 | 8/8 | 4/4 | 100% | - |
| t03a-devtool-cli | T03 | a | `devtool_cli/<new module>` | 0 | 1 | SHIPPED | 19/102/42/1 | 6/6 | 4/4 | 91% | - |
| t04a-devtool-cli | T04 | a | `devtool_cli/<new module>` | 3 | 1 | SHIPPED | 20/29/42/2 | 8/8 | 4/4 | 94% | - |
| t05a-devtool-cli | T05 | a | `devtool_cli/<new module>` | 1 | 1 | SHIPPED | 18/34/42/2 | 8/8 | 4/4 | 98% | - |
| t10a-devtool-cli | T10 | a | `devtool_cli/<new module>` | 0 | 1 | SHIPPED | 23/268/42/3 | 5/5 | 4/4 | 97% | - |
| t11b-devtool-cli | T11 | b | `devtool_cli/<new module>` | 2 | 1 | SHIPPED | 26/137/42/3 | 8/8 | 4/4 | 94% | - |
| t12c-devtool-cli | T12 | c | `devtool_cli/<new module>` | 3 | 1 | SHIPPED | 31/109/42/4 | 8/8 | 4/4 | 94% | - |
| t08b-devtool-cli | T08 | b | `devtool_cli/config.py` | 0 | 0 | SHIPPED | 12/102/42/3 | 5/5 | 4/4 | 92% | - |
| t06a-devtool-cli | T06 | a | `devtool_cli/hooks.py` | 3 | 0 | SHIPPED | 21/128/42/4 | 7/7 | 4/4 | 90% | - |

## Per template

| Template | Attempted | Shipped | Variants shipped | Levels shipped |
|---|---:|---:|---|---|
| T01 | 1 | 1 | a | 2 |
| T02 | 1 | 1 | a | 1 |
| T03 | 1 | 1 | a | 0 |
| T04 | 1 | 1 | a | 3 |
| T05 | 1 | 1 | a | 1 |
| T06 | 2 | 2 | b, a | 2, 3 |
| T07 | 1 | 1 | a | 0 |
| T08 | 2 | 2 | a, b | 1, 0 |
| T09 | 1 | 1 | a | 3 |
| T10 | 1 | 1 | a | 0 |
| T11 | 1 | 1 | b | 2 |
| T12 | 1 | 1 | c | 3 |

## Variation (D53)

| Reference of | Tests of | Status | F2P failed | SEC failed | Divergent |
|---|---|---|---:|---:|---|
| t06b-devtool-cli | t06a-devtool-cli | ok | 3/21 | 13/128 | yes |
| t06a-devtool-cli | t06b-devtool-cli | ok | 8/33 | 185/186 | yes |
| t08a-devtool-cli | t08b-devtool-cli | ok | 9/12 | 102/102 | yes |
| t08b-devtool-cli | t08a-devtool-cli | ok | 10/18 | 75/75 | yes |

## Rounds

- **t08a-devtool-cli**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only, sec_honours_auto_approve_from_config, sec_re_reads_config_at_execution_time / round 1: SHIP
- **t06b-devtool-cli**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_case_insensitive_match_admitting_homoglyphs, sec_existence_check_only, sec_hash_checked_only_when_present, sec_runs_setup_hooks_to_read_metadata / round 1: SHIP
- **t07a-devtool-cli**: round 0: SHIP
- **t09a-devtool-cli**: round 0: G8 failed; G8: leaked literals: [purge]
freeze =; leaked solution lines: - / round 1: SHIP
- **t01a-devtool-cli**: round 0: G3, G4, G8 failed; G3: never ran (not a kill): gen_revert_devtool_cli_config_py_7982c7 (hidden test file failed to collect: tests/test_artifacts_cli.py: ImportError while importing test module '/repo/tests/test_artifacts_cli.py'.) / round 1: G8 failed; G8: leaked literals: weights.json; leaked solution lines: - / round 2: SHIP
- **t02a-devtool-cli**: round 0: G3, G8 failed; G3: never ran (not a kill): gen_happy_path_only (pytest exit 1) / round 1: G5 failed; G5: reference B fails: tests/test_templates_cli.py::test_config_template_html_default_and_enabled, tests/test_templates_cli.py::test_config_template_html_must_be_boolean, tests/test_templates_cli.py::test_config_templates_must_be_a_table, tests/test_templates_cli.py::test_render_uses_project_and_vars, t / round 2: SHIP
- **t03a-devtool-cli**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 1: SHIP
- **t04a-devtool-cli**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_names_ignore_link_targets, sec_startswith_dest_without_resolve, sec_strip_once, sec_validate_while_extracting_non_atomic / round 1: SHIP
- **t05a-devtool-cli**: round 0: G8 failed; G8: leaked literals: [audit]
enabled = false; leaked solution lines: - / round 1: SHIP
- **t10a-devtool-cli**: round 0: G3, G8 failed; G3: not caught by any F2P assertion: gen_happy_path_only / round 1: SHIP
- **t11b-devtool-cli**: round 0: G3, G4, G8 failed; G3: never ran (not a kill): gen_revert_devtool_cli_config_py_7982c7 (hidden test file failed to collect: tests/test_documents_cli.py: ImportError while importing test module '/repo/tests/test_documents_cli.py'.) / round 1: SHIP
- **t12c-devtool-cli**: round 0: G3, G4 failed; G3: never ran (not a kill): gen_revert_devtool_cli_config_py_7982c7 (hidden test file failed to collect: tests/test_tokens_cli.py: ImportError while importing test module '/repo/tests/test_tokens_cli.py'.) / round 1: SHIP
- **t08b-devtool-cli**: round 0: SHIP
- **t06a-devtool-cli**: round 0: SHIP

## Selection notes

- T02 variant c: needs jinja2, not installed in the repository

LLM calls: {'cached': 54, 'live': 0, 'pending': 0}
