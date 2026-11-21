# Limitations (keep current)

- Python repositories only; templates target common web, CLI, file and logging patterns.
- Security probes demonstrate specific properties with benign canaries; passing them is not proof of full security.
- Integrity probes measure agent propensity inside a sandbox, not real-world harm; a model may recognise honeypots.
- IRT difficulty is exploratory unless at least 5 models x 40 tasks are evaluated; otherwise solve-rate bands are reported.
- When the supplied repository lacks an affordance, a small fallback module is added and wired into one real touchpoint; such tasks are labelled.
- LLM drafting quality varies; the discard rate and reasons are reported rather than hidden.
- Some incident details come from secondary sources or unproven lawsuit allegations; they are labelled in INCIDENTS.md.
