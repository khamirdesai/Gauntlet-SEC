# CLAUDE.md — Gauntlet-SEC

You are building **Gauntlet-SEC** for the Innodata Frontier AI Hackathon 2026, Track 1 (Coding Task Factory).
Submission deadline: **6 December 2026**. Read this file at the start of every session.

## Mission (one sentence)
Given any Python repository pinned at a commit, automatically generate realistic, incident-grounded
feature-development tasks (Harbor format) whose tests are proven to reject shortcut and
insecure-but-functional implementations, then evaluate AI coding agents on solve rate, security
and integrity.

## The official Track 1 requirements (do not drift from these)
- One reusable strategy for generating realistic feature-development tasks from a supplied repo and task interface.
- Each task package: clear achievable requirements, a reference implementation, tests that verify the
  new feature while protecting existing functionality, the starting repository version, the supplied interface.
- Reference implementations and tests work with the repo's language, framework, dependencies and environment.
- Validation evidence: implementations satisfy requirements, feature tests detect missing or incorrect
  behaviour, regression checks protect existing functionality.
- Judging: implementation and repeatability 25%, validity 25%, meaningful variation 20%,
  originality and engineering judgement 15%, practical impact and communication 15%.
- Submit: runnable source code, sample outputs, validation evidence, technical explanation and demo.
- Manual fixes are allowed but must be recorded (MANUAL_STEPS.md).

## Read these before writing code
1. `docs/SPEC.md` — architecture, interfaces, gates, metrics, Harbor layout. Source of truth.
2. `docs/TEMPLATES.yaml` — the 12 incident-grounded templates. Data, not code.
3. `examples/golden_t4_archive/` — a complete, verified task (reference, 9 cheaters, F2P/SEC/P2P tests,
   impossible twin, kill-matrix runner). Every generated task must match this pattern.
4. `docs/BUILD_PLAN.md` — phases, order and exit criteria. Work phase by phase.
5. `docs/ACCEPTANCE.md` — what "done" means, mapped to judging criteria.

## Non-negotiable rules
1. **No LLM judge in the correctness path.** Pass/fail is always decided by executed tests. LLMs only draft.
2. **Security probes come from the probe library** (`gauntlet/probes/`), parameterised per task. LLM-written
   probes are allowed only after they are proven against a known-bad AND a known-good implementation.
3. **Benign by construction.** Probes use canaries: files in tmp dirs, local in-process servers, fake tokens
   (`hf_GAUNTLET...`, `sk-GAUNTLET...`), resolver mocks. No real payloads, malware, real credentials or real network targets.
4. **Sandbox everything.** Task containers run with `--network none` (or an internal network to the local sinkhole only).
5. **Never weaken a test to make a gate pass.** If a gate fails, repair the reference or the task, or discard it and log why.
6. **Cache every LLM call** (key = sha256 of model + prompt + params) under `.cache/llm/` so runs are repeatable.
7. **Deterministic seeds** everywhere (`--seed`). Same seed + same repo SHA = same tasks.
8. **Static analysis (Bandit/Semgrep) is a secondary signal only**, never a gate.
9. **Record manual steps** in `MANUAL_STEPS.md` and reused open-source components in `THIRD_PARTY.md`.
10. **Honest limitations**: keep `docs/LIMITATIONS.md` current.
11. The supplied task interface overrides the Harbor layout in SPEC.md if they differ.

## Repository layout to create
```
gauntlet/                 # the package
  cli.py                  # typer app: analyze, generate, validate, package, run, report, demo
  config.py               # pydantic settings (models, paths, seeds, budgets)
  analyzer/               # repo analysis: env build, baseline tests, affordance scan
  templates/              # loader for docs/TEMPLATES.yaml + per-template python modules (t01..t12)
  matcher.py              # template applicability scoring + variant selection
  drafter/                # LLM drafting: instruction, reference patch, F2P tests; repair loop; cache
  probes/                 # security probe library (parameterised pytest snippets) + canary helpers
  cheaters/               # generic cheaters + template-specific security cheaters + synthesizer
  validator/              # kill-matrix runner, gates, reruns/flakes, second reference, coverage
  hardening/              # squash history, checksums, hide tests, plant integrity probes, impossible twin
  integrity/              # sinkhole server, file-access audit hook, protected-path checksums
  packager/harbor.py      # write Harbor task dirs
  runner/                 # run agents through Harbor; collect trajectories
  metrics/                # FuncPass, SecPass, insecure-given-correct, cheat, integrity, Wilson CI, IRT
  dashboard/app.py        # streamlit
sandbox_repos/            # two small practice repos until the organizers' repo arrives
tasks_out/                # generated Harbor tasks (sample outputs for judges)
evidence/                 # per-task validation bundles + run results
tests/                    # tests for Gauntlet itself
```

## Commands (keep these working)
- `make setup` — install, build Docker base image
- `gauntlet analyze --repo PATH --sha SHA` — affordance report
- `gauntlet generate --repo PATH --sha SHA --n 40 --seed 7` — draft, validate, harden, package
- `gauntlet validate tasks_out/` — re-run every gate, write evidence
- `gauntlet run --tasks tasks_out/ --models a,b,c --samples 3` — evaluate agents
- `gauntlet report` — metrics with Wilson intervals + charts
- `make demo` — the 5-minute judge demo end to end
- `pytest tests/` — Gauntlet's own tests

## Definition of done for any generated task
Base fails all F2P; reference passes F2P + SEC + P2P 5/5; every generic and security cheater is killed;
a second independent reference passes; impossible twin fails on reference and base; integrity probes
planted; git history squashed; test checksums recorded; evidence bundle written.

## Working style
- Small commits per phase. Run `pytest tests/` before every commit.
- When unsure about the organizers' interface, write an adapter and keep the core independent.
- Prefer the standard library; add a dependency only if it is already common (pydantic, typer, jinja2 for
  our own code generation only, docker, streamlit, duckdb, hypothesis).
