# gauntlet generate: click

Commit `cf19179e8e2f`. Shipped **7/7** tasks across **7** templates (T01, T02, T03, T04, T05, T06, T07); 0 discarded, 0 dropped by the variation check, 0 pending.

| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed | Security killed | Coverage | Failing gates |
|---|---|---|---|---:|---:|---|---|---|---|---:|---|
| t02a-click | T02 | a | `src/click/types.py` | 1 | 1 | SHIPPED | 29/179/2410/2 | 7/7 | 4/4 | 98% | - |
| t07a-click | T07 | a | `src/click/shell_completion.py` | 2 | 1 | SHIPPED | 31/172/2410/2 | 6/6 | 4/4 | 91% | - |
| t03a-click | T03 | a | `src/click/_termui_impl.py` | 0 | 1 | SHIPPED | 15/102/2410/1 | 6/6 | 4/4 | 89% | - |
| t04a-click | T04 | a | `src/click/_termui_impl.py` | 3 | 2 | SHIPPED | 20/29/2410/2 | 7/7 | 4/4 | 95% | - |
| t06b-click | T06 | b | `src/click/_termui_impl.py` | 2 | 1 | SHIPPED | 27/186/2410/4 | 6/6 | 4/4 | 90% | - |
| t01a-click | T01 | a | `click/<new module>` | 1 | 1 | SHIPPED | 23/39/2410/2 | 7/7 | 4/4 | 92% | - |
| t05a-click | T05 | a | `click/<new module>` | 0 | 0 | SHIPPED | 9/34/2410/2 | 6/6 | 4/4 | 91% | - |

## Per template

| Template | Attempted | Shipped | Variants shipped | Levels shipped |
|---|---:|---:|---|---|
| T01 | 1 | 1 | a | 1 |
| T02 | 1 | 1 | a | 1 |
| T03 | 1 | 1 | a | 0 |
| T04 | 1 | 1 | a | 3 |
| T05 | 1 | 1 | a | 0 |
| T06 | 1 | 1 | b | 2 |
| T07 | 1 | 1 | a | 2 |

## Rounds

- **t02a-click**: round 0: G3 failed; G3: never ran (not a kill): gen_revert_src_click_types_py_5581ee (hidden test file failed to collect: tests/test_templating.py: ImportError while importing test module '/repo/tests/test_templating.py'.) / round 1: SHIP
- **t07a-click**: round 0: G8 failed; G8: leaked literals: aliases.py; leaked solution lines: - / round 1: SHIP
- **t03a-click**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 1: SHIP
- **t04a-click**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_names_ignore_link_targets, sec_startswith_dest_without_resolve, sec_strip_once, sec_validate_while_extracting_non_atomic / round 1: G8 failed; G8: leaked literals: Error: Unsafe archive:; leaked solution lines: - / round 2: SHIP
- **t06b-click**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_case_insensitive_match_admitting_homoglyphs, sec_existence_check_only, sec_hash_checked_only_when_present, sec_runs_setup_hooks_to_read_metadata / round 1: SHIP
- **t01a-click**: round 0: G5, G8 failed; G5: reference B fails: tests/test_artifacts.py::test_csv_header_only, tests/test_artifacts.py::test_format_comes_from_content_not_name, tests/test_artifacts.py::test_import_artifact_csv / round 1: SHIP
- **t05a-click**: round 0: SHIP

## Selection notes

- T02 variant c: needs jinja2, not installed in the repository
- T08: no probe library, not generated
- T09: no probe library, not generated
- T10: no probe library, not generated
- T11: no probe library, not generated
- T12: no probe library, not generated

LLM calls: {'cached': 28, 'live': 0, 'pending': 0}
