# T09 instruction revision 2 validation

Harbor 0.25.0. Package: `tasks_out/revisions/t09a-click-v2`.
Baseline commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

| Agent | Reward | Feature checks | Security checks | Regressions | Harness exception |
|---|---|---|---|---|---|
| nop | 0.0 | 0/4 | 0/43 | 2410/2410 | None |
| oracle | 1.0 | 4/4 | 43/43 | 2410/2410 | None |

The untouched baseline lacks `click.purge`, so its feature/security imports fail as expected. The verifier report is present, all existing regressions pass, and Harbor records no harness exception. The zero reward is therefore the intended missing-feature baseline, not an environment failure.

Only `instruction.md` and `task.toml` differ from the parent package. Tests, oracle patch and environment are byte-for-byte identical, with aggregate tree fingerprints in `summary.json`. This revision clarifies the requirement and does not weaken any test. No model was evaluated on revision 2; original model results retain the original instruction.
