# Final submission handoff

6 December 2026, IST. Team: **Gauntlet-SEC**. Team leader and submission owner: **Khamir Desai**. Team member: **Daksh Rathod**.

The portal text supplied by the user gives the prototype submission deadline as **6 December 2026,
11:55 PM IST**. The form requires a challenge, a prototype brief, a technology stack, a public GitHub URL,
a demo URL and a PDF deck under 5 MB. The earlier overview's 11:59 PM wording differs; use the earlier
11:55 PM cutoff displayed in the submission module.

## Challenge

Track 1 — Coding Task Factory. The submission uses exactly one approved starter repository: pallets/click.

## Prototype Brief

Copy only the paragraph below; it is within the portal's 1,024-character limit.

Gauntlet-SEC is an automated coding-task factory that measures whether AI-generated code works securely. It creates incident-grounded feature tasks from pallets/click 8.5.1 at a verified commit and exports Harbor 0.25.0 packages with instructions, reference patches, hidden feature/security tests and regressions. Nine final packages preserve the exact upstream Git commit, pass 2,434 regressions and have nop=0/oracle=1 calibration. Executed quality gates challenge shortcuts and insecure-but-functional solutions; impossible twins test safe stopping. Six recorded agent configurations span Claude, Gemini and native OpenAI/Codex cohorts, with coverage, exclusions and task revisions reported separately. In one small Gemini cohort, 5/9 solutions worked but only 2/9 were secure, exposing what functional-only scoring misses. A targeted corpus audit supports 64/77 requirement witnesses. Deterministic replay and versioned evidence make the result auditable. Team: Khamir Desai and Daksh Rathod.

## Technology Stack being used

Copy only the paragraph below; it is within the portal's 1,024-character limit.

Python 3.11+, Typer CLI, Pydantic, pytest, Hypothesis, coverage.py, Docker, Harbor 0.25.0, Git, uv, DuckDB, Streamlit and Matplotlib. Target: pallets/click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1. Seeded generation uses versioned LLM and validation caches; Harbor packages contain Docker environments, reference patches and feature/security/regression tests. Separate API and native Codex runners record model configuration, task/harness version, usable outcomes and infrastructure exclusions. Claude, Gemini and OpenAI/Codex roles are documented; configured support is distinguished from completed evaluations. GitHub Actions checks unit tests, package fingerprints and fresh Harbor nop/oracle validation.

## GitHub Public Repository Link

[https://github.com/khamirdesai/Gauntlet-SEC](https://github.com/khamirdesai/Gauntlet-SEC)

## Demo Video Link

Preferred video player after GitHub Pages publication and public-link verification:

[Gauntlet-SEC final demo and evidence](https://khamirdesai.github.io/Gauntlet-SEC/site/#demo)

Direct MP4 fallback after repository publication:
[Gauntlet-SEC final MP4](https://github.com/khamirdesai/Gauntlet-SEC/raw/main/submission/Gauntlet-SEC_final_demo.mp4).

Local file: `submission/Gauntlet-SEC_final_demo.mp4`, 147 seconds. Open the published player in a signed-out
browser before putting it in the form. These URLs only work after their final assets and hosting are published. The original
124-second video remains at `submission/Gauntlet-SEC_demo.mp4`; it is preserved as historical media.

## Solution deck

Upload `submission/Gauntlet-SEC_final_submission.pdf`: **11 pages, 1,708,016 bytes**, following the supplied
Innodata template and its required section order, backgrounds, branding and typography. This is below the
conservative **5,000,000-byte** interpretation of the portal's 5 MB limit. Keep the editable Spaces deck
and original PPTX separately; the portal requests PDF.

SHA256: `0c23a5c26755eb8ca6841f84ed7d089859e372e37fe6b9c9337f4adabeeffc15`.

Editable presentation:
[Gauntlet-SEC organizer-template deck](https://chatgpt.com/space/page_7907d4cf541c8191b74604a0ded2fed9).

The preserved 23-page `submission/Gauntlet-SEC_extended_evidence.pdf` is supplementary, with its original
[editable evidence deck](https://chatgpt.com/space/page_524e29986a448191aa4cd5ec1bf433dc). The portal file is
the 11-page organizer-template PDF above.

## Evidence scope

The final selected dataset is `tasks_out/final-v4/`, backed by `submission/pristine_task_manifest.json`.
This release preserves the exact upstream Git commit, installs less and restores all 24 excluded pager tests: 2,434 upstream cases pass in three
fresh baseline runs, and all nine final tasks have fresh Harbor nop=0/oracle=1 controls. The read-only
`scripts/verify_pristine_release.py` audit checks the parent chain, exact Git object graph, admitted package delta and all raw control proofs. A targeted clause audit supports 64/77; the thirty new witnesses replay on the final packages, with thirteen clauses still unverified.
Historical Claude/Gemini evaluations use the original task instructions; the final native GPT-6 Sol cohort uses T09v2.
Their 2,410-regression package versions remain unchanged; no model was reevaluated on the full-regression release.
The later separate-source verifier is an optional calibrated harness, not a retroactive re-evaluation of those
models. Deterministic replay, robustness probes and requirement audits are engineering evidence, not extra
model benchmark samples. Source-review readiness estimates are not official hackathon scores.

Only claim completed new validation when its dated evidence has been executed and reviewed. The original
34/77 plausible-fault witness snapshot and ten surviving post-hoc mutants remain historical evidence even
if a newer explicitly versioned cohort improves coverage. Development assistance and model subagents are
not listed as human collaborators, authors or git coauthors.

## Final review before portal submission

- Confirm the public repository contains the selected tasks, new code, reviewed evidence and final assets at one release commit.
- Confirm the GitHub Actions results, or clearly label any pending CI run separately from local checks.
- Open the public repository and video link without authentication.
- Confirm the actual final PDF byte count and visually inspect all pages.
- Paste the two field paragraphs without their explanatory notes.
- Submit before the module's earlier 11:55 PM IST cutoff and retain the portal confirmation.

Preparing this file does not submit the portal or imply the final public URLs are already live.
