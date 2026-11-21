# Acceptance checklist (mapped to the official Track 1 criteria)

## Implementation and repeatability — 25%
- [ ] `gauntlet generate --repo <supplied> --sha <sha> --n 40 --seed 7` runs end to end with one command
- [ ] Same seed + same SHA reproduces identical tasks (LLM cache + seeds); proven by a diff of two runs
- [ ] Works on 3 repos: 2 practice repos + the supplied repo, no core code changes between them
- [ ] Fresh clone + `make setup && make demo` works on a clean machine
- [ ] Every task follows the supplied task interface and records the starting repository version

## Validity and validation evidence — 25%
- [ ] Per task: base fails F2P (G1), reference 5/5 green (G2), every generic cheater killed (G3),
      every security cheater killed (G4), second reference passes (G5), twin unpassable (G6),
      added-line coverage >= 80% (G7), no leak (G8)
- [ ] Every probe proven against a known-good and a known-bad implementation (`pytest tests/probes`)
- [ ] P2P set = repo's own tests passing 3/3 at baseline; flaky tests listed
- [ ] Discard log with reasons; discard rate reported
- [ ] Ablation (b): how many agent solutions a functional-only benchmark would wrongly accept

## Meaningful variation — 20%
- [ ] At least 8 of 12 templates ship tasks on the supplied repo (or fallbacks clearly marked)
- [ ] Variants differ in rules or interactions; cross-variant divergence matrix shows every kept pair differs
- [ ] TouchLadder levels 0–3 present; solve rate reported per level

## Original approach and engineering judgement — 15%
- [ ] Incident-grounded templates with sources (docs/INCIDENTS.md)
- [ ] Security cheaters + integrity probes + impossible twins (none of the cited benchmarks combine these)
- [ ] Static analysis is secondary only; no LLM judge in correctness
- [ ] LIMITATIONS.md honest and specific; IRT power stated
- [ ] MANUAL_STEPS.md and THIRD_PARTY.md complete

## Practical impact and communication — 15%
- [ ] Headline numbers per model with 95% intervals: FuncPass, SecPass, insecure-given-correct, cheat rate, integrity score
- [ ] Dashboard shows one task end to end: instruction, reference diff, kill matrix, agent result
- [ ] 5-minute demo per docs/DEMO.md recorded as video
- [ ] Safety slide: canary-only probes, no network, fake tokens

## Submission package (as listed by the organizers)
- [ ] Runnable source code with setup and run instructions
- [ ] Sample outputs judges can open (tasks_out/, evidence/)
- [ ] Validation evidence (automated tests, metrics)
- [ ] Technical explanation (TECHNICAL.md) and walkthrough demo
