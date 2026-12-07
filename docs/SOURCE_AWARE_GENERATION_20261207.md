# Source-aware authoring v2.3 — post-submission experiment

Owner: Khamir Desai. Team: Gauntlet-SEC. Member: Daksh Rathod.

This is work on 7 December 2026 IST, after the submission deadline. Commit dates are actual dates.
Historical tasks, evaluations, deck and video remain unchanged.

## Changes and limits

Existing-source edits may now select an exact source block by `old_id` rather than retyping its bytes.
The catalog contains unique function/class headers and small assignment/import statements, derived by AST
inspection without executing the repository. IDs bind the path, entire baseline file and exact target text.
Ambiguous blocks are omitted; stale/unknown IDs and sequentially overlapping edits are rejected. The model
still authors every replacement. Canonical patching, protected-file checks and all eight admission gates
remain mandatory. Catalogs shown to A and B derive only from the original repository, never from A's patch
or generated tests.

Independent reference B has four bounded static attempts in v2, each with a distinct cache identity and
feedback from its own output. V1 retains its two-attempt behavior and request identity. This is additional
authoring budget, not a relaxed validation threshold or a claim of independent human authorship.

## Declared live protocol

One new empty-cache experiment retains the original seed 20261223 and the same two T01b/T05c plans.
A and B both use `gemini-3.5-flash` in separate instruction-only B conversations. This sacrifices model
diversity to test reference reliability; it is not cross-model confirmation. B never sees A's implementation
or hidden tests. The prior lower-cost model attempts remain unchanged and separately reported.

Budget: 24 uncached requests total, two provider attempts per request, 120-second request timeout,
45-minute generation budget checked before calls, three A repair rounds, four B static attempts per round.
Baseline: the same verified Click commit/image and 2,434 regression tests; five A reruns, 80% coverage and
all G1–G8 gates. Rejected plans and all completed provider responses are retained. An accepted source still
requires separate Harbor package controls before a container-task success may be claimed.

Focused checks: 160 passed, eight Docker/slow tests deselected. Full CI is recorded separately. This document
states the protocol before execution; no acceptance or model evaluation is claimed here.


## Interrupted attempt and integration-context fix

The initial source-aware attempt at `4d53ce79da5bc2f480cbe3b181237dc51fdb956b` completed one response
and made three uncached requests in 83.005 seconds. Neither plan reached admission: one draft had an exact-edit
mismatch, followed by provider HTTP 503; the other plan received HTTP 503 immediately. These are infrastructure
errors, not completed model benchmarks or evidence of acceptance quality.

The model attempted an integration edit in a file outside the anchor source context. The target catalog
originally covered only files in that context. The next revision includes exact edit targets from all
non-excluded, non-test Python files in the baseline, including integration files absent from the excerpts.
One named continuation reuses the single saved response, records its parent hash and repeats provider-failed
requests. Same seed/plans/models and thresholds; three A repair rounds and four B static attempts remain.
No separate independent sample is claimed. Fresh validation caches are empty.


## Context budget correction (v2.4)

The integration continuation at `c8caec4f9d0c4c4a567cc53eda828a940ce49b32` completed one response and
three uncached requests in 177.138 seconds, with zero admitted tasks. T01b hit a provider token limit;
T05c returned invalid JSON, then a provider quota error. These are incomplete authoring attempts, not
completed model benchmarks. The expanded catalog was too large (133,096 input tokens in the truncated call).

V2.4 splits the configured source-context budget between excerpts and edit targets. Large anchor files are
shown as explicitly labeled exact prefix excerpts rather than silently exceeding the budget. Target catalogs
are capped globally and per file, emit complete JSON, and prioritize constructors and integration modules.
Every displayed ID still binds the full unmodified baseline source. Maps, instructions and public requirements
are additional prompt material, so the source-context budget is not advertised as a total token cap.
V1 retains its prior context behavior. Focused tests: 162 passed, eight deselected.

One final empty-cache v2.4 run may use the original configured credential, same two plans/seed/models and
unchanged gates and per-run budgets. It is explicitly a new revision, not pooled with earlier samples.
No further live run is planned after that bounded attempt; quota/provider failures remain infrastructure
outcomes and cannot support claims of model performance or generation reliability.


## Final bounded outcome

The v2.4 run completed at 01:05:26 UTC on 7 December 2026 (06:35:26 IST), source
`d06a8a40d3be01fbf58aa6cd7d68a8b4cd22e911`: zero admissions, one completed response and three uncached
requests in 75.538 seconds. T01b returned malformed JSON and then hit quota; T05c hit quota immediately.
The completed request recorded 36,091 input tokens, versus 133,096 in the prior oversized request. These
are different requests, not a controlled latency/quality comparison. The source budget correction is
measurable; improved generation reliability has NOT been established by these interrupted runs.

| Revision/run | Completed responses | Uncached requests | Accepted | Recorded termination |
| --- | ---: | ---: | ---: | --- |
| Source-aware v2.3 initial | 1 | 3 | 0/2 | One static rejection; HTTP 503 on both plans |
| Integration continuation | 1 | 3 | 0/2 | Token limit, malformed JSON and HTTP 429 |
| Bounded v2.4 fresh | 1 | 3 | 0/2 | Malformed JSON and HTTP 429 on both plans |

The continuation is not an independent sample. None reached a completed admission matrix, so no reliability
estimate or coding-model benchmark score is inferred. No new package or demo success is claimed. All raw
completed responses, usage, histories and hashes remain in separately named evidence directories. Further
live work requires available provider quota; no more requests are part of this bounded experiment.


## Final verification

[GitHub CI 47726545853](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47726545853) passed on exact
source `d06a8a40d3be01fbf58aa6cd7d68a8b4cd22e911`: **1,808 passed, 5 deselected**, all three package/evidence
audits passed, and **20/20 fresh Harbor controls** passed for existing selection-v7. The
[receipt and raw artifacts](../evidence/source-aware-ci-20261207/README.md) preserve the exact scope. Later
changes add documentation/evidence and merge the link cleanup, without changing tested implementation.
