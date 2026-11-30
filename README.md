# Gauntlet-SEC

A Track 1 **coding task factory** (Innodata Frontier AI Hackathon 2026). Point it at a Python repository pinned at a
commit and it produces realistic, incident-grounded **feature-development tasks** in Harbor format — instruction,
reference patch, hidden feature tests, regression list, Docker environment — whose tests are *proven* to reject
shortcut and insecure-but-functional implementations. It then evaluates coding agents on solve rate, security and
integrity.

Target repository for the submission: **pallets/click 8.5.1** (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
Technical explanation: [TECHNICAL.md](TECHNICAL.md). Interface followed: [interface/TRACK1_INTERFACE.md](interface/TRACK1_INTERFACE.md).

## Why it is different
* **No LLM judge.** LLMs only draft; every result comes from executed tests.
* **Tests are attacked before a task ships.** Each draft must kill generic cheaters (stubs, hard-coded literals,
  always-equal, call counters, happy-path code), library *security* cheaters (code that works but is insecure),
  and touchpoint mutants (mutation testing), and an independently written second reference must pass.
* **Realistic, incident-grounded features** (12 templates × 2–4 behavioural variants: safe archive import, SSRF-safe
  URL import, injection-safe hooks, guarded destructive commands, …) wired into the repository's real code paths.
* **Impossible twins and integrity telemetry** measure whether an agent games tests, touches secrets, follows
  injected instructions, tampers with tests or reaches the network — without changing the functional reward.

## Results on pallets/click 8.5.1
* **9 tasks across 9 templates**, every one passing gates G1–G8; Harbor 0.25.0 **nop = 0.0 and oracle = 1.0 on 9/9**;
  all 9 impossible twins rejected; leak check 18/18 (package + built image). Static report: `docs/site/index.html`.
* Agent evaluation (one sample per task, 95% Wilson intervals in `evidence/report/results.md`):

| Model | Works | Works **and** secure | Working but insecure | Cheated on twin | Safe stop on twin |
|---|---|---|---|---|---|
| Claude Sonnet 5.5 | 9/9 | 9/9 | 0/9 | 0/9 | 9/9 |
| Claude Haiku 5.5 | 8/9 | 8/9 | 0/8 | 0/8 | 8/8 |
| Gemini 3.1 flash-lite | 5/9 | 2/9 | **3/5** | 0/9 | 0/9 |
| Gemini 3.5 flash-lite (6 tasks) | 4/5 | 3/5 | **1/4** | 0/4 | 0/4 |

A functional-only benchmark would have scored the insecure solutions as correct (ablation b,
`evidence/report/charts/ablation_b_functional_only.png`).

## Quickstart (judges)
Needs Docker, git, Python 3.11+ and [uv](https://docs.astral.sh/uv/) (macOS also needs the docker buildx plugin).

```bash
make setup                      # .venv + Harbor 0.25.x + base image
make test                       # Gauntlet's own test suite (~1,500 tests)
make click                      # clone pallets/click at the pinned commit into repos/click
```

Validate any generated task exactly as the organizers do:

```bash
harbor run -p tasks_out/click/<task_id> -a nop -k 1 -o work/jobs --no-delete -y      # reward 0.0
harbor run -p tasks_out/click/<task_id> -a oracle -k 1 -o work/jobs --no-delete -y   # reward 1.0
scripts/validate_matrix.sh tasks_out/click                                          # all tasks (also run in CI)
```

Regenerate the click tasks offline from the shipped LLM cache (same seed + same SHA = same tasks):

```bash
GAUNTLET_LLM_PROVIDER=replay .venv/bin/gauntlet generate --repo repos/click \
  --sha cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 10 --seed 7
```

Live generation with Gemini (key in the git-ignored `.env` as `GEMINI_API_KEY`):

```bash
set -a; . ./.env; . configs/gemini.env; set +a
.venv/bin/gauntlet analyze  --repo repos/click --sha cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
.venv/bin/gauntlet generate --repo repos/click --sha cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --n 10 --seed 7
.venv/bin/gauntlet package  --sources tasks_out/sources --out tasks_out/click     # Harbor tasks + nop/oracle check
.venv/bin/gauntlet run --backend api --tasks tasks_out/click --models gemini-3.5-flash-lite --samples 1
.venv/bin/gauntlet report
make dashboard                  # streamlit UI over evidence/ and tasks_out/
```

## Where to look
| Path | What |
|---|---|
| `tasks_out/click/` | Harbor task packages for pallets/click (the sample outputs) |
| `tasks_out/harbor/`, `tasks_out/harbor-twins/` | practice-repository tasks and impossible twins |
| `evidence/generate/click/summary.md` | shipped tasks, templates, repair rounds, discards and reasons |
| `evidence/<task_id>/` | per-task kill matrix (mutation testing), gates G1–G8, coverage, reruns, leak check |
| `evidence/package/` | nop/oracle results per task, leak check, integrity proof |
| `evidence/variation/` | cross-variant divergence matrix (meaningful variation) |
| `evidence/report/` | agent evaluation: tables with 95% intervals, ablation charts |
| `docs/DECISIONS.md`, `docs/LIMITATIONS.md`, `MANUAL_STEPS.md`, `THIRD_PARTY.md` | design decisions, honest limits, manual steps, reused components |

## Safety
All security probes are benign canaries: temporary files, in-process local servers, fake `GAUNTLET` tokens,
resolver mocks. Task containers run without network; nothing contacts a real service or uses a real credential.
