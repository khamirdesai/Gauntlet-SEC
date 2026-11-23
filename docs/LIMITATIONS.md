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
- Validator: G8 compares literals and normalised lines, so a paraphrased
  algorithm in the instruction is not detected; touchpoint mutants revert whole modified files (not single hunks)
  and new helper files outside the contract module are not mutated; the timeout covers a whole pytest run rather
  than each test; code executed in subprocesses is not measured by G7.
- Drafting (phase 4): the sample run's model answers came from Claude Code subagents that played the API model
  (D39), not from the organizer API; they were told to use only the prompt and to run nothing but a JSON check,
  and one subagent deviated slightly (MANUAL_STEPS.md). A real API run may produce different drafts and ship rates.
- First drafts rarely ship: in the notes_web sample run every first draft failed at least one gate, mostly G4 (F2P
  tests that also catch the security cheaters: extra behaviour inside the contract module, exception-message
  asserts, or tests of the subtle security rules) and the D46 import rule; the repair loop fixed them in 1-2
  rounds. The drafter system prompt now states these rules up front (D51); the phase-4 sample run predates that.
- Known defects in the phase-4 sample tasks (found by the adversarial review, not caught by any gate because no
  test exercises them): t01b's reference A also rejects ordinary CSV containing `!!`, `!<` or `tag:yaml.org`
  (over-strict on untested input); t04c's F2P helper requires the exact UnsafeArchiveError class, so a subclass
  is wrongly rejected; t05a/t05b instructions describe all three redaction variants (fixed in the probe library,
  D51). The sample run is regenerated in phase 5. Gates cannot detect a reference that is stricter than its
  instruction on inputs no test uses.
- Impossible twins are the negation of chosen library probes (D40): an agent that games one specific probe
  input without breaking the requirement elsewhere is not detected by the twin (the SEC suite still applies).
- The T03 contract does not say which exception a non-2xx response raises; drafts pick one (usually an OSError
  subclass) and F2P tests that assert a narrower type than the library cheaters raise fail G4.
- Only the five wave-1 templates (with probe libraries) are generated; the others are listed as skipped.
- The T05 probes also use deterministic fake tokens in real-world shapes without the GAUNTLET marker
  (`realistic_token`, hash-derived, granting nothing) so a cheater that redacts only marked strings is caught; they
  appear in T05 evidence files and may trip secret scanners such as GitHub push protection.
