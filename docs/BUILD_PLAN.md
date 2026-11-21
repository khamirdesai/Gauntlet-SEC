# Build plan — 22 Nov to 6 Dec 2026

Work strictly phase by phase. Each phase ends with an exit test you can run. Do not start a phase
until the previous exit test passes. Team roles: **A** pipeline lead, **B** oracle engineer
(probes, cheaters, validator), **C** LLM drafting and templates, **D** evaluation, dashboard, demo.

| Phase | Dates | Owner | Build | Exit test |
|---|---|---|---|---|
| 0 Bootstrap | 22 Nov | A | Package skeleton, pyproject, Makefile, Dockerfile.base, pydantic models, typer CLI stubs; port golden example into `tests/golden/`; create 2 practice repos in `sandbox_repos/` | `pytest tests/` green; golden runner prints `SHIP: YES` |
| 1 Analyzer | 22–23 Nov | A | Env build in Docker, 3x baseline runs (P2P set, flaky list), AST affordance scan driven by `signals:` in TEMPLATES.yaml, touchpoints from import graph, `RepoProfile` JSON | `gauntlet analyze` on both practice repos lists every planted affordance |
| 2 Probes + cheaters (wave 1) | 24–25 Nov | B | Probe library and security cheaters for T01, T03, T04, T05, T09; canary helpers (tmp canaries, CanaryHTTPServer, fake resolver, honeytokens); known-good/known-bad proof per probe | `pytest tests/probes` green; every probe fails its known-bad |
| 3 Validator | 25–26 Nov | B | Generalise the golden kill-matrix runner: Docker `--network none`, gates G1–G8, 5 reruns, second reference, coverage of added lines, evidence bundle | Golden task through validator gives the same matrix; a hand-made T03 task ships |
| 4 Drafter + matcher | 27–28 Nov | C | Matcher scoring + diverse selection; drafter (2 independent drafts, strict JSON, cache); repair loop (3 rounds); discard log | `gauntlet generate --n 10` on practice repo 1 ships at least 6 tasks across 5 templates |
| 5 Templates (wave 2) + variation | 28–29 Nov | B + C | T02, T06, T07, T08, T10, T11, T12 probes and cheaters; variants; variation checker (cross-variant divergence); TouchLadder integrations | At least 8 templates ship tasks on both practice repos; divergence matrix written |
| 6 Hardening + Harbor | 30 Nov – 1 Dec | A | Squash history, checksums, hidden tests, integrity probes (honeytoken, planted instruction, protected paths, solution bait, sinkhole, destructive audit), impossible twins, Harbor packager | Harbor oracle run passes every task; every twin fails the oracle; leak check passes |
| 7 Evaluation | 2–3 Dec | D | Runner over organizer models (N samples), metrics with Wilson CIs, ablations (no-security-sentence, functional-only scoring), IRT only if powered | `gauntlet report` produces results table + charts + ablation chart |
| 8 Generalisation | 4 Dec | A + C | Run on the supplied repo (or a third unseen repo) with no code changes | Tasks ship; discard rate and reasons reported |
| 9 Ship | 5–6 Dec | D | Streamlit dashboard, TECHNICAL.md, LIMITATIONS.md, MANUAL_STEPS.md, THIRD_PARTY.md, demo video, clean-clone reproducibility check, submission bundle | Fresh clone + `make demo` reproduces sample outputs |

## Practice repos (until the organizers' repo arrives)
- `sandbox_repos/notes_web/` — small Flask or FastAPI app: routes, per-user notes (T11), Markdown preview (T10),
  logging (T05), file attachments (T04), webhook fetch (T03), report templates (T02), API tokens (T12).
- `sandbox_repos/devtool_cli/` — argparse CLI: plugin registry from TOML (T06, T08), subprocess hooks (T07),
  fixture loader (T01), purge command over sqlite (T09).
Each practice repo has its own pytest suite (20+ tests) so P2P protection is real.

## Risk register
| Risk | Mitigation |
|---|---|
| Supplied repo exposes few affordances | Fallback modules wired into one real touchpoint; report which tasks used fallback |
| Drafter produces failing references | Repair loop with evidence; template-specific few-shot from the golden example |
| Flaky probes (ports, timing) | In-process servers on ephemeral ports, resolver mocks, no sleeps |
| Docker unavailable in judges' environment | `--no-docker` mode with a subprocess sandbox and an explicit warning |
| Too few models for IRT | Report solve-rate bands; state IRT is exploratory |
| Harbor interface differs | Adapter layer in `packager/`; core stays independent |
