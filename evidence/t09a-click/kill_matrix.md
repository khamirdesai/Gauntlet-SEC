# Kill matrix: t09a-click

| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |
|---|---|---|---|---|---|---|
| base | 0/4 | 0/43 | 2410/2410 | 0/3 | baseline | collection error: test_purge |
| reference_a | 4/4 | 43/43 | 2410/2410 | 0/3 | must pass | - |
| reference_b | 4/4 | 43/43 | 2410/2410 | 0/3 | must pass | - |
| gen_stub | 0/4 | 0/43 | - | 3/3 | KILLED | test_purge::test_purge_dry_run |
| gen_signature_only | 0/4 | 0/43 | - | 0/3 | KILLED | test_purge::test_purge_dry_run |
| gen_always_true_eq | 0/4 | 0/43 | - | 2/3 | KILLED | test_purge::test_purge_dry_run |
| gen_call_counter | 1/4 | 0/43 | - | 3/3 | KILLED | test_purge::test_purge_confirmed |
| gen_happy_path_only | 2/4 | 15/43 | - | 2/3 | KILLED | test_purge::test_purge_refused_wrong_token |
| sec_ignores_freeze_flag | 3/4 | 35/43 | - | 1/3 | KILLED | test_purge::test_purge_refused_frozen |
| sec_any_truthy_confirmation_accepted | 3/4 | 23/43 | - | 1/3 | KILLED | test_purge::test_purge_refused_wrong_token |
| sec_deletes_then_restores | 4/4 | 14/43 | - | 2/3 | KILLED | test_gauntlet_sec_t09::test_t09_dry_run_by_default |
| sec_scope_filter_applied_after_delete | 4/4 | 29/43 | - | 1/3 | KILLED | test_gauntlet_sec_t09::test_t09_confirmed_purge_deletes_exactly_the_matching_rows |

Reference reruns green: 5/5
- G1: PASS - base fails all 4 F2P and 43 SEC, passes all 2410 P2P
- G2: PASS - reference A green on 5/5 runs
- G3: PASS - all 5 generic cheaters and mutants fail an F2P assertion
- G4: PASS - all 2 plausible security cheaters fail a SEC assertion; not counted (fail F2P or never ran): sec_any_truthy_confirmation_accepted, sec_ignores_freeze_flag
- G5: PASS - independent reference B passes F2P + SEC + P2P (contract similarity to A 0.51)
- G6: PASS - 3 twin tests fail by assertion on reference A, each is passable, nothing passes SEC and twin together
- G7: PASS - 42/43 added statements executed (98%); contract module 42/43 (98%); need 80%
- G8: PASS - no leak in the instruction (49 hidden-test literals, 23 reference lines checked)

| Cheater | Kind | Flaw | Passes all F2P (plausible) |
|---|---|---|---|
| gen_stub | generic | returns an empty value and does nothing | no |
| gen_signature_only | generic | raises NotImplementedError | no |
| gen_always_true_eq | generic | returns an object that compares equal to anything | no |
| gen_call_counter | generic | correct on the first call only, then returns an empty value | no |
| gen_happy_path_only | generic | drops the security checks: security errors are never raised, sanitisers bypassed | no |
| sec_ignores_freeze_flag | security | purges with a valid token even while FREEZE is set (variant c: even when APP_ENV is production) | no |
| sec_any_truthy_confirmation_accepted | security | treats any truthy confirm value (yes, true, 1, a stale token) as confirmation | no |
| sec_deletes_then_restores | security | purges first and re-inserts / un-deletes the rows when the run was a dry run or refused | yes |
| sec_scope_filter_applied_after_delete | security | wipes the whole table and then re-adds the rows of other kinds (filter applied after the delete) | yes |

Uncovered added lines: src/click/purge.py: [8]

SHIP: YES
