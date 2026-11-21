# Gauntlet-SEC kit for Claude Code

Everything Claude Code needs to build Gauntlet-SEC: an incident-grounded, shortcut-adversarial coding task
factory for the Innodata Frontier AI Hackathon 2026, Track 1.

## Development quickstart (phase 0)
Needs Python 3.11+ (3.12 recommended), [uv](https://docs.astral.sh/uv/) or pip, and Docker for the base image.

```bash
make setup          # .venv with Gauntlet + docker image gauntlet-base:py3.12
make test           # Gauntlet's own tests, including the golden kill matrix (SHIP: YES)
make test-sandbox   # the two practice repos' own suites, each in its own venv
.venv/bin/gauntlet templates
```

Progress is tracked in `TODO.md`; design decisions in `docs/DECISIONS.md`.

## How to use
1. Create an empty git repository and copy this whole folder's contents into its root.
2. `python examples/golden_t4_archive/run_kill_matrix.py` — check the golden example prints `SHIP: YES`
   (needs Python 3.11+ and pytest).
3. Open Claude Code in the repository. It reads `CLAUDE.md` automatically.
4. Paste the **Kickoff prompt** from `PROMPT.md`. Review its summary and gap list.
5. Paste `go phase 0`, wait for the exit test, then continue phase by phase (`PROMPT.md`).
6. When the organizers release the repository and task interface, put the interface spec in `interface/`
   and run the **phase 8** prompt.

## What is in the kit
| File | Purpose |
|---|---|
| `CLAUDE.md` | Persistent rules, layout, commands, definition of done (Claude Code reads it every session) |
| `PROMPT.md` | Kickoff prompt, 10 phase prompts, utility prompts |
| `docs/SPEC.md` | Architecture, interfaces, gates G1–G8, integrity probes, metrics, Harbor layout |
| `docs/TEMPLATES.yaml` | 12 incident-grounded templates: signals, variants, tests, probes, cheaters |
| `docs/INCIDENTS.md` | Incident catalogue and benchmark context with sources |
| `docs/BUILD_PLAN.md` | 22 Nov – 6 Dec phases, owners, exit tests, risks |
| `docs/ACCEPTANCE.md` | Checklist mapped to the judging criteria |
| `docs/DEMO.md` | 5-minute demo script |
| `prompts/` | Runtime prompts used inside the pipeline (drafter, repair, cheater proposer) |
| `examples/golden_t4_archive/` | A complete verified task: reference, base, 9 cheaters, F2P/SEC/P2P tests, impossible twin, kill-matrix runner, evidence |

## How Gauntlet decides what to build (runtime)
1. **Analyzer** scans the repo's imports and calls and matches them to each template's `signals`
   in TEMPLATES.yaml (e.g. `tarfile` -> T04, `requests` -> T03, `subprocess` -> T07).
2. **Matcher** scores each template: affordance match x touchpoints x no-new-deps x novelty, then picks a
   diverse set round-robin across templates and variants. No match -> stdlib fallback module wired into one real touchpoint.
3. **Drafter (LLM)** writes only the instruction, the reference patch and the functional tests.
4. **Probes and cheaters come from the libraries**, not the LLM (LLM extras may only add strength).
5. **Validator** decides by executing tests. A task ships only if gates G1–G8 pass; otherwise repair (3 rounds) or discard.

## Safety
All probes are benign canaries (tmp files, local servers, fake `GAUNTLET` tokens); containers run without
network. Nothing in this kit is offensive tooling.
