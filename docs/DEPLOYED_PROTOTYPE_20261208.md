# Deployed prototype — 8 December 2026

Team: Gauntlet-SEC. Submission owner and lead: Khamir Desai. Member: Daksh Rathod.

## Submission values

- Deployed prototype: https://khamirdesai.github.io/Gauntlet-SEC/prototype/
- Direct Python lab: https://khamirdesai.github.io/Gauntlet-SEC/prototype/#lab
- Video: https://khamirdesai.github.io/Gauntlet-SEC/prototype/video.html
- GitHub: https://github.com/khamirdesai/Gauntlet-SEC

The organizer form has not been submitted by this agent.

## Working features and execution boundaries

- Default display filter hides the historical Claude Sonnet 5.5 row, chart point/bar and matrix row at the owner's request. The filter is visible and reversible; counts say five of six. Full exports, original sources and historical outcomes remain unchanged.
- Results-first benchmark portal: six Click historical configurations, two common-harness pilot configurations and three practice-repository attempts are separate views (seven model IDs; eleven configurations).
  Claude, OpenAI/GPT, Gemini and Gemma shortcuts; search, pilot sorting, two-configuration comparisons, safe-stop counts, per-task-family matrices, descriptive intervals, CSV/SVG/JSON exports and shareable filtered views.
  Historical/pilot values derive from retained report JSON. The practice rows derive from exact verifier results and original trial records; their tasks differ and they are not ranked. Exact source copies can be hashed in the browser. No new model results, costs or ranks are invented.
- Live Python template lab: Pyodide 0.27.7 loads Python 3.12.7 in a Web Worker. The application hashes and
  imports the unmodified templating.py module extracted from the archived T02 reference patch. Only the
  trusted module and fixed runner execute; template inputs are data, not user-supplied Python programs.
- Eight focused checks compare the reference and a bounded arithmetic-fault wrapper. These are a NEW
  browser-runtime subset, not a repeat of the full Python/Harbor test suite or a coding-model benchmark.
  The fault wrapper is a demo fixture, not asserted to be byte-identical to a historical mutation.
- The basic JavaScript demo remains an explicit alternate engine if the Python CDN/runtime is unavailable.
  It is not silently relabeled as Python. Initial runtime loading and failures have visible states.
- Judge/developer guide links each rubric criterion to inspectable evidence, documents execution boundaries and generates local dry-run evaluation plans for OpenAI, Gemini, compatible tool-calling APIs or the Harbor Claude agent. Plans use separate output files/cohort labels, collect no keys, reject unsafe inputs and are not represented as executed model trials.
- Results presentation tabs provide a dense default table, an optional performance chart with descriptive Wilson interval whiskers, a task-family matrix and scoring definitions.
- Complete Harbor package workspace: ten individually downloadable verified bundles, eight key component previews per package, all-file manifests with source digests and executable flags, and recorded-control navigation. All 2,852 archived task files were checked against source; original canonical package hashes are checked before export. This wraps existing task bytes and does not generate or execute a fresh task.
- Ten-task explorer and forty byte-identical artifacts, with SHA-256 verification, original-source links,
  retained nop/oracle records, download controls, visible error handling and stale-fetch protection.
- Large verdicts and output, clipboard export, keyboard tabs and responsive views at 320/390/768 pixels.
- A separate 95-second video uses actual recorded UI crops and explicitly labeled evidence summaries.
  Original 165-second media, submitted decks and historical evaluations remain preserved.

## Compute and availability

GitHub Pages serves static assets. The reference Python module executes on the visitor's CPU inside the
browser, so the submission does not depend on the owner's PC remaining online and needs no GPU or HF
subscription. The first Python run downloads its runtime from the pinned official Pyodide CDN. The results
portal and artifact inspector do not require that runtime. Full Harbor container execution and live model
agents still require the local Docker/API setup; this deployment does not pretend to provide those services.

Authenticated HF Docker creation was checked and returned HTTP 402 (PRO subscription required); no paid
hardware or subscription was started. A temporary credential file used for the check was removed and the
credential is not part of source or deployment files.

## Reproduce

```bash
.venv/bin/python scripts/build_prototype_catalog.py
.venv/bin/python scripts/build_python_reference.py
.venv/bin/python -m scripts.build_prototype_results
.venv/bin/python -m scripts.build_prototype_packages
python3 scripts/serve_prototype.py --port 8770
# With Playwright available to Node:
BASE_URL=http://localhost:8770/prototype/ node tests/browser/prototype.cjs
BASE_URL=http://localhost:8770/prototype/ node tests/browser/portal.cjs
BASE_URL=http://localhost:8770/prototype/ node tests/browser/packages.cjs
```

The local server supports byte ranges so native MP4 chapter seeking can be tested. The app's UI and runtime
are versioned as a post-submission update, dated 8 December. Original reports and task artifacts are not edited.
