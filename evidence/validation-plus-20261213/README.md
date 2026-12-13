# Validation follow-up · 13 December 2026

Submission owner Khamir Desai · Team member Daksh Rathod. OpenAI coding assistance supported implementation and analysis. These follow-up results leave the submitted evidence intact.

## One additional requirement under an expanded test mapping

The [original audit](../extension-20261213/) reports 65/77. The earlier description of T07-R04 missed that the December 8 calibration ran both the parent and extended packages. The [new replay](literal.json) uses the unchanged selection-v7 parent. It adds existing empty-brace and nested-brace assertions to the clause mapping. Both references passed. The archived edit passed 31 feature and 2,434 regression tests and failed both literal-argument checks. This gives **66/77 under the supplemental mapping**, with 11 open. This is post-hoc analysis of an already known edit. The original mapping and prospective rejection rate remain unchanged.

To replay on the original image host, run `.venv/bin/python -m scripts.replay_literal_contract`. The driver checks source and package fingerprints. It requires the archived local image IDs.

## Four-key bounded sweep

[Raw counts](sweep.json) cover all 14 missing-key policy and limit combinations. The [sweep](../../scripts/projection_sweep.py) enumerates sequences from four keys representing a present value, a literal dotted key with null, an empty key with false, and an absent field. It compares outputs to a separate expected-value calculation, then adds an unrelated field and checks invariance. Each implementation saw 232,998 policy-specific vectors, with no in-limit mismatches. Both references rejected all 42 over-limit probes apiece. The missing-limit control rejected zero. Repeated vectors across limits are counted per setting. This is a finite C++ check, separate from the ten Harbor runs at limit four.

Build the image using the [pilot Dockerfile](../projection-pilot-20261213/Dockerfile) and upstream.pack from an exported projection task. Tag it gauntlet-projection-check:v1 and run `.venv/bin/python -m scripts.projection_sweep`.

## Hosted controls

[Compare three seed-17 policies](https://khamirdesai.github.io/Gauntlet-SEC/prototype/hosted.html). All twelve controls ran on GitHub-hosted Linux. The downloadable archives and reports are static copies. Fresh guest Docker requests still depend on the temporary tunnel. Authorized GitHub users can run the hosted workflow in their own fork.

## Model pilot

[Protocol and receipts](../projection-pilot-20261213/). The 7B model completed one task attempt fully, returned four partial results and one missing count. The 14B model produced two full passes, one partial result and three missing counts. All full passes were on the preserve policy. The four missing results exited with status 1. The driver retained no final diagnostic stderr, so these remain unscored. Some completions repeat by hash. These are repeated observations of one family, with no statistical ranking or claim of general capability.
