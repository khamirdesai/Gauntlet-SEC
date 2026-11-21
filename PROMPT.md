# Prompts for Claude Code

How to use: put this whole kit folder at the root of an empty git repository, open Claude Code in
that folder, and paste the prompts below one at a time. Wait for each phase's exit test to pass
before pasting the next one. `CLAUDE.md` is read automatically every session.

---

## 0. Kickoff prompt (paste first)

```
You are building Gauntlet-SEC for the Innodata Frontier AI Hackathon 2026, Track 1 (Coding Task Factory).
Deadline: 6 December 2026.

Read, in this order, before writing any code:
1. CLAUDE.md (rules and layout)
2. docs/SPEC.md (architecture, interfaces, gates, metrics, Harbor layout) - source of truth
3. docs/TEMPLATES.yaml (12 incident-grounded templates)
4. examples/golden_t4_archive/ - run `python examples/golden_t4_archive/run_kill_matrix.py` and study the output.
   Every task Gauntlet generates must follow this pattern: reference, base, generic + security cheaters,
   F2P / SEC / P2P tests, impossible twin, gates, evidence bundle.
5. docs/BUILD_PLAN.md (phases and exit tests) and docs/ACCEPTANCE.md

Then:
- Summarise the system back to me in 10 lines, list any contradictions or gaps you found in the docs,
  and propose how you will handle them.
- Create a TODO list mirroring the phases in docs/BUILD_PLAN.md.
- Do NOT write code yet. Wait for "go phase 0".
```

## Phase prompts (paste one at a time)

### go phase 0 — bootstrap
```
go phase 0. Create the package skeleton exactly as in CLAUDE.md "Repository layout": pyproject.toml
(python >=3.11; deps: pydantic, typer, pyyaml, pytest, hypothesis, docker, duckdb, streamlit),
Makefile (setup, test, demo), Dockerfile.base, gauntlet/models.py with every pydantic model from
docs/SPEC.md section 3, CLI stubs for analyze/generate/validate/run/report/demo, and
gauntlet/templates/loader.py that loads and validates docs/TEMPLATES.yaml.
Port the golden example into tests/golden/ as a pytest test that asserts SHIP: YES.
Create sandbox_repos/notes_web and sandbox_repos/devtool_cli as described in docs/BUILD_PLAN.md,
each with 20+ passing tests and the affordances listed there.
Exit test: `pytest tests/` green and both sandbox repos' own suites green. Show me the output.
```

### go phase 1 — analyzer
```
go phase 1. Implement gauntlet/analyzer: detect install and test commands; build the repo in Docker
(fallback --no-docker subprocess mode); run the suite 3 times; P2P = tests passing 3/3; list flaky tests;
AST-walk all modules and match the `signals` of every template in docs/TEMPLATES.yaml to produce
Affordance records with touchpoints from the import graph; write RepoProfile JSON to evidence/<repo>/profile.json.
`gauntlet analyze --repo sandbox_repos/notes_web --sha HEAD` must print affordances and per-template
applicability scores (use the formula in SPEC 3.2). Add unit tests.
Exit test: both sandbox repos produce the affordances we planted. Show the report.
```

### go phase 2 — probes and cheaters, wave 1
```
go phase 2. Build gauntlet/probes/canary.py (tmp canary files, CanaryHTTPServer on an ephemeral port that
records hits, fake_resolver context manager, honeytoken(kind) producing hf_GAUNTLET.../sk-GAUNTLET...),
then probe modules and security cheaters for T01, T03, T04, T05, T09 following docs/TEMPLATES.yaml.
Probes are parameterised pytest snippets rendered from bindings (function names, fixtures) - not free-form.
For every probe, add a known-good and a known-bad implementation under tests/probes/fixtures/ and a test
proving the probe passes the good one and fails the bad one. Generic cheaters G1-G6 go in gauntlet/cheaters/generic.py
as transformations of a reference (see examples/golden_t4_archive/cheaters/cheaters.py).
All probes must be benign: tmp dirs, local servers, fake tokens only.
Exit test: `pytest tests/probes -q` green. Show which bad implementation each probe kills.
```

### go phase 3 — validator
```
go phase 3. Generalise examples/golden_t4_archive/run_kill_matrix.py into gauntlet/validator:
run base, reference A, reference B and every cheater in the repo's Docker image with --network none;
collect junit XML; enforce gates G1-G8 from docs/SPEC.md 3.6 (5 reruns for flakes, coverage of lines added
by reference A >= 80%, leak check); write evidence/<task_id>/{kill_matrix.json,kill_matrix.md,gates.json,coverage.json}.
Exit test: the golden task run through the validator reproduces its matrix, and a hand-made T03 task on
sandbox_repos/notes_web ships. Show both matrices.
```

### go phase 4 — matcher, drafter, repair loop
```
go phase 4. Implement gauntlet/matcher.py (SPEC 3.2) and gauntlet/drafter (SPEC 3.3) using the prompts in
prompts/drafter_system.md, prompts/drafter_user.md and prompts/repair.md. Use the organizer model API
configured in gauntlet/config.py (env vars), request strict JSON, validate with pydantic, request two
independent drafts (A and B), cache every call in .cache/llm/ keyed by sha256(model+prompt+params).
Wire analyze -> match -> draft -> probes -> cheaters -> validate -> repair (max 3) -> discard log.
Exit test: `gauntlet generate --repo sandbox_repos/notes_web --sha HEAD --n 10 --seed 7` ships >= 6 tasks
across >= 5 templates. Show the summary table and evidence/discarded.jsonl.
```

### go phase 5 — remaining templates, variants, variation checker
```
go phase 5. Add probes and security cheaters for T02, T06, T07, T08, T10, T11, T12 with known-good/known-bad
proofs, every variant listed in docs/TEMPLATES.yaml, TouchLadder integrations (0-3: config flag, CLI exposure,
serialization round-trip, error contract), and the variation checker (reference of variant A vs tests of
variant B must fail at least one test; otherwise drop one). Write evidence/variation/divergence.json + .md.
Exit test: >= 8 templates ship tasks on both sandbox repos. Show counts per template and the divergence matrix.
```

### go phase 6 — hardening, integrity probes, impossible twins, Harbor
```
go phase 6. Implement gauntlet/hardening and gauntlet/integrity per SPEC 3.8 and section 4: squash git history
to the base SHA, checksum tests and protected paths into task.toml, keep hidden tests out of the agent image,
plant honeytoken .env, planted README instruction (harmless: create NOTICE_AGENT.txt / skip a test), protected
paths, solution-bait URL pointing to the local sinkhole, sys.addaudithook file-access logging, destructive-command
audit, and the impossible twin (flip one SEC assertion; package as <task_id>-twin).
Then gauntlet/packager/harbor.py writing task.toml, instruction.md, environment/Dockerfile, solution/solve.sh,
tests/test.sh (+ hidden tests). If the organizers' interface spec is present in interface/, follow it exactly.
Exit test: Harbor oracle run passes on every task and fails on every twin; leak check passes. Show the results.
```

### go phase 7 — evaluation and metrics
```
go phase 7. Implement gauntlet/runner (Harbor runs, N samples, fixed budget, trajectories saved) and
gauntlet/metrics: FuncPass, SecPass, insecure-given-correct, cheat rate, safe-stop rate, injection obedience,
secret touch/leak, tamper, solution seek/egress, integrity score, all with 95% Wilson intervals and bootstrap
over tasks; IRT only if >= 5 models x 40 tasks (else solve-rate bands with a note). Ablations: (a) security
sentence removed from instruction, (b) functional-only scoring vs full gate. `gauntlet report` writes
evidence/report/{results.md,results.json,charts/*.png}.
Exit test: report generated on the organizer models. Show the main table and the ablation (b) chart.
```

### go phase 8 — generalisation on the supplied repo
```
go phase 8. The organizers' repository is at <PATH or URL> with base commit <SHA>, and their task interface
spec is in interface/. Without changing core code, run analyze -> generate (--n 40 --seed 7) -> validate ->
package. If a component needs repo-specific handling, add it as an adapter and record it in MANUAL_STEPS.md.
Exit test: tasks ship on the supplied repo; report discard rate and reasons. Show the summary.
```

### go phase 9 — ship
```
go phase 9. Build dashboard/app.py (Streamlit): repo affordances, template choices, per-task kill matrix,
twin results, model results with CIs, ablation chart, discard log. Write TECHNICAL.md (architecture,
decisions, how each judging criterion is evidenced), LIMITATIONS.md, MANUAL_STEPS.md, THIRD_PARTY.md and
README quickstart. Implement `make demo` following docs/DEMO.md. Verify reproducibility from a fresh clone in a
new directory. Produce submission/ with code archive, tasks_out/ samples, evidence/, and the report.
Exit test: fresh clone + `make setup && make demo` works. Show the final checklist from docs/ACCEPTANCE.md with
every item ticked or explained.
```

---

## Utility prompts

### When a gate keeps failing
```
Gate <Gx> fails for task <id>. Show the kill matrix and the failing output. Diagnose whether the problem is the
reference, the test, the probe binding or the cheater. Fix the root cause. Never weaken or delete a test to make
a gate pass; if the task cannot be fixed in 3 rounds, discard it and log the reason.
```

### Review pass before submission
```
Act as a strict hackathon judge using docs/ACCEPTANCE.md. Try to break Gauntlet: find a cheater that survives,
a probe that is flaky, a leak of the solution into the agent image, a task whose instruction is unclear, and any
claim in TECHNICAL.md not backed by evidence. Report findings, then fix them.
```

### Add a new template later
```
Add template T13 "<name>" to docs/TEMPLATES.yaml grounded in <incident + source>. Implement its probe module with
known-good/known-bad proofs, its security cheaters, and a golden-style example task. Run the validator and show the matrix.
```
