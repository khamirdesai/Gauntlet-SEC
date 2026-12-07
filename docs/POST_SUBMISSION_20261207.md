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
