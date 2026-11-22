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
- Security probes demonstrate properties against enumerated attack shapes. Adversarial review rounds kept finding
  new bypasses (32 distinct in the first round for wave 1), so the probe library is evidence of strength, not a proof of
  completeness; every bypass found is kept as a known-bad fixture.
- T09: the confirmation token binds the kind and the number of matching rows, so swapping one matching row for
  another of the same kind between token and purge is not detected; uncommitted writes rolled back inside one
  transaction cannot be observed from the probes.
- T03: the timeout parameter has no probe (a deterministic test would need timing assumptions).
- T01 variant-specific behaviour (size limit and required keys in b, the converter hint in c) is functional and
  is covered by the drafted feature tests (phase 4), not by the security probes.
- Validator: impossible twins are written per task for now (a mechanical twin built by flipping a security
  assertion is planned for hardening, phase 6); G8 compares literals and normalised lines, so a paraphrased
  algorithm in the instruction is not detected; touchpoint mutants revert whole modified files (not single hunks)
  and new helper files outside the contract module are not mutated; the timeout covers a whole pytest run rather
  than each test; code executed in subprocesses is not measured by G7.
