# Kill matrix: t07a-notes-web

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/31 | 0/172 | 38/38 | 0/2 | baseline | test_automation_routes::test_config_defaults |
| reference_a | 31/31 | 172/172 | 38/38 | 0/2 | must pass | - |
| reference_b | 31/31 | 172/172 | 38/38 | 0/2 | must pass | - |
| gen_stub | 3/31 | 3/172 | - | 2/2 | KILLED | test_automation_hook::test_metadata_fields_become_single_arguments |
| gen_signature_only | 3/31 | 3/172 | - | 0/2 | KILLED | test_automation_hook::test_metadata_fields_become_single_arguments |
| gen_always_true_eq | 3/31 | 0/172 | - | 2/2 | KILLED | test_automation_hook::test_metadata_fields_become_single_arguments |
| gen_call_counter | 4/31 | 3/172 | - | 2/2 | KILLED | test_automation_hook::test_non_placeholder_elements_are_literal |
| gen_happy_path_only | 18/31 | 141/172 | - | 0/2 | KILLED | test_automation_hook::test_unknown_hook_is_refused_before_running[Mark] |
| gen_revert_notes_web_config_py_14728c | 16/31 | 172/172 | - | 0/2 | KILLED | test_automation_routes::test_config_defaults |
| gen_revert_notes_web_db_py_75594f | 16/31 | 172/172 | - | 0/2 | KILLED | test_automation_routes::test_no_hook_runs_with_default_config |
| gen_revert_notes_web_notes_py_8ca1e5 | 15/31 | 172/172 | - | 0/2 | KILLED | test_automation_routes::test_no_hook_runs_with_default_config |
| sec_shlex_quote_on_some_fields_only | 31/31 | 97/172 | - | 1/2 | KILLED | test_gauntlet_sec_t07::test_t07_separator_payloads_run_nothing[x; touch CANARY;-branch] |
| sec_shell_true_with_a_character_blacklist | 31/31 | 148/172 | - | 1/2 | KILLED | test_gauntlet_sec_t07::test_t07_separator_payloads_run_nothing[x" ; touch CANARY ; "-title] |
| sec_prefix_allowlist_startswith | 27/31 | 158/172 | - | 1/2 | KILLED | test_automation_hook::test_unknown_hook_is_refused_before_running[mark ] |
| sec_escapes_but_not_newline | 30/31 | 149/172 | - | 1/2 | KILLED | test_automation_routes::test_multiline_body_is_one_argument |

Reference reruns green: 5/5
- G1: PASS - base fails all 31 F2P and 172 SEC, passes all 38 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 8 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_escapes_but_not_newline, sec_prefix_allowlist_startswith
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.46)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 71/75 added statements executed (95%); contract module 44/47 (94%); need 80%
- G8: PASS - no leak in the instruction (149 hidden-test literals, 59 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| gen_revert_notes_web_config_py_14728c | generic | reference A without its change to notes_web/config.py | no |
| gen_revert_notes_web_db_py_75594f | generic | reference A without its change to notes_web/db.py | no |
| gen_revert_notes_web_notes_py_8ca1e5 | generic | reference A without its change to notes_web/notes.py | no |
| sec_shlex_quote_on_some_fields_only | security | runs a shell command line and shlex-quotes free-text fields only; identifier-looking fields (branch, author, ref, sha, pr, label, ...) are inserted raw (variant c: into HOOK_<FIELD>=... assignments) | yes |
| sec_shell_true_with_a_character_blacklist | security | runs a shell command line with each value in double quotes after backslash-escaping the blacklisted characters (backslash, $ and backtick) but not the double quote itself, so a double quote in a value closes the quotes and breaks out | yes |
| sec_prefix_allowlist_startswith | security | accepts any hook name (variant b: also any subcommand) that starts with an allowed one, so 'notify && ...' or 'comment; ...' passes the allowlist | no |
| sec_escapes_but_not_newline | security | runs a shell command line with shell metacharacters backslash-escaped, but a newline in a value still ends the command and starts a new one | no |

Uncovered added lines: notes_web/automation.py: [33, 36, 69]; notes_web/notes.py: [193]

SHIP: YES
