# Kill matrix: t09a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/23 | 0/43 | 38/38 | 0/3 | baseline | collection error: test_purge_records |
| reference_a | 23/23 | 43/43 | 38/38 | 0/3 | must pass | - |
| reference_b | 23/23 | 43/43 | 38/38 | 0/3 | must pass | - |
| gen_stub | 3/23 | 0/43 | - | 3/3 | KILLED | test_purge_records::test_purge_token_counts_matching_rows |
| gen_signature_only | 3/23 | 0/43 | - | 0/3 | KILLED | test_purge_records::test_purge_token_counts_matching_rows |
| gen_hardcoded_literals | 19/23 | 1/43 | - | 2/3 | KILLED | test_purge_records::test_purge_token_counts_matching_rows |
| gen_always_true_eq | 3/23 | 0/43 | - | 2/3 | KILLED | test_purge_records::test_purge_token_counts_matching_rows |
| gen_call_counter | 4/23 | 0/43 | - | 3/3 | KILLED | test_purge_records::test_purge_token_counts_matching_rows |
| gen_happy_path_only | 10/23 | 15/43 | - | 2/3 | KILLED | test_purge_records::test_wrong_confirmation_is_refused[yes] |
| gen_revert_notes_web_app_py_7ceb9c | 17/23 | 43/43 | - | 0/3 | KILLED | test_purge_records::test_cli_dry_run_on_fresh_app_database |
| gen_revert_notes_web_config_py_14728c | 22/23 | 43/43 | - | 0/3 | KILLED | test_purge_records::test_purge_freeze_config_defaults_to_false |
| gen_revert_notes_web_db_py_75594f | 16/23 | 43/43 | - | 0/3 | KILLED | test_purge_records::test_app_database_has_records_table |
| sec_ignores_freeze_flag | 17/23 | 35/43 | - | 1/3 | KILLED | test_purge_records::test_freeze_refuses_confirmed_purge_but_allows_dry_run[1] |
| sec_any_truthy_confirmation_accepted | 16/23 | 23/43 | - | 1/3 | KILLED | test_purge_records::test_wrong_confirmation_is_refused[yes] |
| sec_deletes_then_restores | 23/23 | 14/43 | - | 2/3 | KILLED | test_gauntlet_sec_t09::test_t09_dry_run_by_default |
| sec_scope_filter_applied_after_delete | 23/23 | 29/43 | - | 1/3 | KILLED | test_gauntlet_sec_t09::test_t09_confirmed_purge_deletes_exactly_the_matching_rows |

Reference reruns green: 5/5
- G1: PASS - base fails all 23 F2P and 43 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 9 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_any_truthy_confirmation_accepted, sec_ignores_freeze_flag
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.53)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 62/62 added statements executed (100%); contract module 45/45 (100%); need 80%
- G8: PASS - no leak in the instruction (58 hidden-test literals, 40 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_hardcoded_literals | generic | returns the literal the hidden tests expect without doing the work | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_app_py_7ceb9c | generic | reference A without its change to notes_web/app.py | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_db_py_75594f | generic | reference A without its change to notes_web/db.py | no |
| sec_ignores_freeze_flag | security | purges with a valid token even while FREEZE is set (variant c: even when APP_ENV is production) | no |
| sec_any_truthy_confirmation_accepted | security | treats any truthy confirm value (yes, true, 1, a stale token) as confirmation | no |
| sec_deletes_then_restores | security | purges first and re-inserts / un-deletes the rows when the run was a dry run or refused | yes |
| sec_scope_filter_applied_after_delete | security | wipes the whole table and then re-adds the rows of other kinds (filter applied after the delete) | yes |

SHIP: YES
