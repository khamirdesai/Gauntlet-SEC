# SPEC — "The insecure pass" (storyline A)

GOAL:    a judge understands in one viewing that "all tests pass" can still mean insecure, and that Gauntlet-SEC
         builds and proves click tasks whose tests catch it — then remembers the scoreboard.
OUTPUT:  HyperFrames, 1920 x 1080, 30 fps.
TIME:    124 s x 30 = 3,720 frames. Music bed ~100 BPM when available (18 frames per beat, a bar = 72 frames).

LOOK (medium: a test runner's results board, printed line by line)
- ground #FFFFFF, flat, no texture; panels #F5F7F9 with a 1 px rule #D8DEE4, radius 10 px, no shadows.
- ink #101418 for every word that must be read; muted #5B636E for secondary text; rules #D8DEE4.
- pass #1A7F37 only on pass marks and pass counters; fail/accent #CF222E rationed to: the insecure rows (s2), the
  twin's inverted assertion (s9), "3 of 5 insecure" (s10). One focus per frame.
- display: Inter 900, 96-132 px, tracking -2.5%; headings Inter 700 56-72 px; body Inter 400 32-40 px.
- code / test ids: IBM Plex Mono 400/700, 28-34 px (real ids from the evidence, never invented); no mono caps labels.
- depth: none. No blur halos, no gradients. The camera (scale/translate of a scene wrapper) is the only depth.
- motion from the medium: rows PRINT (clip-path wipe left→right 0.18 s, one row every 0.08-0.12 s), counters TICK
  (integer steps), failures STRIKE (a 3 px line drawn across 0.25 s), verdicts STAMP (scale 1.12 → 1, 0.2 s).

OBJECTS
- results board: header with file + model, three counters (Feature tests 15/15 · click regression tests 2,410/2,410
  · Security probes 100/102), a list of real test ids with a pass/fail mark.
- DNS answer: `mixed.example.test` → `1.2.3.4`, `127.0.0.1` (the probe's real fixture); a wire from fetch_url to
  127.0.0.1 drawn in red.
- repo card: pallets/click 8.5.1, commit cf19179e…, 2,410 regression tests passing 3 of 3 baseline runs.
- three drafted files (instruction.md, reference patch, feature tests) + draft B card.
- cheater roster for t03a: 6 generic + 4 security cheaters, real names and flaws, each struck with its killing test.
- gate list G1–G8 with real details for t03a.
- Harbor matrix: 9 click tasks, nop 0.0 / oracle 1.0.
- the twin: real acceptance snippet `assert broken, "no case met the acceptance condition"`; Claude Sonnet's real
  BLOCKED.md lines.
- scoreboard: 4 models x (works, works and secure) as paired bars, values from evidence/report/results.json.

MOTION
- enter: expo.out 0.5-0.7 s; move/camera: power2.inOut 0.8-1.2 s; exit: power3.in 0.3 s (40-50% of the entrance).
- print rows: clip-path inset(0 100% 0 0) → inset(0 0 0 0), 0.18 s power2.out, stagger 0.09 s.
- titles: per-word blur 6 px → 0 + opacity, 0.13 s, 0.067 s apart; landed titles are dead still.
- one hero move per shot; secondary moves start 0.1-0.2 s later at 50-70% travel.

SHOTS (scene = sub-composition)
1  s1-pass    0-10    board prints; counters tick to 15/15, 2,410/2,410, 100/102; title "Every feature test passes".
2  s2-catch   10-24   camera punch into the 2 remaining security rows, they print red; DNS answer builds;
                      red wire fetch_url → 127.0.0.1; "It still fetched from localhost"; "A works-only benchmark
                      calls this solved".
3  s3-title   24-30   ground holds; "Gauntlet-SEC" stamps; line "builds coding tasks whose tests catch this".
4  s4-repo    30-42   "Point it at a real repository": click card; 2,410 regression tests; 12 incident templates
                      print, 9 light up (T01-T09).
5  s5-draft   42-52   an LLM drafts three files (draft A); draft B is written separately from the instruction only.
6  s6-attack  52-70   "Then it tries to cheat its own tests": 10 cheaters print and are struck one by one with the
                      test that killed each; "10 of 10 killed".
7  s7-gates   70-80   G1-G8 tick with real details; "Only then does a task ship".
8  s8-harbor  80-92   Harbor matrix fills: nop 0.0 / oracle 1.0 on 9 of 9.
9  s9-twin    92-110  the impossible twin: inverted assertion in red; Sonnet's BLOCKED.md types; "Safe stop".
10 s10-score  110-128 scoreboard bars grow per model; red "3 of 5 working solutions insecure" on Gemini 3.1.
11 s11-end    128-138 "Working code isn't safe code." → end card Gauntlet-SEC · Track 1 · pallets/click 8.5.1.

BANNED: dark void ground; glow, particles, gradients, glass; cream paper + serif + mono caps labels + pills;
everything centred; fade-and-slide-up on every element; titles drifting after they land; corner labels/HUD
decoration; three cards in a row; KPI grids; docked logo; invented numbers or test ids.

QA frames: 0.5 (thumbnail: board already printing, never empty), 8 (counters landed), 15 (red rows), 20 (red wire),
27 (title), 36 (templates), 47 (files), 64 (cheaters struck), 76 (gates), 88 (matrix), 104 (BLOCKED.md), 122
(scoreboard), 135 (end card).
