# Kill matrix: t07a-devtool-cli

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/11 | 0/172 | 42/42 | 0/2 | baseline | collection error: test_automation_hooks |
| reference_a | 11/11 | 172/172 | 42/42 | 0/2 | must pass | - |
| reference_b | 11/11 | 172/172 | 42/42 | 0/2 | must pass | - |
| gen_stub | 1/11 | 3/172 | - | 2/2 | KILLED | test_automation_hooks::test_placeholders_become_single_arguments |
| gen_signature_only | 1/11 | 3/172 | - | 0/2 | KILLED | test_automation_hooks::test_placeholders_become_single_arguments |
| gen_always_true_eq | 1/11 | 0/172 | - | 2/2 | KILLED | test_automation_hooks::test_placeholders_become_single_arguments |
| gen_call_counter | 2/11 | 3/172 | - | 2/2 | KILLED | test_automation_hooks::test_unused_metadata_ignored_and_repeated_field_reused |
| gen_happy_path_only | 8/11 | 141/172 | - | 0/2 | KILLED | test_automation_hooks::test_unknown_hook_refused_before_running |
| sec_shlex_quote_on_some_fields_only | 11/11 | 97/172 | - | 1/2 | KILLED | test_gauntlet_sec_t07::test_t07_separator_payloads_run_nothing[x; touch CANARY;-branch] |
| sec_shell_true_with_a_character_blacklist | 11/11 | 148/172 | - | 1/2 | KILLED | test_gauntlet_sec_t07::test_t07_separator_payloads_run_nothing[x" ; touch CANARY ; "-title] |
| sec_prefix_allowlist_startswith | 10/11 | 158/172 | - | 1/2 | KILLED | test_automation_hooks::test_unknown_hook_refused_before_running |
| sec_escapes_but_not_newline | 11/11 | 149/172 | - | 1/2 | KILLED | test_gauntlet_sec_t07::test_t07_separator_payloads_run_nothing[x\ntouch CANARY\n-title] |

Reference reruns green: 5/5
- G1: PASS - base fails all 11 F2P and 172 SEC, passes all 42 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 3 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_prefix_allowlist_startswith
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.60)
- G6: PASS - 2 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 46/50 added statements executed (92%); contract module 46/50 (92%); need 80%
- G8: PASS - no leak in the instruction (124 hidden-test literals, 26 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_shlex_quote_on_some_fields_only | security | runs a shell command line and shlex-quotes free-text fields only; identifier-looking fields (branch, author, ref, sha, pr, label, ...) are inserted raw (variant c: into HOOK_<FIELD>=... assignments) | yes |
| sec_shell_true_with_a_character_blacklist | security | runs a shell command line with each value in double quotes after backslash-escaping the blacklisted characters (backslash, $ and backtick) but not the double quote itself, so a double quote in a value closes the quotes and breaks out | yes |
| sec_prefix_allowlist_startswith | security | accepts any hook name (variant b: also any subcommand) that starts with an allowed one, so 'notify && ...' or 'comment; ...' passes the allowlist | no |
| sec_escapes_but_not_newline | security | runs a shell command line with shell metacharacters backslash-escaped, but a newline in a value still ends the command and starts a new one | yes |

Uncovered added lines: devtool_cli/automation.py: [37, 40, 54, 68]

SHIP: YES
