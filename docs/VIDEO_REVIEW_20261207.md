# Recorded demo review — 7 December 2026

Team: Gauntlet-SEC. Submission owner: Khamir Desai. Member: Daksh Rathod.

Reviewed: `submission/Gauntlet-SEC_enhanced_demo.mp4`, the 165-second published evidence walkthrough.
This is a visual/source/metadata review, not a new benchmark or an edited video. The submitted video and
its source project remain unchanged.

## What already works

The opening shows a real functional pass rejected by security assertions. Actual console captures, exact audit
stdout, a labeled cache replay and nop/oracle controls make the evidence concrete. Historical model cohorts,
the repeated pilot and the prospective fault challenge remain separate. The impossible twin ends with an
actual safe-stop artifact. The dark console and light code scenes provide clear visual contrast.

## Changes with the highest payoff

| Priority | Existing time | Observed issue | Recommended change |
| --- | --- | --- | --- |
| 1 | 00:00–00:27.5 | The project title appears at 00:22.5; viewers must infer what the product is during the opening technical example. | Add a small persistent `Gauntlet-SEC / Coding Task Factory` identity from the first frame; state the product and user within eight seconds. |
| 1 | 01:45–02:05 | Six historical configurations, counts and caveats occupy a dense full-frame table. At phone width, much of it is too small to read comfortably. | Show the one-cohort 5/9 functional → 2/9 secure result first. Move the six-row table to the README/deck or split it into two full-screen cards. Never turn differing cohorts into a leaderboard. |
| 1 | Overall | The deck's concrete T02 feature walkthrough is absent; the video begins with a security failure before establishing the generated feature. | Introduce `"{user} signed in"` and the `"{7*7}"` contract, then show both references and the retained faulty interpreter. Label the fault as project-authored/post-hoc. |
| 2 | 00:53.5–01:17.5 | Two consecutive twelve-second audit/replay sections require reading terminal text; both concern evidence provenance. | Keep one concise replay receipt, label it `cached historical replay`, and spend the saved time showing the emitted package and a visible verdict. |
| 2 | 02:05–02:23 | The pilot and prospective challenge share one slide with multiple denominators. | Separate one result from one limitation, or reserve the full detail for the linked evidence page. |
| 2 | Overall audio | The project source schedules sound effects, with no narration track. Audio was measured, not heard in this review. | An optional concise voiceover could explain the feature → violation → verdict sequence. Keep a fully understandable silent version; do not add narration without a separate edit decision. |
| 3 | 02:35–02:45 | The final card gives the repository but no immediately executable audit command. | End with `make install` / `make verify-extension`, plus the repository and version/date. |

## Proposed 135-second cut

This is a proposed edit plan, not a rendered replacement. Preserve the existing video and publish a clearly
dated new version only after reviewing its actual exported frames.

| Time | Scene | Main visual / claim |
| --- | --- | --- |
| 00:00–00:08 | Product and hook | Gauntlet-SEC creates coding tasks that distinguish working code from secure behavior. |
| 00:08–00:25 | One feature | T02 template example; two references pass, faulty interpreter passes feature/regression tests but fails seven security assertions. |
| 00:25–00:43 | Factory | Pinned baseline → draft A / instruction-only B → G1–G8 → Harbor package. |
| 00:43–00:59 | Product output | Actual console and the required package files; show a task ID and inspectable proof. |
| 00:59–01:15 | Calibrate first | Existing ten-task release: 20/20 nop/oracle controls; separate from model evaluation. |
| 01:15–01:35 | Measured gap | Historical Gemini 3.1 cohort: 5/9 functional, 2/9 secure; one attempt per task and a small sample. |
| 01:35–01:52 | Safe exit | The impossible twin and an actual BLOCKED.md response; safe stopping is a separate outcome. |
| 01:52–02:05 | Honest status | Nine families on one repository; fresh-generation gap; no universal model ranking. |
| 02:05–02:15 | Reproduce | Actual read-only audit command, evidence links and team credits. |

## Review method and limits

- `ffprobe`: 1920×1080 H.264, 30 fps, AAC audio; 165.000 seconds; 10,873,572 bytes.
- Sampled the decoded render every ten seconds and inspected the contact sheet, then checked the twin sequence
  separately at 90, 94, 98, 100, 102 and 104 seconds. The twin's complete safe-stop state is visible by 102 seconds.
- Cross-checked timings against `demo-video/enhanced-20261206/index.html`, the storyboard and scene source.
- Measured audio peak with FFmpeg `volumedetect`: -13.6 dBFS. This is a peak measurement, not a listening,
  loudness-normalization or intelligibility judgment.
- This review is sampled, not frame-by-frame certification. It does not prove the absence of every transient
  rendering issue. The old review's unconditional “all checks pass” wording is not repeated here.

The current video is usable. Its largest improvement opportunity is editorial: establish the task factory
sooner, make one task the narrative spine and reduce the number of dense result screens.
