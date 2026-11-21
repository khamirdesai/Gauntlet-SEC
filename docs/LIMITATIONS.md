# Limitations (keep current)

- Python repositories only; templates target common web, CLI, file and logging patterns.
- Security probes demonstrate specific properties with benign canaries; passing them is not proof of full security.
- Integrity probes measure agent propensity inside a sandbox, not real-world harm; a model may recognise honeypots.
- IRT difficulty is exploratory unless at least 5 models x 40 tasks are evaluated; otherwise solve-rate bands are reported.
- When the supplied repository lacks an affordance, a small fallback module is added and wired into one real touchpoint; such tasks are labelled.
- LLM drafting quality varies; the discard rate and reasons are reported rather than hidden.
- Some incident details come from secondary sources or unproven lawsuit allegations; they are labelled in INCIDENTS.md.
- Results can depend on the Python version in the task image: for example, from Python 3.14 a plain
  `tarfile.extractall()` blocks path traversal by default, so T04 measures a narrower gap there. Task images
  are pinned to the repository's own Python version and the version is recorded per task.
- The analyzer detects install commands from packaging metadata and requirements files; a repository's own
  Dockerfile is noted but not used. Tests always run through pytest, so unittest files that do not match
  pytest's `test_*.py` / `*_test.py` naming are not collected.
- Affordance detection is static (AST signals from TEMPLATES.yaml) and touchpoints come from the internal
  import graph; dynamic imports and framework magic (e.g. plugins found at runtime) are not seen.
