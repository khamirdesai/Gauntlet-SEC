# Judge-first prototype presentation — 8 December 2026

Owner: Khamir Desai. Member: Daksh Rathod.

The prototype now opens on an overview that explains the task factory before asking a reviewer to
interpret model tables. The original workspaces remain available through their existing deep links.

## A concrete opening exhibit

The T02 exhibit uses the preserved targeted-gap calibration records: both references pass 29/29 feature,
179/179 security and 2,434/2,434 regression assertions. The project-authored, post-hoc numeric interpreter
passes every feature and regression assertion but fails seven security assertions (172/179 pass).
Its retained source computes `49` for `{7*7}`; the contract requires expressions to remain data or be rejected.

Selecting a reference or changing the displayed scoring policy updates an **illustration using those
retained counts**. It does not run code, add model observations or establish an independent evaluation.
Feature-only scoring includes the regression gate, matching the project's functional metric. The security
counts remain visible when that scoring illustration would accept the fault. Original trial records and
the fault implementation are linked. The source-byte verification checks the exact copied original file
against the published digest; it is not an independent attestation.

`scripts/build_judge_overview.py` derives the exhibit from original trial rows and copies the source bytes
unchanged. It also derives the ten-task/nine-family corpus strip and twenty recorded release controls
from the manifest and CI receipt, checking that every task has its expected nop/oracle pair. Prototype
procedural cases and model observations are counted separately. The historical source files are not edited.

## A short review route

The guided review has three navigation steps: inspect the calibration exhibit, open the live factory,
then inspect and verify the original T02 Harbor package. It never submits a CPU job automatically and
does not mark a test as completed merely because a page was visited. The package workspace performs its
existing file and archive SHA-256 checks. Review links retain the selected step for direct navigation.

The overview maps the organizer's 25/25/20/15/15 weights to evidence destinations. These are rubric weights,
not scores awarded to the project. Live procedural CPU work, focused browser Python and recorded model
cohorts have separate descriptions and availability boundaries.

## Visual direction

The primary visual is the real calibration distinction: feature success beside security failure. The
introductory hierarchy, readable counts and quiet sequential review route replace the unexplained table
as the first screen. There is no automatic motion or media playback. IBM Plex Sans is self-hosted from a
pinned upstream commit with its license and file hashes under `docs/prototype/fonts/`. Original videos,
decks and model results remain preserved. The 95-second walkthrough predates the new overview.

The overview works at 320–1920 pixel widths and in phone landscape. Source failures show retry actions
and original evidence links; failed fetching never becomes an inferred success. The read-only review
route remains useful when the owner-hosted runner is unavailable. Fresh execution still requires the PC,
Docker and temporary HTTPS tunnel to remain online.

## Reproduce

```bash
.venv/bin/python -m scripts.build_judge_overview
python3 scripts/serve_prototype.py --port 8770
BASE_URL=http://localhost:8770/prototype/ node tests/browser/judge.cjs
```

The browser suite covers exact retained counts, both references, counterfactual scoring, source hashing,
tampered bytes, HTTP errors, retry, guided navigation, package verification and responsive layout. It
asserts zero POSTs. Existing application suites continue to cover the live API separately. No rank,
universal design-superiority claim or new scientific benchmark result follows from this presentation update.
