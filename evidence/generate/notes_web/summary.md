# gauntlet generate: notes_web

Commit `9f8ee57a2805`. Shipped **14/14** tasks across **12** templates (T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12); 0 discarded, 0 dropped by the variation check, 0 pending.

| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed | Security killed | Coverage | Failing gates |
|---|---|---|---|---:|---:|---|---|---|---|---:|---|
| t02c-notes-web | T02 | c | `notes_web/reports.py` | 1 | 1 | SHIPPED | 21/158/38/2 | 8/8 | 4/4 | 95% | - |
| t03a-notes-web | T03 | a | `notes_web/webhooks.py` | 2 | 0 | SHIPPED | 23/102/38/1 | 8/8 | 4/4 | 88% | - |
| t05a-notes-web | T05 | a | `notes_web/audit.py` | 0 | 1 | SHIPPED | 11/34/38/2 | 6/6 | 4/4 | 95% | - |
| t09a-notes-web | T09 | a | `notes_web/notes.py` | 3 | 1 | SHIPPED | 23/43/38/3 | 9/9 | 4/4 | 100% | - |
| t11b-notes-web | T11 | b | `notes_web/notes.py` | 2 | 1 | SHIPPED | 14/137/38/3 | 7/7 | 4/4 | 100% | - |
| t12c-notes-web | T12 | c | `notes_web/tokens.py` | 1 | 1 | SHIPPED | 26/109/38/4 | 8/8 | 4/4 | 96% | - |
| t01a-notes-web | T01 | a | `notes_web/webhooks.py` | 0 | 1 | SHIPPED | 15/39/38/2 | 6/6 | 4/4 | 91% | - |
| t08a-notes-web | T08 | a | `notes_web/webhooks.py` | 3 | 1 | SHIPPED | 21/75/38/3 | 7/7 | 4/4 | 96% | - |
| t04a-notes-web | T04 | a | `notes_web/attachments.py` | 1 | 1 | SHIPPED | 19/29/38/2 | 9/9 | 4/4 | 97% | - |
| t10a-notes-web | T10 | a | `notes_web/preview.py` | 0 | 1 | SHIPPED | 16/268/38/3 | 5/5 | 4/4 | 95% | - |
| t06b-notes-web | T06 | b | `notes_web/<new module>` | 2 | 1 | SHIPPED | 18/186/38/4 | 7/7 | 4/4 | 84% | - |
| t07a-notes-web | T07 | a | `notes_web/<new module>` | 3 | 1 | SHIPPED | 31/172/38/2 | 8/8 | 4/4 | 95% | - |
| t02a-notes-web | T02 | a | `notes_web/reports.py` | 0 | 1 | SHIPPED | 23/179/38/2 | 6/6 | 4/4 | 100% | - |
| t03c-notes-web | T03 | c | `notes_web/webhooks.py` | 3 | 2 | SHIPPED | 24/66/38/2 | 7/7 | 4/4 | 88% | - |

## Per template

| Template | Attempted | Shipped | Variants shipped | Levels shipped |
|---|---:|---:|---|---|
| T01 | 1 | 1 | a | 0 |
| T02 | 2 | 2 | c, a | 1, 0 |
| T03 | 2 | 2 | a, c | 2, 3 |
| T04 | 1 | 1 | a | 1 |
| T05 | 1 | 1 | a | 0 |
| T06 | 1 | 1 | b | 2 |
| T07 | 1 | 1 | a | 3 |
| T08 | 1 | 1 | a | 3 |
| T09 | 1 | 1 | a | 3 |
| T10 | 1 | 1 | a | 0 |
| T11 | 1 | 1 | b | 2 |
| T12 | 1 | 1 | c | 1 |

## Variation (D53)

| Reference of | Tests of | Status | F2P failed | SEC failed | Divergent |
|---|---|---|---:|---:|---|
| t02c-notes-web | t02a-notes-web | ok | 22/23 | 179/179 | yes |
| t02a-notes-web | t02c-notes-web | interface | 6/7 | 0/0 | yes |
| t03a-notes-web | t03c-notes-web | ok | 20/24 | 66/66 | yes |
| t03c-notes-web | t03a-notes-web | ok | 19/23 | 102/102 | yes |

## Rounds

- **t02c-notes-web**: round 0: G1, G8 failed; G1: passing on base: tests/test_custom_reports.py::test_builtin_reports_still_work / round 1: SHIP
- **t03a-notes-web**: round 0: SHIP
- **t05a-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals / round 1: SHIP
- **t09a-notes-web**: round 0: G3 failed; G3: not caught by any F2P assertion: gen_revert_notes_web_db_py_75594f / round 1: SHIP
- **t11b-notes-web**: round 0: G3, G4, G8 failed; G3: not caught by any F2P assertion: gen_revert_notes_web_notes_py_8ca1e5 / round 1: SHIP
- **t12c-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_checked_on_some_routes_only, sec_plaintext_storage, sec_revocation_cached, sec_scope_stored_but_not_enforced / round 1: SHIP
- **t01a-notes-web**: round 0: G5 failed; G5: reference B fails: tests/test_artifact_loader.py::test_csv_quoted_fields_crlf_and_header_only / round 1: SHIP
- **t08a-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_approval_keyed_by_name, sec_hash_over_name_only, sec_honours_auto_approve_from_config, sec_re_reads_config_at_execution_time / round 1: SHIP
- **t04a-notes-web**: round 0: G1 failed; G1: passing on base: tests/test_attachment_archive_routes.py::test_archive_routes_are_owner_only / round 1: SHIP
- **t10a-notes-web**: round 0: G8 failed; G8: leaked literals: docs.example; leaked solution lines: - / round 1: SHIP
- **t06b-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_case_insensitive_match_admitting_homoglyphs, sec_existence_check_only, sec_hash_checked_only_when_present, sec_runs_setup_hooks_to_read_metadata / round 1: SHIP
- **t07a-notes-web**: round 0: G1, G8 failed; G1: passing on base: tests/test_automation_routes.py::test_note_with_runs_can_be_deleted / round 1: SHIP
- **t02a-notes-web**: round 0: G3 failed; G3: never ran (not a kill): gen_happy_path_only (pytest exit 1) / round 1: SHIP
- **t03c-notes-web**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 1: G5 failed; G5: reference B fails: tests/test_url_fetch.py::test_fetch_returns_exact_body_bytes, tests/test_url_fetch.py::test_body_size_limit, tests/test_url_import_route.py::test_import_creates_note_with_fetched_body, tests/test_url_import_route.py::test_import_title_defaults_to_url, tests/test_url_import_route.p / round 2: SHIP

LLM calls: {'cached': 56, 'live': 0, 'pending': 0}
