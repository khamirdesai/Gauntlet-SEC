# Deployed prototype — 8 December 2026

Team: Gauntlet-SEC. Submission owner and lead: Khamir Desai. Member: Daksh Rathod.

## Submission values

- Deployed prototype: https://khamirdesai.github.io/Gauntlet-SEC/prototype/
- Direct Python lab: https://khamirdesai.github.io/Gauntlet-SEC/prototype/#lab
- Video: https://khamirdesai.github.io/Gauntlet-SEC/prototype/video.html
- GitHub: https://github.com/khamirdesai/Gauntlet-SEC

The organizer form has not been submitted by this agent.

## Working features and execution boundaries

- Results-first benchmark portal: common-harness pilot and historical configurations are separate views.
  Search, pilot sorting, configuration details, descriptive intervals, downloadable SVG charts and JSON data.
  All values derive from retained report JSON; no new model results, costs or ranks are invented.
- Live Python template lab: Pyodide 0.27.7 loads Python 3.12.7 in a Web Worker. The application hashes and
  imports the unmodified templating.py module extracted from the archived T02 reference patch. Only the
  trusted module and fixed runner execute; template inputs are data, not user-supplied Python programs.
- Eight focused checks compare the reference and a bounded arithmetic-fault wrapper. These are a NEW
  browser-runtime subset, not a repeat of the full Python/Harbor test suite or a coding-model benchmark.
  The fault wrapper is a demo fixture, not asserted to be byte-identical to a historical mutation.
- The basic JavaScript demo remains an explicit alternate engine if the Python CDN/runtime is unavailable.
  It is not silently relabeled as Python. Initial runtime loading and failures have visible states.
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
.venv/bin/python scripts/build_prototype_results.py
python3 scripts/serve_prototype.py --port 8770
# With Playwright available to Node:
BASE_URL=http://localhost:8770/prototype/ node tests/browser/prototype.cjs
```

The local server supports byte ranges so native MP4 chapter seeking can be tested. The app's UI and runtime
are versioned as a post-submission update, dated 8 December. Original reports and task artifacts are not edited.
