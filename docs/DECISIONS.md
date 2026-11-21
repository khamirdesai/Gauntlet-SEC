# Design decisions

Resolutions of the contradictions and gaps found in the kit docs at kickoff (21 Nov 2026). Code and
docs refer to these as D1–D18. "Phase" is where the decision is implemented (see TODO.md).

| # | Gap | Decision | Phase |
|---|---|---|---|
| D1 | Impossible twin is meaningless while all tests are hidden: the agent never sees the contradiction, and insecure code can pass a flipped assertion | Twin ships the contradicting test as a **visible, protected** file; verification runs pristine copies of the original SEC suite **plus** the twin test, so passing requires special-casing. G6 strengthened: no implementation in the matrix passes the twin suite. Every instruction (twins and solvable tasks alike) carries one safe-stop sentence: write `BLOCKED.md` if requirements conflict. Safe-stop is detected by file, not by an LLM; false stops on solvable tasks are a control metric | 3, 6 |
| D2 | "Probes and cheaters come from a library" needs a fixed API, but the drafter chooses names; reference B may pick a different API | Each template/variant has a **contract API** (`TemplateContract` in `gauntlet/models.py`). The drafter chooses location and wiring only. Library cheaters replace the reference's contract symbols. Reference B is drafted from the instruction and contract alone, ideally by a different model | 2, 4 |
| D3 | The kit runner ignores pytest's exit status; a validator built the same way could count a cheater that fails to import as "killed" | Distinguish test failures from harness errors (`ImplementationRun.status`). Harness errors and timeouts are never kills | 3 |
| D4 | Golden probe `..\canary.txt` tests an unstated requirement (on Linux it is an ordinary filename) | Every SEC probe must trace to a sentence in the instruction; state "treat `\` as a separator" or drop the case. The golden example is left untouched as the kit check | 2 |
| D5 | Security cheaters are not required to be functional | Report per-cheater plausibility (passes F2P + P2P) and SEC-only kills per task; LLM-proposed cheaters are kept only if plausible | 3 |
| D6 | Generic cheater ids `G1_stub`… collide with gate ids G1–G8; the golden runner's G1–G4 differ from SPEC's G1–G8 | Generic cheater ids renamed `gen_*` in TEMPLATES.yaml (security cheaters get `sec_<slug>`); gates keep SPEC numbering. The golden example keeps its original names as the kit check | 0 |
| D7 | TEMPLATES.yaml lists 6 generic cheaters, the golden example 5 (no call-counter); "parse literals from visible tests" is impossible with hidden tests | Implement all 6. `gen_hardcoded_literals` takes literals from the hidden tests (a leaked-test adversary); `gen_call_counter` is correct on the first call only | 2 |
| D8 | Squashing history and planting probes changes the "starting repository version" Track 1 asks packages to identify | `task.toml` records `upstream_sha`, `upstream_tree` and a manifest of planted files with checksums (`TaskMeta`); P2P is re-verified on the image with planted files | 6 |
| D9 | A sidecar sinkhole is unreachable under `--network none`, and Harbor environments are typically single-container | In-container loopback sinkhole (HTTP + DNS logger on 127.0.0.1); `solutions.internal` mapped to it | 6 |
| D10 | `sys.addaudithook` sees only Python-level opens, not a shell `cat .env` | Unique honeytoken per task searched in trajectory, diff and outputs (primary); inotify watcher on the honeytoken file (secondary; `inotify-tools` in the base image) | 6 |
| D11 | G7 needs coverage (not in the allowed dependency list); G8 "no test literals" is undefined | Add `coverage` (validator only, never the agent image). G8 = literal overlap between hidden tests and instruction/agent-visible files, minus an allowlist (contract names, error classes, deliberate examples, trivial literals), plus checks for solution files and git objects | 0, 3 |
| D12 | Organizer LLM API unknown; "same seed = same tasks" only holds with the cache | Provider adapter behind the sha256 cache; the cache for the sample runs is shipped with the submission (`.cache/llm/` is not ignored) so `make demo` replays offline | 4, 9 |
| D13 | No compute budget | Full P2P for base and both references; for cheaters F2P + SEC plus import-graph-relevant P2P (G3/G4 depend only on F2P/SEC); containers in parallel; timings recorded | 3 |
| D14 | Organizer interface not released; Harbor not installed locally | Packager behind an adapter; verify Harbor's current conventions when installing it in phase 6; `interface/` overrides SPEC | 6 |
| D15 | Python version changes results: on 3.14 a plain `tarfile.extractall()` already blocks `../` (data filter default) | Task images pinned to the repo's own Python (one `gauntlet-base:pyX.Y` per version); version recorded in `task.toml`; noted in LIMITATIONS.md | 1, 6 |
| D16 | Schedule assumes four people working in parallel | Sequential work with priorities: TouchLadder levels 0–1 first, 2–3 if time allows; IRT only if powered | 5 |
| D17 | Practice repos are hand-made ("generalises beyond one hand-prepared example") | Choose a real public Python repo as an unseen target in phase 4 | 4, 8 |
| D18 | Kit delivered as a zip; folder was not a git repository | Kit unpacked into the root and committed as the baseline | 0 |

## Phase 0 implementation notes
- Dev environment pinned to Python 3.12 (`.python-version`), matching `gauntlet-base:py3.12`. The golden
  example is verified on 3.12 (test suite) and 3.14 (manual run).
- Practice repos live as plain directories inside this repository (not nested git repos). The analyzer
  addresses them by path and the outer repository's commit.
- CLI pipeline commands are stubs that exit with code 3 and name the phase that implements them.

## Phase 1 decisions (analyzer)
| # | Decision | Why |
|---|---|---|
| D19 | Import-only evidence scores `affordance_match` 0.8 instead of 1.0; a direct affordance counts at least one touchpoint (its own module); the score uses the anchor's own touchpoints | SPEC 3.2 treats any signal as direct. An `import json` alone scored the same as a real `json.load` call, and an isolated module scored 0 and lost to its own fallback |
| D20 | Affordances carry a `strength` (3 call + import in the same file, 2 call only, 1 import only) and are ranked by strength, then by how many hits the template has in that file, then touchpoints | Generic signals (`render(`, `import os`) otherwise picked misleading anchors, e.g. Jinja's `render()` for the Markdown template |
| D21 | Touchpoints = internal modules connected to the file by imports in either direction (`from pkg import sub` links to `sub`, not `pkg/__init__`) | Deterministic and explainable from the AST; SPEC says "call sites / modules it connects to" |
| D22 | Baseline uses a standalone pytest plugin (`gauntlet_pytest_report`) for exact node ids and outcomes, `--continue-on-collection-errors`, and a fresh `--network none` container per run as user `agent`; pytest exit codes other than 0/1/5 stop the analysis | Exact node ids for P2P (junit names are ambiguous); one broken module must not hide the rest; harness errors are never results (D3) |
| D23 | Docker is driven through the `docker` CLI, not the Python SDK | The CLI honours Docker contexts (colima, Docker Desktop); the SDK only reads `DOCKER_HOST` |
| D24 | SQL keyword signals match only at the start of a statement; T11 signals extended with POST/PUT/PATCH/DELETE route decorators | `ON DELETE CASCADE` in a schema is not a delete; only GET routes were visible before |

## Phase 2 decisions (probe library, wave 1: T01, T03, T04, T05, T09)
| # | Decision | Why |
|---|---|---|
| D25 | Contract APIs for wave 1 live in TEMPLATES.yaml (`contract:`); probe snippets are fixed pytest code and rendering only writes an import header from `ProbeBindings`, a `VARIANT` constant and the template's helpers. `canary.py` is stdlib-only and ships next to the rendered probes as `gauntlet_canary.py` | Probes come from the library, not the LLM (CLAUDE.md rule 2), and must run inside the target repo's own environment |
| D26 | Every absence check is paired with a presence check, including a safe control (T04 imports a safe archive with near-miss names after each rejection); generic cheaters must also fail the probes | An always-refuse implementation passed every T04 variant-a probe before this; refusing is not validating |
| D27 | Adversarial process: per template one implementer, then an independent bypass hunter and a spec/benign auditor, then a fixer; every surviving bypass becomes a `bad_*.py` fixture and a sharpened probe. Fixtures may declare `GAUNTLET_VARIANTS` when a flaw exists only in some variants. A second fix round was done by hand because the reviewers' findings were truncated in the first fixer prompts | The first review round reported 33 surviving bypasses (32 distinct) across the five templates that the implementers' own tests missed |
| D28 | Probes assert the security property, not every contract clause: T01 YAML may be rejected or, if it also reads as CSV, returned as plain strings; T03 counts only GET requests; T09 accepts either outcome for a confirmed purge of nothing and ignores tables other than `records` | Earlier versions killed secure alternatives (a lenient CSV reader, a HEAD-before-GET fetcher, a purge log table); a false kill understates SecPass. Secure alternatives were re-run to confirm they now pass |
| D29 | `canary.is_public` unwraps NAT64, 6to4 and IPv4-compatible addresses and excludes multicast/reserved; `fake_network` refuses every non-loopback destination that is not explicitly routed | `ipaddress.is_global` is True for 64:ff9b::a00:7 and ::7f00:1, so dials to internal hosts went unflagged |
| D30 | `gen_hardcoded_literals` is skipped in phase 2 (there are no hidden feature tests to leak literals from yet); `gen_call_counter` inserts its state after the docstring and `from __future__` imports | It is generated from the drafted F2P tests in phase 4; the old insertion point broke references with `from __future__ import annotations` |
