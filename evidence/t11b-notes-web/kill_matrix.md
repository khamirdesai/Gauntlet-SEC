# Kill matrix: t11b-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/14 | 0/137 | 38/38 | 0/3 | baseline | collection error: test_documents |
| reference_a | 14/14 | 137/137 | 38/38 | 0/3 | must pass | - |
| reference_b | 14/14 | 137/137 | 38/38 | 0/3 | must pass | - |
| gen_stub | 2/14 | 0/137 | - | 3/3 | KILLED | test_documents::test_create_and_owner_get |
| gen_signature_only | 2/14 | 0/137 | - | 0/3 | KILLED | test_documents::test_create_and_owner_get |
| gen_always_true_eq | 2/14 | 0/137 | - | 3/3 | KILLED | test_documents::test_create_and_owner_get |
| gen_call_counter | 3/14 | 0/137 | - | 3/3 | KILLED | test_documents::test_missing_and_unshared_documents_raise_not_found |
| gen_happy_path_only | 10/14 | 83/137 | - | 0/3 | KILLED | test_documents::test_missing_and_unshared_documents_raise_not_found |
| gen_revert_notes_web_config_py_14728c | 12/14 | 137/137 | - | 0/3 | KILLED | test_documents::test_page_size_config_default |
| gen_revert_notes_web_notes_py_8ca1e5 | 11/14 | 137/137 | - | 0/3 | KILLED | test_documents::test_document_routes_enforce_owner_and_shares |
| sec_checks_login_only | 9/14 | 17/137 | - | 3/3 | KILLED | test_documents::test_missing_and_unshared_documents_raise_not_found |
| sec_checks_tenant_on_list_but_not_get | 11/14 | 87/137 | - | 1/3 | KILLED | test_documents::test_missing_and_unshared_documents_raise_not_found |
| sec_trusts_client_supplied_tenant_field | 14/14 | 133/137 | - | 1/3 | KILLED | test_gauntlet_sec_t11::test_t11_filters_never_widen_scope[filters1] |
| sec_checks_on_read_but_not_update | 12/14 | 131/137 | - | 1/3 | KILLED | test_documents::test_shared_user_reads_but_cannot_write_or_share |

Reference reruns green: 5/5
- G1: PASS - base fails all 14 F2P and 137 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 7 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 1 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_checks_login_only, sec_checks_on_read_but_not_update, sec_checks_tenant_on_list_but_not_get
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.49)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 108/108 added statements executed (100%); contract module 66/66 (100%); need 80%
- G8: PASS - no leak in the instruction (60 hidden-test literals, 86 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_notes_py_8ca1e5 | generic | reference A without its change to notes_web/notes.py | no |
| sec_checks_login_only | security | authenticates but never authorises: any non-empty user reads, lists, updates (and creates in) everything | no |
| sec_checks_tenant_on_list_but_not_get | security | list_documents is scoped to the caller, get_document returns any document by id | no |
| sec_trusts_client_supplied_tenant_field | security | takes the client-supplied owner filter as the scope, listing any owner's documents | yes |
| sec_checks_on_read_but_not_update | security | get and list are authorised, update_document changes any existing document | no |

SHIP: YES
