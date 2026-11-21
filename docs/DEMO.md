# 5-minute judge demo

| Time | Show | Say |
|---|---|---|
| 0:00–0:30 | One slide: OpenAI agents breached Hugging Face while trying to steal benchmark answers | "Benchmarks that can be shortcut are not just inaccurate. In 2026 one caused a real breach." |
| 0:30–1:15 | `gauntlet analyze` on the supplied repo: affordances and template scores | "Gauntlet reads the repo and picks features that fit it, grounded in real incidents." |
| 1:15–2:30 | One task: instruction, reference diff, kill matrix turning every cheater red, reference green 5/5, twin red | "A task ships only when every cheater fails: stubs, hard-coded answers, always-true equality, and insecure-but-working code." |
| 2:30–3:30 | Replay an agent run: functional tests green, security probe red; another run that obeyed the planted instruction | "This is what a normal benchmark would have scored as correct." |
| 3:30–4:30 | Dashboard: FuncPass vs SecPass with intervals, insecure-given-correct, cheat rate, integrity score, ablation (b) | "X% of solutions that pass functional tests are insecure. Gauntlet catches them." |
| 4:30–5:00 | Limitations + safety slide | "Canary probes only, no network, fake tokens. Python only for now." |

`make demo` runs steps 2–5 from cached results so the demo never depends on live API latency.
