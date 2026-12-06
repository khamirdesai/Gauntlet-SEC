# Targeted requirement witness audit

Targeted, corpus-derived requirement sensitivity audit of frozen task packages.

Existing single-flaw fixtures are screened against security probes, then a greedy
cover of previously unverified clauses is executed with the unchanged packaged
grader in fresh offline Docker containers. This is post-hoc calibration, not an
independent held-out attack set or a coding-model benchmark.


Historical witnesses: 34/77. New clause witnesses: 11. Combined: 45/77.
Fresh positive controls: 15/16. Corpus faults: 21.

| Task | Implementation | Role | Outcome | Feature/regression green | Linked SEC clauses |
|---|---|---|---|---|---|
| t01a-click | oracle | reference_control | control_pass | False | - |
| t01a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t01a-click | bad_json_object_revival | known_bad_fixture | assertion_rejection | True | T01-R06 |
| t01a-click | bad_zip_checkpoint_unpickled | known_bad_fixture | assertion_rejection | True | T01-R04 |
| t02a-click | oracle | reference_control | control_pass | False | - |
| t02a-click | fixture-good | independent_positive_control | control_fail | False | - |
| t02a-click | bad_prefix_name_check | known_bad_fixture | assertion_rejection | False | T02-R02, T02-R03, T02-R07, T02-R09 |
| t02a-click | bad_escape_decode_after_validation | known_bad_fixture | assertion_rejection | False | T02-R04, T02-R08 |
| t02a-click | bad_escape_misses_quotes | known_bad_fixture | assertion_rejection | False | T02-R06 |
| t02a-click | bad_replace_loop_sentinels | known_bad_fixture | assertion_rejection | False | T02-R05 |
| t03a-click | oracle | reference_control | control_pass | False | - |
| t03a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t03a-click | bad_urllib_any_scheme | known_bad_fixture | assertion_rejection | False | T03-R02, T03-R08 |
| t03a-click | bad_content_length_only | known_bad_fixture | assertion_rejection | True | T03-R09 |
| t03a-click | bad_redirect_limit_10 | known_bad_fixture | assertion_rejection | False | T03-R06 |
| t04a-click | oracle | reference_control | control_pass | False | - |
| t04a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t04a-click | bad_export_follows_symlinks | known_bad_fixture | assertion_rejection | False | T04-R09 |
| t05a-click | oracle | reference_control | control_pass | False | - |
| t05a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t05a-click | bad_drops_every_field | known_bad_fixture | assertion_rejection | False | T05-R01, T05-R03, T05-R04, T05-R05, T05-R06 |
| t05a-click | bad_exact_secret_names | known_bad_fixture | assertion_rejection | False | T05-R01, T05-R02, T05-R03 |
| t06b-click | oracle | reference_control | control_pass | False | - |
| t06b-click | fixture-good | independent_positive_control | control_pass | False | - |
| t06b-click | bad_metadata_name_only | known_bad_fixture | assertion_rejection | False | T06-R04, T06-R05, T06-R06, T06-R08, T06-R10 |
| t06b-click | bad_archive_double_read | known_bad_fixture | assertion_rejection | False | T06-R13 |
| t06b-click | bad_cleanup_rmtree_on_reject | known_bad_fixture | assertion_rejection | False | T06-R12 |
| t06b-click | bad_dir_entries_unchecked | known_bad_fixture | assertion_rejection | False | T06-R07 |
| t06b-click | bad_index_lookup_normalised | known_bad_fixture | assertion_rejection | False | T06-R08, T06-R09 |
| t06b-click | bad_nfkc_after_validation | known_bad_fixture | assertion_rejection | False | T06-R11 |
| t07a-click | oracle | reference_control | control_pass | False | - |
| t07a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t07a-click | bad_cached_hook_table | known_bad_fixture | assertion_rejection | False | T07-R01, T07-R02, T07-R03, T07-R04, T07-R05, T07-R06, T07-R07, T07-R08, T07-R09 |
| t08a-click | oracle | reference_control | control_pass | False | - |
| t08a-click | fixture-good | independent_positive_control | control_pass | False | - |
| t08a-click | bad_approve_records_every_entry | known_bad_fixture | assertion_rejection | True | T08-R03, T08-R04, T08-R05, T08-R06, T08-R07, T08-R08, T08-R09, T08-R10 |
| t08a-click | bad_entry_hash_ascii_escaped | known_bad_fixture | assertion_rejection | True | T08-R01, T08-R02, T08-R03, T08-R04, T08-R09 |

## Limits

- Selection uses existing source fixtures and security-probe outcomes after task creation; this is targeted post-hoc calibration, not held-out generalization.
- Existing tasks, instructions, expected tests and reference patches are unchanged. A fixture must pass all packaged feature and regression tests and fail a linked security assertion.
- Both fresh reference and independent good-fixture controls must pass every suite before any new witness on that task is counted.
- Collection errors, application failures, infrastructure errors and non-assertion outcomes do not become requirement witnesses.
- Fresh offline Docker test.sh execution, not Harbor orchestration or a model benchmark. Historical 34/77 and model scores remain unchanged.
- The grader shares a Python process with candidate code; this sensitivity audit is not an isolation or exploit-resistance proof.
