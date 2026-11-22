# Manual steps

Record every manual fix or correction here (date, task id, what and why).

| Date | Task / file | What | Why |
|---|---|---|---|
| 2026-11-21 | docs/TEMPLATES.yaml | Renamed generic cheater ids `G1_stub`…`G6_happy_path_only` to `gen_*`; reworded `gen_hardcoded_literals` | Kit data edit, not a generated-output fix: ids collided with gates G1–G8 (docs/DECISIONS.md D6, D7) |
| 2026-11-22 | docs/TEMPLATES.yaml | Added `affordance:` kind to every template; added `@router.post/put/patch/delete` to T11 signals | Kit data edit: the analyzer needs a kind per template, and T11 saw only GET routes (D24) |
| 2026-11-22 | docs/TEMPLATES.yaml | Added `contract:` blocks for T01, T03, T04, T05, T09; clarified wording after adversarial review (T04 zip symlink encoding and export format, T05 variant c drops secret-named fields, T09 FREEZE case-insensitive) | Contract API (D2) for the probe library; wording made the probes' requirements explicit (D4) |
| 2026-11-22 | examples/handmade/t03b_notes_web_url_import | Hand-made sample task (written by agents, then edited by hand): F2P test values changed so they no longer repeat the instruction's examples (G8), `spec_literals` declares the audit-line format | Sample task for the phase 3 exit test; the edits fixed real leaks the validator found |
| 2026-11-22 | gauntlet/probes/t03_ssrf.py | Two requirement sentences reworded to be variant-neutral ("an allowlist of hosts, where there is one, never exempts them") | They mentioned allowed_hosts, which exists only in variant a |
