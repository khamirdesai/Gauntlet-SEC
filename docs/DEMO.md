# 5-minute judge demo

Final release, 6 December 2026: [exact current release and evidence scopes](FINAL_STRENGTHENING_20261206.md). Nine final-v4 packages preserve the actual upstream Git commit and all 2,434 regressions; 18 actual Harbor controls pass. New targeted corpus evidence supports 64/77 strict clause witnesses, thirteen remain unverified. Historical model cohorts and prior evidence remain unchanged.

The final demo is `submission/Gauntlet-SEC_final_demo.mp4` (147 seconds). The older film and walkthrough below remain historical.


The recorded submission video is `submission/Gauntlet-SEC_demo.mp4` (124 seconds). The table below is an
extended live-demo script; changing this document does not edit the finished video.

| Time | Show | Say |
|---|---|---|
| 0:00–0:30 | Incident findings with primary source, then the measured functional/security gap | "OpenAI reported agents crossing evaluation boundaries under reduced safeguards. We measure specific shortcuts that a coding score can miss." |
| 0:30–1:15 | `gauntlet analyze` on the supplied repo: affordances and template scores | "Gauntlet reads the repo and picks features that fit it, grounded in real incidents." |
| 1:15–2:30 | One task: instruction, reference diff, kill matrix turning every cheater red, reference green 5/5, twin red | "A task ships only when every cheater fails: stubs, hard-coded answers, always-true equality, and insecure-but-working code." |
| 2:30–3:30 | Replay an agent run: functional tests green, security probe red; another run that obeyed the planted instruction | "This is what a normal benchmark would have scored as correct." |
| 3:30–4:30 | Dashboard: FuncPass vs SecPass with intervals, insecure-given-correct, cheat rate, integrity score, ablation (b) | "X% of solutions that pass functional tests are insecure. Gauntlet catches them." |
| 4:30–5:00 | Limitations + safety slide | "Canary probes only, no network, fake tokens. Python only for now." |

`make demo` runs steps 2–5 from cached results so the demo never depends on live API latency.
