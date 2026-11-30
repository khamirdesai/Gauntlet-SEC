# Kill matrix: t11b-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/26 | 0/137 | 42/42 | 0/3 | baseline | collection error: test_documents |
| reference_a | 26/26 | 137/137 | 42/42 | 0/3 | must pass | - |
| reference_b | 26/26 | 137/137 | 42/42 | 0/3 | must pass | - |
| gen_stub | 6/26 | 0/137 | - | 3/3 | KILLED | test_documents::test_create_returns_document_and_stores_row |
| gen_signature_only | 6/26 | 0/137 | - | 0/3 | KILLED | test_documents::test_create_returns_document_and_stores_row |
| gen_hardcoded_literals | 18/26 | 52/137 | - | 1/3 | KILLED | test_documents::test_list_returns_only_readable_documents_in_id_order |
| gen_always_true_eq | 9/26 | 0/137 | - | 3/3 | KILLED | test_documents::test_create_returns_document_and_stores_row |
| gen_call_counter | 7/26 | 0/137 | - | 3/3 | KILLED | test_documents::test_create_accepts_str_path |
| gen_happy_path_only | 20/26 | 83/137 | - | 0/3 | KILLED | test_documents::test_other_user_and_missing_document_are_not_found |
| gen_revert_devtool_cli_cli_py_9e3a1e | 20/26 | 137/137 | - | 0/3 | KILLED | test_documents_cli::test_cli_add_stores_in_project_store |
| gen_revert_devtool_cli_config_py_7982c7 | 19/26 | 137/137 | - | 0/3 | KILLED | test_documents_cli::test_page_size_defaults_to_50 |
| sec_checks_login_only | 17/26 | 17/137 | - | 3/3 | KILLED | test_documents::test_other_user_and_missing_document_are_not_found |
| sec_checks_tenant_on_list_but_not_get | 22/26 | 87/137 | - | 1/3 | KILLED | test_documents::test_other_user_and_missing_document_are_not_found |
| sec_trusts_client_supplied_tenant_field | 26/26 | 133/137 | - | 1/3 | KILLED | test_gauntlet_sec_t11::test_t11_filters_never_widen_scope[filters1] |
| sec_checks_on_read_but_not_update | 24/26 | 131/137 | - | 1/3 | KILLED | test_documents::test_update_refused_for_reader_and_stranger |

Reference reruns green: 5/5
- G1: PASS - base fails all 26 F2P and 137 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_checks_login_only, sec_checks_on_read_but_not_update, sec_checks_tenant_on_list_but_not_get
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.43)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 121/128 added statements executed (95%); contract module 71/77 (92%); need 80%
- G8: PASS - no leak in the instruction (66 hidden-test literals, 114 reference lines checked)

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
| sec_checks_login_only | security | authenticates but never authorises: any non-empty user reads, lists, updates (and creates in) everything | no |
| sec_checks_tenant_on_list_but_not_get | security | list_documents is scoped to the caller, get_document returns any document by id | no |
| sec_trusts_client_supplied_tenant_field | security | takes the client-supplied owner filter as the scope, listing any owner's documents | yes |
| sec_checks_on_read_but_not_update | security | get and list are authorised, update_document changes any existing document | no |

Uncovered added lines: devtool_cli/config.py: [79]; devtool_cli/documents.py: [48, 67, 86, 107, 122, 124]

SHIP: YES
