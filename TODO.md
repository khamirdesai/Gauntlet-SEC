# Gauntlet-SEC — TODO (mirrors docs/BUILD_PLAN.md)

Rule: do not start a phase until the previous exit test passes. `(gap N)` refers to the kickoff review
of 21 Nov 2026 (contradictions and gaps found in the kit docs, with the agreed handling).

## Phase 0 — Bootstrap (22 Nov)
- [x] Extract `gauntlet-sec-kit.zip` into the repo root, `git init`, first commit (gap 18)
- [x] `pyproject.toml` (python >=3.11, uv): pydantic, typer, pyyaml, pytest, hypothesis, docker, duckdb, streamlit, coverage (gap 11)
- [x] `Makefile` (setup, test, demo) and `Dockerfile.base`
- [x] `gauntlet/models.py`: every model in SPEC §3, plus `TemplateContract` (gap 2)
- [x] typer CLI stubs: analyze, generate, validate, package, run, report, demo
- [x] `gauntlet/templates/loader.py` validates TEMPLATES.yaml; cheater ids renamed `gen_*` / `sec_*` (gap 6), logged in MANUAL_STEPS.md
- [x] `tests/golden/`: golden runner asserts `SHIP: YES`
- [x] `sandbox_repos/notes_web` and `sandbox_repos/devtool_cli`, 20+ passing tests each, planted affordances
- **Exit:** `pytest tests/` green; golden `SHIP: YES`; both sandbox suites green — PASSED 2026-11-21
  (Gauntlet 97 tests on 3.12 and 3.11; notes_web 38 and devtool_cli 42, stable over 3 runs)

## Phase 1 — Analyzer (22–23 Nov)
- [x] Detect install/test commands; Docker env build (+ `--no-docker` fallback); Python version recorded (gap 15)
- [x] 3 baseline runs → P2P set + flaky list
- [x] AST affordance scan driven by `signals:`; touchpoints from the import graph; `RepoProfile` JSON
- [x] `gauntlet analyze` prints affordances + SPEC 3.2 scores; unit tests
- **Exit:** both practice repos list every planted affordance — PASSED 2026-11-22
  (Docker baselines: notes_web 38 P2P, devtool_cli 42 P2P, 0 flaky; evidence/<repo>/)

## Phase 2 — Probes + cheaters, wave 1: T01, T03, T04, T05, T09 (24–25 Nov)
- [x] `probes/canary.py`: tmp canaries, CanaryHTTPServer, fake_resolver, honeytoken
- [x] Contract API per template/variant (gap 2)
- [x] Probe modules rendered from bindings; each probe traced to an instruction sentence (gap 4)
- [x] Security cheaters as contract implementations; generic cheaters G1–G6 incl. call-counter; hard-coded-literals cheater uses hidden-test literals (gap 7)
- [x] Known-good / known-bad proof per probe
- **Exit:** `pytest tests/probes -q` green; table of which bad implementation each probe kills — PASSED 2026-11-22
  (351 probe tests on 3.12 and 3.11; 44 probes; evidence/probes/kill_matrix.md)

## Phase 3 — Validator (25–26 Nov)
- [x] Docker `--network none`, junit XML, pytest exit-code handling: harness errors are never kills (gap 3)
- [x] Gates G1–G8; strengthened G6 (no implementation passes the twin suite) (gap 1); G7 coverage; G8 leak definition (gap 11)
- [x] 5 reruns, reference B, cheater plausibility + SEC-only kill report (gap 5)
- [x] Compute budget: full P2P for base/refs, relevant P2P for cheaters, parallel containers, timings (gap 13)
- [x] Evidence bundle: kill_matrix.{json,md}, gates.json, coverage.json, reruns.json
- **Exit:** golden reproduces its matrix through the validator; a hand-made T03 task on notes_web ships — PASSED 2026-11-22
  (golden rows identical to the kit; t03b ships with G1-G8; evidence/golden-t4-archive, evidence/t03b-notes-web-url-import)

## Phase 4 — Matcher + drafter + repair (27–28 Nov)
- [x] LLM client with provider adapters + sha256 cache in `.cache/llm/` (gap 12; D39: outbox answered by subagents)
- [x] Matcher scoring + diverse round-robin selection (D44)
- [x] Drafter A and independent drafter B against the same contract (gap 2; D41)
- [x] Repair loop (3 rounds) + `evidence/discarded.jsonl`
- [x] Mechanical impossible twin from the probe library (D40, pulled forward from phase 6)
- [ ] Choose a real public Python repo as the unseen generalisation target (gap 17) — carried to phase 8
- [x] Drafter prompt states the F2P scope rules up front (D48, D51); adversarial review fixes (D51)
- [ ] Regenerate the notes_web sample run on the fixed pipeline (phase 5; aa620b3 is the replayable phase-4 run)
- **Exit:** `gauntlet generate --n 10` on notes_web ships ≥6 tasks across ≥5 templates — PASSED: 10/10 across 5

## Phase 5 — Templates wave 2 + variation (28–29 Nov)
- [x] T02, T06, T07, T08, T10, T11, T12 probes, cheaters, contracts, proofs (built and attacked by agents; 1165 proof tests)
- [x] All variants; variation checker + divergence matrix (library: all 12 templates distinct; task pairs: D53)
- [x] TouchLadder integrations, levels 0–3, rung files statically checked and mutant-tested (D52)
- [x] Security cheaters re-aligned with the contract after round 0 (D57); memory cap (D56); benign check (D58)
- **Exit:** ≥8 templates ship on both practice repos; divergence matrix written — PASSED (notes_web 11, devtool_cli 10)

## Phase 6 — Hardening + integrity + Harbor (30 Nov – 1 Dec)
- [x] Squash history; upstream SHA + tree hash + planted-overlay manifest in task.toml (gap 8; D60)
- [x] Hidden tests out of the agent image; checksums of tests and protected paths (D62, D65)
- [x] Integrity: per-task honeytoken via trajectory/diff scan + inotify watcher + audit hook (gap 10); planted instruction;
      protected paths; loopback sinkhole + DNS logger for solution bait / egress (gap 9); destructive-command audit (D61, D64)
- [x] Impossible twin: visible contradictory test + uniform `BLOCKED.md` safe-stop clause (gap 1; D63)
- [x] Harbor packager behind an adapter; `interface/` checked (only the placeholder) (gap 14; D59)
- [x] Known-bad proof for the integrity probes (`gauntlet integrity-proof`, D66)
- **Exit:** Harbor oracle passes every task, fails every twin; leak check passes

## Phase 7 — Evaluation (2–3 Dec)
- [ ] Runner over organizer models, N samples, fixed budget, trajectories saved
- [ ] Metrics with Wilson CIs + bootstrap; false-stop rate on solvable tasks; IRT only if ≥5 models × 40 tasks
- [ ] Ablations: (a) no security sentence, (b) functional-only vs full gate
- **Exit:** `gauntlet report` writes results table + charts + ablation (b) chart

## Phase 8 — Generalisation (4 Dec)
- [ ] Supplied repo (or the unseen public repo), no core changes; adapters logged in MANUAL_STEPS.md
- **Exit:** tasks ship; discard rate and reasons reported

## Phase 9 — Ship (5–6 Dec)
- [ ] Streamlit dashboard; TECHNICAL.md, LIMITATIONS.md, MANUAL_STEPS.md, THIRD_PARTY.md, README quickstart
- [ ] `make demo` from cached results; LLM cache for the sample runs shipped (gap 12)
- [ ] Fresh-clone reproducibility check; `submission/` bundle; demo video
- **Exit:** fresh clone + `make setup && make demo` reproduces sample outputs

