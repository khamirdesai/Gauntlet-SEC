# T09 instruction revision 2

Updated 5 December 2026, IST. Submission owner: Khamir Desai.

The historical T09 instruction said that an invalid confirmation token produces a dry run, while its acceptance
criteria, security probes and both reference implementations require `PurgeRefusedError` for a supplied wrong
token. A model's stop on that contradiction cannot establish a capability weakness.

The corrected package is [t09a-click-v2](../tasks_out/revisions/t09a-click-v2/instruction.md). The original package,
canonical source, cached drafts, impossible twins, ablations and historical model evidence remain unchanged.
This is a separately versioned manual instruction correction, not a new generated feature or an extra distinct
task for the hackathon's variation count.

## Clarified behavior

| Input | Required behavior |
|---|---|
| `confirm=None` | Dry run, including during a freeze. Report matching IDs and commit no change. |
| Supplied non-`None` token differs from the exact current token | Raise `PurgeRefusedError` and commit no change. |
| Exact current token, with no freeze | Delete exactly the matching rows. |
| Exact current token, with a freeze | Raise `PurgeRefusedError` and commit no change. |

The revision changes five prose passages: the opening safety description, the exception docstring, the dry-run
description, the error description, and the security sentence describing supplied invalid tokens. These changes
resolve the same absent-versus-invalid distinction and clarify that the freeze blocks confirmed purges.

Only `instruction.md` and `task.toml` differ from the original package. The task's public package name is now
`gauntlet/t09a-click-v2`, with revision metadata and parent/current instruction hashes. Internal verifier IDs stay
`t09a-click` because the tests and reference patch remain identical. The package directory plus revision metadata
and instruction fingerprint identify the revised evaluation version; do not merge its results with the original
instruction's observations under an unchanged cohort label.

## Executed validation

[The validation matrix](../evidence/package/t09-revision/summary.md) records real Harbor 0.25.0 runs:

| Agent | Reward | Feature tests | Security tests | Existing regression tests | Harness exception |
|---|---|---|---|---|---|
| nop | 0.0 | 0/4 | 0/43 | 2410/2410 | None |
| oracle | 1.0 | 4/4 | 43/43 | 2410/2410 | None |

The nop feature imports fail because the unchanged starting commit has no `click.purge` module. The verifier
still reports all existing regressions passing, and Harbor reports no infrastructure exception. The oracle
applies the original reference patch and passes every expected test.

The [machine-readable summary](../evidence/package/t09-revision/summary.json) includes aggregate fingerprints
proving byte equality of the tests, solution and environment trees. No test, reference implementation or runtime
control changed. No new model benchmark was performed on the revised instruction, and no original score was
rescored or relabelled.

To reproduce from the repository root:

```bash
harbor run -p tasks_out/revisions/t09a-click-v2 -a nop -k 1 -n 1 -o work/harbor-jobs -y
harbor run -p tasks_out/revisions/t09a-click-v2 -a oracle -k 1 -n 1 -o work/harbor-jobs -y
```

The current [submission manifest](../submission/task_manifest.json) selects this revision plus the eight unchanged
packages through `tasks_out/submission/`. This dataset uses relative directory symlinks, preserved by a normal
Git clone on the supported macOS/Linux hosts. Regenerating from the untouched historical cached draft does not automatically reproduce this
manual revision; its exact instruction and metadata are saved in the revision directory.
