# Generator contract v2 — post-submission work

Team: Gauntlet-SEC. Submission owner: Khamir Desai. Member: Daksh Rathod.

This work was performed on **7 December 2026 IST**, after the December 6 submission cutoff. Commits retain
their actual author and committer dates. It is not presented as work completed before the cutoff. The prior
code snapshot is `6d3b95afa6884042157444c577bd2c9244e2183e`; the earlier releases, task versions, failed
generation attempts and model observations remain unchanged.

## Problem and changes

Recorded fresh attempts rejected malformed patches, eager imports that violate Click's import budget, and
references that disagree on the artifact-content contract. Version 2 is opt-in through
`GAUNTLET_GENERATOR_CONTRACT_VERSION=2`:

- A model may return complete Python files in `reference_files`. A deterministic serializer builds the patch;
  the same path, protected-file, contract-symbol and executable admission checks still apply. It does not
  invent missing code or repair a model's implementation.
- A non-executing AST preflight follows eager package imports and compares their delta with Click's existing
  import allowlist. It ignores function-local/type-checking imports. It is conservative and incomplete for
  dynamic imports; the actual upstream test and full Docker matrix remain authoritative.
- The public T01 instruction explicitly clarifies that text-protocol and plain-data pickles remain unsupported
  even when a permissive CSV reader could produce rows. Reference B receives that public instruction, never
  reference A or its tests. Existing task packages and probe requirements are not rewritten.
- Version-2 requests have separate cache identities. Version 1 retains its prompts and remains the default.
  The parser also fixes a local-variable shadowing defect so the checked draft's raw field retains the original
  model response; historical raw response caches remain intact.
- Provider retries are configurable. The new driver bounds requests and elapsed generation time and saves
  successful responses, failures, usage and validation records in a new dated cohort.

No G1–G8 acceptance criterion, regression denominator, reference-rerun count or coverage threshold is weakened.
Authoring assistance is an AI tool, not a human collaborator or an additional completed model benchmark.

## Frozen fresh-attempt protocol

Run `python -m scripts.fresh_generator_v2` using an already configured local Gemini credential. Do not paste
credentials into logs or command lines. The driver refuses existing output paths and uncommitted authoring
code. It records its actual start/end times and the exact source commit before asking a provider.

- Preserve the original extension selection seed `20261223`, two plans from T01/T05, with no outcome-based
  selection of easier tasks.
- Fresh empty response and validation caches; no historical outputs are copied.
- Draft A: `gemini-3.5-flash`; independent B: `gemini-3.1-flash-lite`.
- At most 24 uncached requests, two provider attempts/request, 120 seconds/request and 45 minutes generation
  budget checked before model calls; at most three repair rounds/plan.
- Keep five reference-A reruns, 80% minimum coverage and all existing admission gates. Reuse only the verified
  pristine baseline image/profile with 2,434 regressions.
- Preserve every attempted plan and rejected draft. A shipped source still needs separately recorded Harbor
  nop/oracle calibration before it can be advertised as a new containerized task package.

The recorded model IDs are drafting roles, not coding-agent benchmark results. Acceptance rate, usage, time
and failures will be reported after execution. No fresh acceptance is claimed in this protocol document.

## Verification

Focused drafter tests include full-file round-tripping, path/symlink protection, A/B protected-file checks,
version/cache separation and import-budget checks that never execute generated source. The live attempt is
distinct from unit tests, historical replay, task controls and coding-model evaluation.

## First fresh result and exact-edit follow-up

At source commit `07114cae96329fc1798e7db70a9c63fe6ed74dc7`, the first v2 attempt completed **0/2 accepted**,
with twelve uncached responses in 335.885 seconds. Both plans are retained under
`evidence/generator-v2-live-20261207/`. Invalid JSON and import-budget failures consumed repair rounds;
the final full-file outputs omitted existing Click code and failed reference/regression checks. These are
rejected task drafts, not successful coding-model benchmarks.

The follow-up retains the same seed, two-plan selection, models, empty-cache policy and gate thresholds.
Its authoring format revision is explicitly **v2.1**:

- `reference_edits` supplies exact old/new replacements for existing Python files. Every old string must
  match exactly once; ambiguous or missing context is rejected. `reference_files` still supplies new complete
  modules. The resulting canonical patch goes through the unchanged checks.
- A full-file replacement that omits existing functions/classes/methods is rejected before Docker execution.
- V2 can normalize raw control characters and invalid JSON backslash escapes inside strings while preserving
  their literal contents. Missing quotes/braces, truncated output and extra prose are not guessed or repaired.
  Original provider text remains saved. Version 1's JSON parser stays strict.
- Raw provider response bodies are saved separately, including unusable completions; authentication headers
  and credential values are never written.

The follow-up uses a separate `generator-v2-edit-live-20261207` cohort and source commit. It is not a replay
or a replacement for the rejected first attempt. New success must be established by execution.

## Source-context continuation (v2.2)

The v2.1 primary-credential attempt retained one statically rejected plan and one provider-quota error.
The second configured credential completed two statically rejected plans. Their separate output directories
are `evidence/generator-v2-edit-live-20261207/` and `evidence/generator-v2-edit-key2-live-20261207/`.
Neither accepted a task. A provider error is not a model benchmark result.

The recurring exact-edit error was reconstructed context that did not match the actual Click source. V2.2
returns a short, numbered excerpt of the closest actual source as diagnostic feedback. It still refuses the
edit and does not automatically choose or apply an approximate replacement. A new regression test verifies
that failed edits leave the source unchanged. A separate test verifies that later provider failures preserve
earlier rejection history rather than replacing the whole task history.

One explicitly labeled continuation may reuse the second-credential response cache and regenerate only
requests whose repair feedback changed. Its protocol records every parent response hash, the reused/new-call
counts and a fresh empty validation cache. It is a continuation of the same two selected plans, not an
independent fresh-generation sample. Admission gates and package controls remain unchanged.

## Preserved admission proof and final bounded repair

The saved v7 admission audit originally compared its validator digest with the current pipeline bytes.
That correctly detected a change, but could not distinguish historical proof reproduction from current
validation. A new companion pin archives the exact 47 Git-blob inputs from
`6d3b95afa6884042157444c577bd2c9244e2183e`. Their digest matches the ORIGINAL v7 admission binding. The audit
checks every archived blob against immutable Git objects and that bound digest. It does not rerun, rewrite or
relabel the old proof as current validation. Tests reject archive tampering, changed settings and changed
file scope. The original v7 admission files are unchanged. Historical factory replay remains tied to its
original source pin and should be reproduced in the corresponding pinned checkout.

The source-context continuation accepted zero tasks. Its T01b draft reached the Docker matrix and passed
G1/G3/G4/G6/G7/G8, but both references failed G2/G5 security checks. This is progress in reaching validation,
not an accepted task. The logging variant still failed static edit matching.

A repair-loop defect was identified: when G2 and G5 failed together, only a FIRST failing G5 advanced the
independent-B attempt counter. The fix advances B after ANY G5 failure, retaining its instruction-only input
and independent cache identity. A regression test covers the combined-failure case.

The final declared continuation permits four repair rounds (one additional round), uses the same two plans,
seed and models, and reuses only the named source-context response cache. Its extra repair budget is explicit;
it is an adaptive continuation, not an independent experiment. No admission threshold is lowered. Its new
output directory is `evidence/generator-v2-final-continuation-20261207/`.


## Final recorded outcome

The final continuation completed at 00:26:40 UTC on 7 December 2026 (05:56:40 IST), at source
`000d1ab43c564310d0651276ec39637a124e0e88`. It accepted **0/2 plans**, with four new model responses,
ten cached responses and 104.146 seconds elapsed. These are task-authoring attempts, not coding-agent scores.

| Attempt/cohort | New responses | Cached responses | Accepted plans | Outcome |
| --- | ---: | ---: | ---: | --- |
| v2 initial | 12 | 0 | 0/2 | Invalid JSON, import/regression failures |
| v2.1 primary credential | 5 | 0 | 0/2 | Static rejection and provider quota error |
| v2.1 second credential | 8 | 0 | 0/2 | Exact-edit context rejection |
| v2.2 continuation | 6 | 4 | 0/2 | T01b failed both references; T05c static rejection |
| Final continuation | 4 | 10 | 0/2 | T01b missing valid independent B; T05c static rejection |

The continuations reuse prior responses and are not independent samples. The primary-credential run made
six uncached requests but received only five completed responses; the quota error is retained separately.

In the final T01b round, reference A passed its checks, but G5 rejected the missing valid independent
reference B. The recorded matrix had 6 F2P tests, 42 security tests, 2,434 regressions, two twin tests,
88.6% coverage and 7/7 generic mutants killed. The aggregate reports 4/4 security mutants rejected;
G4 counts three plausible security cheaters killed by security assertions, while the extension-only
cheater fails F2P and is excluded from that security-specific count. Those counts do not override the failed
G5 gate. No new task package was admitted, and no new Harbor task success or model benchmark is claimed.
The submitted deck/video and historical benchmark cohorts remain unchanged.

Focused verification passed **156 tests**, with eight Docker/slow tests deselected. The saved-release audit
also passed with the explicitly archived historical source identity. Full GitHub CI is tracked separately
at [run 47722244174](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47722244174).

The practical remaining gap is reliable autonomous task authoring: valid independent references and exact
edits on large upstream files. More repair rounds alone have not established that capability. The bounded
experiment is complete; rejected drafts remain available for inspection rather than being hidden or shipped.


## Final GitHub verification

[CI run 47722244174](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47722244174) passed on exact
source `000d1ab43c564310d0651276ec39637a124e0e88`: **1,802 passed, 5 deselected**, all package/evidence audits
passed, and **20/20 fresh Harbor controls** passed for the ten existing selected tasks. The
[dated receipt and raw evidence](../evidence/generator-v2-ci-20261207/README.md) distinguish those controls
from new task generation and model evaluation. Later commits add evidence/documentation only.
