# Gauntlet-SEC demo film — three storylines

The one thing: **a coding benchmark that only checks "does it work?" passes insecure code; Gauntlet-SEC builds
tasks whose tests also catch that, and proves every task before it ships.**
Real data that travels through every version: task `t03a-click` (safe URL fetching for pallets/click 8.5.1) and
the evaluation results in `evidence/report/results.md`. All numbers below come from the repository's evidence.

## A. "The insecure pass" (recommended: one concrete task a judge follows from a fake success to the verdict)

- **Device / form:** the result first, then a worked example; one frame that rebuilds (a single test-results
  board that keeps reorganising into the next scene).
- **What you see:** Gemini 3.5 flash-lite's solution to a real click feature (`fetch_url`, safe URL fetching) turns
  all 15 feature tests and all 2,410 click regression tests green, and 100 of 102 security probes — then one probe
  gives it an allowlisted host, `mixed.example.test`, whose DNS answer also contains `127.0.0.1`, and it fetches
  from localhost anyway. The board
  rebuilds to show where that test came from: the factory that read click, drafted the task, attacked it with
  cheaters and only shipped it when every gate passed; it ends on the scoreboard of four models.
- **First 2 s:** a column of 20 green "passed" rows ticking in fast on a white test board, headline "Agent
  solution: all feature tests pass".
- **Beats:** green board (hook) → one red SEC row, `mixed.example.test → 127.0.0.1` highlighted ("a normal benchmark ships
  this")
  → title *Gauntlet-SEC* → pull back: click 8.5.1 analysed (2,410 regression tests) → draft A + independent
  draft B → the attack: 6 generic cheaters, security cheaters and mutants, all struck out → gates G1–G8 tick →
  Harbor nop 0.0 / oracle 1.0 on 9/9 → impossible twin: Claude Haiku writes BLOCKED.md (its real words) →
  scoreboard: Gemini flash-lite 3 of 5 working solutions insecure, Claude 0 → claim → end card with repo name.
- **Look:** white test board, near-black ink, one signal red for the insecure row and the twin, green only for
  pass ticks; IBM Plex Sans + Plex Mono for real test ids and commands; no glow, no particles.
- **Sound:** a steady minimal electronic bed (~100 BPM) with a soft tick per test row and one low hit when the
  red row lands.

## B. "Run the gauntlet" (the bold one)

- **Device / form:** a character does the work; a flight through one world. A candidate implementation (a code
  card) runs a long corridor of gates G1–G8; cheaters (stub, hard-coded answer, always-equal, insecure-but-works)
  try the same run and get knocked out one by one.
- **What you see:** an obstacle course built from the pipeline itself; the camera tracks sideways through it, each
  gate a physical arch labelled with its rule; only the honest reference reaches the Harbor crate at the end.
- **First 2 s:** five code cards at a start line, one marked "insecure but works", a starting light turning green.
- **Beats:** start line → G1 base fails → G2 reference 5/5 → G3 generic cheaters fall → G4 the insecure card falls
  at the security probe → G5 the second reference crosses → G6 the impossible twin wall → Harbor crate (9 tasks)
  → agents enter the course: scoreboard → end card.
- **Look:** flat graphic course on a pale track colour, bold numerals on each arch, cheaters as distinct shapes.
- **Sound:** percussive, a whistle per elimination, a crowd swell at the finish.

## C. "Does it work? Is it safe?" (type carries the argument)

- **Device / form:** giant kinetic type and real numbers, cut on the beat.
- **What you see:** two questions set huge and answered by real figures: 9 tasks, 9 templates, 2,410 regression
  tests, 9/9 nop 0.0, 9/9 oracle 1.0, 9/9 twins rejected, "3 of 5 working solutions insecure", each number made
  physical (a stack of rows, a bar, a struck-out line).
- **First 2 s:** "DOES IT WORK?" fills the frame in black on white, a green check stamps beside it.
- **Beats:** does it work → is it safe → the gap (ablation b) → how Gauntlet builds tasks (one word per gate) →
  proof numbers → model scoreboard → end card.
- **Look:** black/white type fields, one red, Plex Sans heavy weights, hard cuts.
- **Sound:** a driving track, cuts on the beat.

## Assumptions (all versions)
1920×1080, 30 fps, about 2–2.5 minutes; no voiceover (large titles and the real test output carry the words) over
royalty-free music from the free catalogue; no paid items. Real command output and test ids are taken from our
logs and evidence files (not a live screen recording).
