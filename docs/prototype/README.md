# Prototype update — 12 December 2026

Choose **Run Python checks** in the task factory. A dedicated browser worker downloads Pyodide 0.27.7 and pytest, opens the same verified archive offered for download and calls the generated Python test functions. These include the Click CLI integration test. The worker uses Click source from the exact baseline and runs reference A, the generator's manual-scanner reference B and a designed fault. Only trusted procedural output is supported. No user Python upload is accepted.

Each downloaded report identifies the baseline, archive hash, Python and pytest versions, implementation digests and per-test outcomes. A missing runtime or mismatched component stops execution. Harbor runs, regression tests, original corpus admission and model benchmarks are separate. Offline use requires previously loaded assets. The optional live runner depends on owner hardware and a temporary tunnel.

**Recorded local evidence.** [Policy grid v1](data/policy-grid-v1.json) retains one seed per unique rule and bounds combination. All 243 cases passed both references and rejected the same designed fault on security checks after feature success. These observations are correlated. They measure a single known fault across one procedural family.

To regenerate with the pinned Click checkout, run the following from the repository root.

```sh
PYTHONPATH="$PWD/repos/click/src" .venv/bin/python -m scripts.verify_policy_grid > /tmp/gauntlet-grid.json
cmp /tmp/gauntlet-grid.json docs/prototype/data/policy-grid-v1.json
BASE_URL=http://localhost:8770/prototype/ node tests/browser/generated-checks.cjs
```

The bundled [Click sources and BSD license](data/click-browser-v1.json) come from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. See [the film project](../../demo-video/field-20261212/REVIEW.md) for media sources and scope.

# Prototype version history — 8 December 2026

**Current:** the results portal and verified browser-Python engine are documented in [the deployment record](../DEPLOYED_PROTOTYPE_20261208.md). The original JavaScript-only v2 scope below is retained as historical documentation.

## Original judge workbench v2

Team Gauntlet-SEC. Khamir Desai is submission owner and lead; Daksh Rathod is the member.

Public prototype: https://khamirdesai.github.io/Gauntlet-SEC/prototype/

## Judge walkthrough

1. Choose **Run the reference-vs-fault comparison**. Both implementations pass four browser feature checks;
   the restricted reference passes four security checks and the designed arithmetic fault passes two.
2. Inspect the observed outputs, change implementation or example, and run a template directly. HTML-looking
   input is displayed as text. The browser never evaluates arbitrary code.
3. Download a versioned JSON report of the checks actually executed in that browser session.
4. Open **Task explorer**, filter by family or task ID and choose **Inspect task and proof**.
5. Fetch an instruction, task configuration or recorded control result. The browser computes SHA-256 over
   the response bytes and compares it with the published catalog before enabling download.

## Evidence boundaries

The live lab is a bounded JavaScript demonstration of T02, not its Python implementation or full test suite.
Its eight checks are neither the task's 29 feature tests / 179 security assertions nor a model evaluation.

The catalog packages forty unmodified artifacts from the existing ten-task selection: instruction.md,
task.toml and recorded nop/oracle results per task. `scripts/build_prototype_catalog.py` rebuilds the
catalog and verifies the recorded task identities, reward values and 2,434 passing regressions.
Instructions use `.md.txt` URLs to prevent Markdown processing by static hosting; downloaded filenames retain
`.md`. T09v2 retains verifier ID `t09a-click` in its original records. Nop's missing-feature collection errors
remain visible, with their original reward and test counts; oracle records have no collection errors.

A SHA-256 match proves byte consistency with this same-origin catalog. It is not an independent signature,
a new execution, or proof against an attacker able to replace both catalog and files. Source links point to
tracked canonical files. The full Harbor task archive is linked separately.

No backend, model API, real credentials, Docker containers or user-code execution are exposed by this
GitHub Pages deployment. No submission form is sent from this app. Historical evidence is not rewritten.

## Rebuild and check

```bash
.venv/bin/python scripts/build_prototype_catalog.py
python3 -m http.server 8768 --directory docs
# In another shell, with Playwright available to Node:
BASE_URL=http://localhost:8768/prototype/ node tests/browser/prototype.cjs
```

The browser test uses installed Chrome on macOS, otherwise Playwright's Chromium. It exercises comparisons,
report download, renderer output, state reset, text safety, task filters, all twenty control records,
byte tampering, HTTP failures, selection/fetch races, catalog failure, keyboard tabs, deep links and all
three panels at 320/390/768 pixels. `BASE_URL` can also point to the public deployment.

The site uses no third-party scripts. Its content-security policy restricts scripts and data fetches to the
same origin. These implementation choices are not a claim of universal security or benchmark superiority.

## Later 8 December update: results portal and Python engine

The current deployment supersedes the initial JavaScript-only workbench described above. It now includes a
results-first portal with separate cohort views, plus a Python WebAssembly engine that verifies and imports
the archived T02 reference module. The original v2 description and receipts remain a historical record;
the JavaScript engine is still available as an explicitly labeled alternate. See
[the deployment record](../DEPLOYED_PROTOTYPE_20261208.md) for current scope, compute and reproduction.

The earlier 95-second walkthrough is at `walkthrough-v4.mp4`. The new video is at `video.html` and its native player has chapter controls and a readable
transcript. Original evidence video remains linked separately.


## Model discovery and guided reproduction update

The catalog includes all six Click historical configurations, with separate selectors for the two
repeated-pilot configurations and three practice-repository attempts. Claude, OpenAI/GPT, Gemini and Gemma
are discoverable without hiding cohort boundaries. The practice repository uses different tasks across
models; it is not a controlled comparison. Seven model IDs appear in eleven configurations overall.

The view adds safe-stop denominators, per-template metrics, paired configuration inspection, CSV exports,
exact source downloads/SHA-256 checks, archive lineage, and shareable filtered links. The judge/developer
guide provides rubric evidence routes and a local dry-run command builder. No API key is entered in the
site, no new model benchmark is implied, and full container/model execution remains local.


## Default historical display filter

At the submission owner's request, the historical Claude Sonnet 5.5 configuration is hidden from the
default chart, table and task matrix. A visible checkbox identifies the excluded row; unchecking it or
choosing “Show all Click results” restores the full view. Counts retain the full denominator (five shown
of six), share links preserve the filter, and the all-results JSON and original report retain the 9/9
ordinary and 9/9 twin observations unchanged. This is a display preference, not a revised evaluation.


## Complete package workspace and result presentations

Results use a dense default table with chart/matrix tabs, optional descriptive Wilson whiskers, and
in-place scoring definitions. The package workspace loads only when opened: eight key-file previews,
a full manifest, recorded controls and a byte-verified individual `.tar.gz` bundle for each task.
The archive export checks the original canonical package digest, preserves source bytes/executable flags,
and reopens every exported archive to compare every file. It is not new generation or Docker execution.

```bash
.venv/bin/python -m scripts.build_prototype_packages
BASE_URL=http://localhost:8770/prototype/ node tests/browser/packages.cjs
```
