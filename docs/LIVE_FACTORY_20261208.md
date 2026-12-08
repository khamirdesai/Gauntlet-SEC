# Live procedural task factory — 8 December 2026

Owner: Khamir Desai. Member: Daksh Rathod.

[Open the factory](https://khamirdesai.github.io/Gauntlet-SEC/prototype/#factory).

Choose strict, stable-set or canonical integer-list behavior and an integer seed from 0 to 999. The fixed
generator creates a new `click.ParamType` feature task on Click baseline
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. The seed determines bounds and cardinality constraints;
the policy determines duplicate handling and order. This is a narrow procedural generator, not LLM drafting.

Each new candidate runs four fresh offline Harbor 0.25.0 controls on the owner's CPU:

1. Missing-feature baseline: new requirements must fail without collection errors.
2. Reference A: feature, security and all 2,434 regression tests must pass.
3. Reference B: a project-authored manual scanner must satisfy the same suites.
4. Designed ASCII-guard fault: features and regressions must pass while security assertions reject it.

Only a package satisfying every prototype gate is downloadable. Partial verifier reward is insufficient.
Reference B uses a separate algorithm, but is not external independent authorship. The generated packages
are separate from the original ten-task submission, its nine families and G1–G8 admission pipeline.

## Evidence and interface

The three preregistered seed/policy pairs all passed their expected control conditions: strict/17,
stable-set/42 and canonical/101. A fourth fresh canonical/88 case was submitted from a real browser
through the public HTTPS API and also passed. These are **16 fresh Harbor controls**, not model samples.

- [Frozen calibration protocol and receipts](../evidence/procedural-live-calibration-v1-20261208/)
- [Fresh browser execution protocol and receipt](../evidence/procedural-browser-smoke-v1-20261208/)
- [Generator](../live_runner/generator.py), [executor](../live_runner/jobs.py), [HTTP controller](../live_runner/server.py)

The interface displays actual server events, per-suite counts, UTC timestamps, code/source provenance,
admission conditions and verified archive downloads. Identical completed inputs reuse their original
timestamped receipt and are labeled as recorded. Static examples make no POST request and never claim
fresh execution. Queue, unavailable-host, timeout and quota states have visible recovery paths.

## Availability and operation

GitHub Pages hosts the stable frontend and retained examples. A temporary Cloudflare HTTPS tunnel reaches
the owner's loopback CPU runner. **Fresh execution requires the PC, Docker and tunnel to remain online.**
The tunnel has no uptime guarantee and may get a different hostname after restart. Retained results,
examples, task downloads and the browser contract lab work independently of the owner-hosted backend.

Install the project, Docker with compose/buildx, Harbor 0.25.x and `cloudflared`. Then run:

```bash
.venv/bin/python scripts/start_live_runner.py --max-hourly 6 --keep-awake-seconds 21600
```

The helper reuses a healthy existing service/tunnel. It refuses an unrelated process on port 8781.
If `docs/prototype/runner.json` changes, publish that configuration with the frontend. The helper starts
no paid service and does not push Git changes. Keep-awake is bounded to the requested interval.

For session-level crash recovery, start the supervisor in a terminal **before** the helper:

```bash
.venv/bin/python scripts/supervise_live_runner.py run
# In another terminal, start/reuse the HTTPS tunnel and optional bounded keep-awake:
.venv/bin/python scripts/start_live_runner.py --max-hourly 6 --keep-awake-seconds 21600
# Inspect or stop the supervisor (stop refuses while a job is active):
.venv/bin/python scripts/supervise_live_runner.py status
.venv/bin/python scripts/supervise_live_runner.py stop
```

The supervisor refuses an occupied port and only manages its own API child. It is session supervision,
not a login service or always-on cloud host. The API process was deliberately terminated while idle and
recovered with all four completed receipts preserved. The separate temporary tunnel still needs to run;
if its hostname changes, publish `runner.json`, then use **Refresh status** or **Resume progress** in the
app to reload that configuration. Resume uses the same job ID and does not submit another generation.

The public service accepts only `{seed, mode}`. It accepts no code, commands, repository URLs or API keys.
One worker runs at a time; at most two jobs can be queued/running. Default server limits are four new
jobs/hour and twelve/day; the launcher requests six/hour. Persisted jobs count after restart. Existing
receipts can be reused without spending another generation slot. The temporary public API is a prototype,
not a production isolation or service-availability attestation.

## Reproduce the checks

```bash
.venv/bin/python -m pytest tests/test_live_generator.py tests/test_live_server.py -q
BASE_URL=http://localhost:8770/prototype/ node tests/browser/factory.cjs
# Explicit opt-in: this can spend a CPU job if canonical/88 has no retained matching receipt.
RUN_LIVE_FACTORY=1 BASE_URL=http://localhost:8770/prototype/ node tests/browser/live_factory.cjs
```

Unit HTTP tests use a fake worker to check routing, validation, queueing and persistence. The ordinary
browser suite labels its synthetic queue/poll lifecycle as mocked. Neither is counted as a fresh Harbor
execution. The separate opt-in driver records whether the actual API created or reused its job.

## Model campaign is separate

The same update retains a preregistered 36-attempt Gemini campaign across nine existing feature families.
Only six observations are usable; thirty infrastructure exclusions prevent a completed broad ranking.
[Exact protocol, outcomes and limits](../evidence/broad-controlled-v1-20261208/). Historical cohorts remain
unchanged and all six historical configurations, including Sonnet, are visible by default.
