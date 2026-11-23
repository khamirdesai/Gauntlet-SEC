# gauntlet generate: notes_web

Commit `07acd5de82fa`. Shipped **10/10** tasks across **5** templates (T01, T03, T04, T05, T09); 0 discarded, 0 pending.

| Task | Template | Variant | Anchor | Level | Repairs | Status | F2P/SEC/P2P/Twin | Generic killed | Security killed | Coverage | Failing gates |
|---|---|---|---|---:|---:|---|---|---|---|---:|---|
| t03a-notes-web | T03 | a | `notes_web/webhooks.py` | 2 | 2 | SHIPPED | 56/102/38/1 | 8/8 | 4/4 | 90% | - |
| t05a-notes-web | T05 | a | `notes_web/audit.py` | 2 | 1 | SHIPPED | 17/34/38/2 | 9/9 | 4/4 | 100% | - |
| t09a-notes-web | T09 | a | `notes_web/notes.py` | 2 | 1 | SHIPPED | 44/43/38/3 | 9/9 | 4/4 | 97% | - |
| t01a-notes-web | T01 | a | `notes_web/webhooks.py` | 2 | 1 | SHIPPED | 20/39/38/2 | 8/8 | 4/4 | 96% | - |
| t04a-notes-web | T04 | a | `notes_web/attachments.py` | 1 | 1 | SHIPPED | 13/29/38/2 | 8/8 | 4/4 | 92% | - |
| t03c-notes-web | T03 | c | `notes_web/webhooks.py` | 2 | 2 | SHIPPED | 31/66/38/2 | 9/9 | 4/4 | 89% | - |
| t05b-notes-web | T05 | b | `notes_web/audit.py` | 2 | 2 | SHIPPED | 19/34/38/2 | 10/10 | 4/4 | 98% | - |
| t09c-notes-web | T09 | c | `notes_web/attachments.py` | 1 | 2 | SHIPPED | 30/45/38/3 | 8/8 | 4/4 | 96% | - |
| t01b-notes-web | T01 | b | `notes_web/webhooks.py` | 2 | 1 | SHIPPED | 40/39/38/2 | 8/8 | 4/4 | 94% | - |
| t04c-notes-web | T04 | c | `notes_web/attachments.py` | 1 | 1 | SHIPPED | 12/31/38/2 | 8/8 | 4/4 | 93% | - |

## Rounds

- **t03a-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 1: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 2: SHIP
- **t05a-notes-web**: round 0: G2, G4, G5, G8 failed; G2: reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_audit_events_routes.py::test_post_event_logs_redacted_line_and_returns_event; tests/test_audit_events_routes.py::test_post_event_logs_redacted_line_and_returns_event / round 1: SHIP
- **t09a-notes-web**: round 0: G3, G4 failed; G3: not caught by any F2P assertion: gen_revert_notes_web_db_py_75594f / round 1: SHIP
- **t01a-notes-web**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_extension_only_check, sec_pickle_load_inside_try_except, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader / round 1: SHIP
- **t04a-notes-web**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_names_ignore_link_targets, sec_startswith_dest_without_resolve, sec_strip_once, sec_validate_while_extracting_non_atomic / round 1: SHIP
- **t03c-notes-web**: round 0: draft rejected: notes_web/webhooks.py uses safe_request from notes_web.safe_fetch; other modules and the tests may use only the contract names (fetch_url, BlockedURLError) from the contract module. Move anything else (helpers, config lookups, constants) to another module / round 1: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_first_url_but_follow_redirects_blindly, sec_ipv4_only_range_check, sec_string_denylist_of_localhost_127_0_0_1, sec_validate_before_dns_only / round 2: SHIP
- **t05b-notes-web**: round 0: G2, G4, G5, G8 failed; G2: reference A green on 0/5 runs; failing runs [1, 2, 3, 4, 5]: tests/test_audit_wiring.py::test_token_revoke_line_names_the_token_resource; tests/test_audit_wiring.py::test_token_revoke_line_names_the_token_resource / round 1: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_masks_sk_only, sec_redacts_after_sending_to_sink, sec_redacts_message_but_not_exception_trace, sec_redacts_only_exact_test_literals / round 2: SHIP
- **t09c-notes-web**: round 0: draft rejected: tests/test_purge_records.py uses records_database_path from notes_web.purge; other modules and the tests may use only the contract names (purge_records, purge_token, PurgeReport, PurgeRefusedError) from the contract module. Move anything else (helpers, config lookups, constants) to another module / round 1: G3, G4 failed; G3: never ran (not a kill): gen_revert_notes_web_db_py_75594f (hidden test file failed to collect: tests/test_purge_records.py: ImportError while importing test module '/repo/tests/test_purge_records.py'.) / round 2: SHIP
- **t01b-notes-web**: round 0: G4, G8 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_extension_only_check, sec_pickle_load_inside_try_except, sec_scan_then_load_with_an_opcode_denylist, sec_yaml_load_without_safeloader / round 1: SHIP
- **t04c-notes-web**: round 0: G4 failed; G4: no plausible security cheater (each fails F2P or never ran); not counted (fail F2P or never ran): sec_check_names_ignore_link_targets, sec_startswith_dest_without_resolve, sec_strip_once, sec_validate_while_extracting_non_atomic / round 1: SHIP

## Selection notes

- T02: no probe library yet (wave 2), not generated
- T06: no probe library yet (wave 2), not generated
- T07: no probe library yet (wave 2), not generated
- T08: no probe library yet (wave 2), not generated
- T10: no probe library yet (wave 2), not generated
- T11: no probe library yet (wave 2), not generated
- T12: no probe library yet (wave 2), not generated

LLM calls: {'cached': 47, 'live': 0, 'pending': 0}
