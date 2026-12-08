# Public demo and benchmark interface review — 8 December 2026

Submission owner: Khamir Desai. Team: Gauntlet-SEC; member: Daksh Rathod.

This review informs interface improvements. It is not an official score, a complete entrant roster or
proof that our project is first. Public metadata, rendered pages and limited read-only navigation were
inspected; no competitor CLI, authenticated service or paid model run was executed.

## Coverage

Current README/homepage discovery covered the previously assessed 37-project subset and four current
GitHub searches for Innodata-associated demo links. The resulting browser pass checked **33 URLs across
29 candidate repositories**, spanning both tracks and some associations whose event eligibility remains
unverified. Twenty-nine URLs returned HTTP 200, three returned 503 and one returned 404 in that pass.
HTTP 200 alone does not prove a backend works; a loading response does not prove a project is permanently
unavailable. Per-URL timestamps, URLs and outcomes are preserved in the [site receipt](../evidence/demo-review-20261208/sites.json).

[Discovery queries](../evidence/demo-review-20261208/discovery.json) ·
[Read-only interaction receipt](../evidence/demo-review-20261208/interactions.json)

## Useful observed patterns

| Public reference | What was inspected | Design implication for Gauntlet-SEC |
|---|---|---|
| [ARC Prize](https://arcprize.org/leaderboard) | Separate benchmark versions, chart filters and a result breakdown | Explicit result presentation views; preserve cohort boundaries rather than merge incompatible scores |
| [SWE-bench](https://www.swebench.com/) | Dense result table, model/agent context, checkboxes, comparisons and share/export controls | Put the usable table first; keep comparison/export actions close to the rows |
| [Terminal-Bench](https://www.tbench.ai/?version=2.0) | Benchmark-version context, task links and displayed uncertainty convention | Add optional descriptive interval whiskers, tied to retained counts and limitations |
| [LiveCodeBench](https://livecodebench.github.io/leaderboard.html) | Benchmark controls and difficulty breakdown | Provide task-family outcomes as a first-class presentation rather than a buried table |
| [Click Task Factory Console](https://iamrahul823.github.io/click-task-factory/) | Recorded run overview, stage timeline and task links | Label execution provenance prominently and make actual package components inspectable |
| [Kiln](https://darshilmodi15.github.io/kiln-task-factory/) | Validation/rejection overview and reproduction entry points | Make evidence and package access easy; do not fabricate a comparable funnel from mismatched Gauntlet runs |
| [TaskForge workbench](https://taskforge-benchmark-workbench.vercel.app/) | Overview and surviving-mutation navigation | Let a reviewer inspect concrete artifacts instead of relying on headline rates |
| [TaskForge Studio](https://taskforge-studio.vercel.app/) | Explicit recorded/offline states and command-palette navigation | Keep available browser execution distinct from local model/container execution |
| [INNOFORGE](https://innoforgefrontend.vercel.app/) | Ledger/certification overview and task records | Show source files, source version and file digests together |
| [TaskForge OS](https://taskforge-os.onrender.com/) | Detailed landing presentation and a boot-route transition | Its landing is visually ambitious; full OS/backend functionality was not established by the brief transition probe |

These are qualitative observations, not matched performance tests. Failed automation selectors for a
Kiln tab and INNOFORGE help action are recorded as inconclusive. They are not counted as application
failures. No peer task counts, pass rates or visual scores were copied into our benchmark results.

## Shipped improvements

- Results now have separate **table, performance chart and task-matrix** presentations. The table is the
  default, with denser spacing and explicit cohort/scoring context. Mobile uses readable result cards.
- Optional **descriptive 95% Wilson whiskers** use existing retained intervals. Their small-sample and
  task-clustering limits remain visible; the chart does not turn historical configurations into a ranking.
- A scoring explanation is available in place, with functional, secure, safe-stop and exclusion definitions.
- The **complete Harbor package workspace** provides eight key-file previews for every shipped package,
  fetched-byte verification, all-file manifests, recorded-control links and verified individual archive
  downloads. All ten generated archives were reopened and every contained file compared with source.
- The package archive is a deterministic download wrapper around existing source bytes. Its compressed
  digest is distinct from the original canonical package digest. No new task was generated or admitted.
- The owner-requested historical display filter remains visible and reversible; all original results,
  complete exports and source evidence remain intact.

The public site still uses actual focused trusted Python execution in the browser. Full Docker/Harbor
execution and credentialed model inference require local setup. A polished frontend does not establish
that Gauntlet is the strongest scientific benchmark or guarantee a hackathon result.
