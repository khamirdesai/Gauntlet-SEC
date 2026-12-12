# Cross-repository extension · 13 December 2026

Submission owner Khamir Desai · Team member Daksh Rathod

This post-submission work leaves the ten selected Click packages and all historical observations unchanged. OpenAI coding assistance was used for implementation and analysis. The only new inference is the separate local cohort below.

## A feature can pass while an input limit fails

[JsonCpp 1.9.8](https://github.com/open-source-parsers/jsoncpp/tree/8519b8381f3c741ad1421f88237b1deda0b11412) is the second upstream repository. The [generator](../../scripts/jsoncpp_factory.py) verifies the clone, commit and tree, packages a Git pack, and generates C++17 header tasks with expected outputs from a Python data model. Two policies and seven request limits yield 14 settings. The [Harbor controls](controls.json) cover both policies at limit four. These are two variants of one new procedural family. Both algorithms are project-authored.

| Control per policy | Feature /12 | Boundary /8 | Upstream /127 | Reward |
|---|---:|---:|---:|---:|
| Unmodified source | absent | absent | 127 | 0 |
| Direct lookup | 12 | 8 | 127 | 1 |
| Member scan | 12 | 8 | 127 | 1 |
| Missing limit | 12 | 5 | 127 | 0 |
| Other policy | 9 | 8 | 127 | 0 |

Run `.venv/bin/python -m scripts.jsoncpp_factory work/new-projection-run` with Docker and Harbor 0.25.0. Use a new destination. Add `--mode preserve --limit 6` to generate a single package. These controls test a bounded feature contract. They do not establish resistance to intentional grader tampering.

## Matched single-turn generation

[Protocol frozen before inference](https://github.com/khamirdesai/Gauntlet-SEC/commit/67e9b89) · [54 receipts](../matched-local-v1-20261212/) · [Driver](../../scripts/matched_local.py)

Qwen2.5-Coder Instruct Q4_K_M, llama.cpp build 11429, three seeds per task on nine Click families. Answers received no tests, solutions or earlier outcomes. A mechanical verifier scored the response without a model label. Append-only integration, partial source context and 2,048 output tokens limit these small related models. No tool loop or human blind review.

| Size | Scheduled | Scored | At least one feature check passed | Fully solved | Token limit |
|---|---:|---:|---:|---:|---:|
| 1.5B | 27 | 26 | 7 | 0 | 7 |
| 3B | 27 | 27 | 16 | 0 | 4 |

T02 seed 131 at 1.5B returned no usable verifier report. Excluded from scoring. The 23 partial attempts do not count as solves. Zero full solves limits discrimination. These data cannot support a frontier ranking. Receipts retain hashes and counts, not generated source.

## Five surviving edits

[Prospective observations](../prospective-source-only-20261206/) remain 17 rejections from 22 edits. [Earlier calibration](../gap-calibration-v2-20261208/summary.json) rejected the mapping-key and placeholder edits under follow-up checks. Only the mapping-key edit newly failed relative to that calibration's parent.

[Offline diagnostics](diagnostics.json) used the original local image IDs and [fixed probes](../../scripts/review_boundaries.py). At exactly zero remaining time, T03 requested a connection instead of raising the required timeout. A stub stopped it before I/O. At the numeric upper boundary both T03 versions rejected input via different exception classes. T05 kept an empty collection one level deeper. The latter two observations alone do not establish safety failures. These private helper checks earn no strict witness credit.

## Twelve open requirements

[Prior replay](../final-witness-replay-20261206/summary.json) identified 64 clauses. [Targeted follow-up](../targeted-gap-extension-20261206/summary.json) added T02-R01. The table records checks linked by the [original mapping](../requirements-20261205/summary.json). A strict witness still needs passing feature and regression suites, a linked assertion failure and passing controls.

| Clause | Linked tests | Remaining isolation question |
|---|---:|---|
| T02-R03 | 19 | Can format syntax be isolated from ordinary placeholder validation? |
| T02-R05 | 28 | Do inserted values remain literal on a second render boundary? |
| T02-R06 | 2 | Does HTML handling agree for converted and native strings? |
| T02-R08 | 24 | Is surrounding text preserved independently of field parsing? |
| T03-R06 | 1 | Can redirect count be isolated from destination policy? |
| T03-R08 | 3 | The prior scheme fixture also failed feature checks. |
| T04-R09 | 3 | The earlier symlink fixture also failed feature checks. |
| T05-R06 | 2 | Is sink field selection independent of message formatting? |
| T06-R06 | 2 | Is the import constraint checked separately from install correctness? |
| T07-R04 | 1 | Follow-up evidence uses a different verifier revision. |
| T07-R05 | 6 | Can absent and case-mismatched names be isolated? |
| T07-R08 | 4 | Can argument transport be tested independently of expansion? |

## Hosted verification

[GitHub-hosted run](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/48998465128) · [retained report](github-controls.json)

The canonical Click policy at seed 42 passed all five admission gates on a hosted Linux machine. Run the Hosted Harbor controls workflow on a fork with Actions enabled, or on the main repository with write access. Supply a seed from 0 to 999 and select a policy. Download hosted-controls for the report and package. Browser checks remain public. Direct guest Docker requests still use the optional owner tunnel.
