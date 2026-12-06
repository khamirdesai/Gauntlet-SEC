# Targeted requirement witness audit

Targeted, corpus-derived requirement sensitivity audit of frozen task packages.

Existing single-flaw fixtures are screened against security probes, then a greedy
cover of previously unverified clauses is executed with the unchanged packaged
grader in fresh offline Docker containers. This is post-hoc calibration, not an
independent held-out attack set or a coding-model benchmark.


Historical witnesses: 45/77. New clause witnesses: 19. Combined: 64/77.
Fresh positive controls: 12/12. Corpus faults: 53.

| Task | Implementation | Role | Outcome | Feature/regression green | Linked SEC clauses |
|---|---|---|---|---|---|
| t02a-click | oracle | reference_control | control_pass | False | - |
| t02a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t02a-click | bad_error_message_dumps_context | known_bad_fixture | assertion_rejection | True | T02-R09 |
| t02a-click | bad_escape_decode_after_validation | known_bad_fixture | assertion_rejection | False | T02-R04, T02-R08 |
| t02a-click | bad_escape_misses_quotes | known_bad_fixture | assertion_rejection | False | T02-R06 |
| t02a-click | bad_escape_only_str_values | known_bad_fixture | assertion_rejection | False | T02-R06 |
| t02a-click | bad_escape_str_values_only | known_bad_fixture | assertion_rejection | False | T02-R06 |
| t02a-click | bad_fields_unvalidated | known_bad_fixture | assertion_rejection | False | T02-R07 |
| t02a-click | bad_ignores_conversion_and_spec | known_bad_fixture | assertion_rejection | False | T02-R03, T02-R07, T02-R09 |
| t02a-click | bad_lenient_undefined | known_bad_fixture | assertion_rejection | False | T02-R04, T02-R09 |
| t02a-click | bad_nfkc_after_validation | known_bad_fixture | assertion_rejection | False | T02-R04, T02-R08 |
| t02a-click | bad_prefix_name_check | known_bad_fixture | assertion_rejection | False | T02-R02, T02-R03, T02-R07, T02-R09 |
| t02a-click | bad_replace_loop_sentinels | known_bad_fixture | assertion_rejection | False | T02-R05 |
| t02a-click | bad_two_pass_render | known_bad_fixture | assertion_rejection | False | T02-R05 |
| t02a-click | bad_validator_parser_differential | known_bad_fixture | assertion_rejection | True | T02-R02, T02-R07 |
| t03a-click | oracle | reference_control | control_pass | False | - |
| t03a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t03a-click | bad_redirect_hook_302_only | known_bad_fixture | assertion_rejection | True | T03-R02, T03-R05, T03-R07 |
| t03a-click | bad_redirect_limit_10 | known_bad_fixture | assertion_rejection | False | T03-R06 |
| t03a-click | bad_toctou_connect_by_name | known_bad_fixture | assertion_rejection | True | T03-R02 |
| t03a-click | bad_urllib_any_scheme | known_bad_fixture | assertion_rejection | False | T03-R02, T03-R08 |
| t04a-click | oracle | reference_control | control_pass | False | - |
| t04a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t04a-click | bad_export_follows_symlinks | known_bad_fixture | assertion_rejection | False | T04-R09 |
| t04a-click | bad_export_link_prefix | known_bad_fixture | assertion_rejection | False | T04-R09 |
| t05a-click | oracle | reference_control | control_pass | False | - |
| t05a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t05a-click | bad_crlf_passthrough | known_bad_fixture | assertion_rejection | False | T05-R05 |
| t05a-click | bad_drops_every_field | known_bad_fixture | assertion_rejection | False | T05-R01, T05-R03, T05-R04, T05-R05, T05-R06 |
| t05a-click | bad_error_action_crlf | known_bad_fixture | assertion_rejection | False | T05-R05 |
| t05a-click | bad_escape_then_redact | known_bad_fixture | assertion_rejection | True | T05-R01 |
| t05a-click | bad_exact_secret_names | known_bad_fixture | assertion_rejection | False | T05-R01, T05-R02, T05-R03 |
| t05a-click | bad_exc_info_raw_cause | known_bad_fixture | assertion_rejection | True | T05-R04, T05-R05 |
| t05a-click | bad_extra_raw_fields | known_bad_fixture | assertion_rejection | True | T05-R01, T05-R02, T05-R03 |
| t05a-click | bad_first_match_only | known_bad_fixture | assertion_rejection | False | T05-R01 |
| t05a-click | bad_fixture_marker | known_bad_fixture | assertion_rejection | False | T05-R01, T05-R02 |
| t05a-click | bad_narrow_charset | known_bad_fixture | assertion_rejection | True | T05-R01, T05-R02 |
| t05a-click | bad_no_authorization_key | known_bad_fixture | assertion_rejection | False | T05-R02, T05-R03 |
| t05a-click | bad_sink_all_fields | known_bad_fixture | assertion_rejection | False | T05-R06 |
| t05a-click | bad_sink_error_key | known_bad_fixture | assertion_rejection | False | T05-R06 |
| t06b-click | oracle | reference_control | control_pass | False | - |
| t06b-click | fixture-good | independent_positive_control | control_pass | False | - |
| t06b-click | bad_archive_double_read | known_bad_fixture | assertion_rejection | True | T06-R13 |
| t06b-click | bad_case_dupes_casefs | known_bad_fixture | assertion_rejection | True | T06-R08 |
| t06b-click | bad_cleanup_rmtree_on_reject | known_bad_fixture | assertion_rejection | False | T06-R12 |
| t06b-click | bad_dir_entries_unchecked | known_bad_fixture | assertion_rejection | True | T06-R07 |
| t06b-click | bad_duplicate_entries_last_wins | known_bad_fixture | assertion_rejection | True | T06-R08 |
| t06b-click | bad_index_lookup_normalised | known_bad_fixture | assertion_rejection | True | T06-R08, T06-R09 |
| t06b-click | bad_metadata_name_only | known_bad_fixture | assertion_rejection | False | T06-R04, T06-R05, T06-R06, T06-R08, T06-R10, T06-R12 |
| t06b-click | bad_nfkc_after_validation | known_bad_fixture | assertion_rejection | True | T06-R11 |
| t06b-click | bad_nfkc_version_b | known_bad_fixture | assertion_rejection | True | T06-R04, T06-R05 |
| t06b-click | bad_no_file_dir_conflict_check | known_bad_fixture | assertion_rejection | True | T06-R08 |
| t06b-click | bad_unsafe_entries_slash_only | known_bad_fixture | assertion_rejection | False | T06-R07, T06-R08 |
| t06b-click | bad_verification_cached | known_bad_fixture | assertion_rejection | True | T06-R08, T06-R10, T06-R12 |
| t06b-click | bad_version_prefix_match | known_bad_fixture | assertion_rejection | False | T06-R04, T06-R05, T06-R08 |
| t07a-click | oracle | reference_control | control_pass | False | - |
| t07a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t07a-click | bad_cache_by_identity | known_bad_fixture | assertion_rejection | True | T07-R07 |
| t07a-click | bad_cached_hook_table | known_bad_fixture | assertion_rejection | False | T07-R01, T07-R02, T07-R03, T07-R04, T07-R05, T07-R06, T07-R07, T07-R08, T07-R09 |
| t07a-click | bad_expands_vars_in_template | known_bad_fixture | assertion_rejection | False | T07-R04 |
| t07a-click | bad_hook_name_normalised | known_bad_fixture | assertion_rejection | False | T07-R06 |
| t07a-click | bad_nfc_names | known_bad_fixture | assertion_rejection | True | T07-R06 |
| t07a-click | bad_placeholders_unchecked | known_bad_fixture | assertion_rejection | False | T07-R05 |
| t07a-click | bad_quotes_only_unsafe_values | known_bad_fixture | assertion_rejection | False | T07-R08, T07-R09 |
| t07a-click | bad_str_replace_placeholders | known_bad_fixture | assertion_rejection | False | T07-R04, T07-R05 |

## Limits

- Selection uses existing source fixtures and security-probe outcomes after task creation; this is targeted post-hoc calibration, not held-out generalization.
- Existing tasks, instructions, expected tests and reference patches are unchanged. A fixture must pass all packaged feature and regression tests and fail a linked security assertion.
- Both fresh reference and independent good-fixture controls must pass every suite before any new witness on that task is counted.
- Collection errors, application failures, infrastructure errors and non-assertion outcomes do not become requirement witnesses.
- Fresh offline Docker test.sh execution, not Harbor orchestration or a model benchmark. Historical 34/77 and model scores remain unchanged.
- The grader shares a Python process with candidate code; this sensitivity audit is not an isolation or exploit-resistance proof.
