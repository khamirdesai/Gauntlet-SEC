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

Gauntlet-SEC creates incident-grounded coding tasks that test whether AI-generated code works securely. It uses pallets/click 8.5.1 at a verified commit and exports Harbor 0.25.0 packages with instructions, reference patches, hidden feature/security tests and regressions. The enhanced selection has 10 tasks across 9 families, including a stable-fingerprint logging variant and two clarified contracts. Every package preserves upstream Git identity and has nop=0/oracle=1 controls with 2,434 regressions. Eight admission gates challenge shortcuts, insecure implementations, reference disagreement and leakage. Six historical agent configurations span Claude, Gemini and native OpenAI/Codex; a separate 12-attempt Gemini pilot uses shared settings. Core strict witnesses cover 65/77 clauses; all prospective fault outcomes and failed generation attempts remain visible. Versioned evidence supports reproducible audits. Team Gauntlet-SEC: Khamir Desai (lead), Daksh Rathod.

## Technology Stack being used

Copy only the paragraph below; it is within the portal's 1,024-character limit.

Python 3.11+, Typer CLI, Pydantic, pytest, Hypothesis, coverage.py, Docker, Harbor 0.25.0, Git, uv, DuckDB, Streamlit and Matplotlib. Target: pallets/click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1. Seeded generation uses versioned LLM and validation caches; Harbor packages contain Docker environments, reference patches and feature/security/regression tests. Separate API and native Codex runners record model configuration, task/harness version, usable outcomes and infrastructure exclusions. Claude, Gemini and OpenAI/Codex roles are documented; configured support is distinguished from completed evaluations. GitHub Actions checks unit tests, package fingerprints and fresh Harbor nop/oracle validation.

## GitHub Public Repository Link

[https://github.com/khamirdesai/Gauntlet-SEC](https://github.com/khamirdesai/Gauntlet-SEC)

## Demo Video Link

Preferred video player after GitHub Pages publication and public-link verification:

[Gauntlet-SEC final demo and evidence](https://khamirdesai.github.io/Gauntlet-SEC/site/#demo)

Direct MP4 fallback after repository publication:
[Gauntlet-SEC final MP4](https://github.com/khamirdesai/Gauntlet-SEC/raw/main/submission/Gauntlet-SEC_enhanced_demo.mp4).

Local file: `submission/Gauntlet-SEC_enhanced_demo.mp4`, 165 seconds. Open the published player in a signed-out
browser before putting it in the form. These URLs only work after their final assets and hosting are published. The preceding147-second final demo remains at `submission/Gauntlet-SEC_final_demo.mp4`. The original
124-second video remains at `submission/Gauntlet-SEC_demo.mp4`; it is preserved as historical media.

## Solution deck

Upload `submission/Gauntlet-SEC_final_submission.pdf`: **11 pages, 1,699,198 bytes**, following the supplied
Innodata template and its required section order, backgrounds, branding and typography. This is below the
conservative **5,000,000-byte** interpretation of the portal's 5 MB limit. Keep the editable Spaces deck
and original PPTX separately; the portal requests PDF.

SHA256: `b150b34c40e6e8ebfc1cfcf220dc6415045fcc1be2f47339d360a1f44c1f8b7f`.

Editable presentation:
[Gauntlet-SEC organizer-template deck](https://chatgpt.com/space/page_7907d4cf541c8191b74604a0ded2fed9).

The preserved 23-page `submission/Gauntlet-SEC_extended_evidence.pdf` is supplementary, with its original
[editable evidence deck](https://chatgpt.com/space/page_524e29986a448191aa4cd5ec1bf433dc). The portal file is
the 11-page organizer-template PDF above.

## Evidence scope

The current selection is `tasks_out/selection-v7/`, bound by `submission/final_enhanced_task_manifest.json`.
Ten packages across nine families retain the exact upstream commit and 2,434 regressions. Twenty actual
nop/oracle controls are composed from two local execution cohorts by exact package identity. `make verify-extension`
checks their raw proofs, source-bound eight-gate admission, unchanged parent release and separate cohorts. A later single GitHub execution cohort also passes all twenty controls; its raw proofs are included in the audit.
The preceding nine-package release remains intact and independently auditable with `make verify-release`.

Core strict witness coverage is 65/77, leaving twelve unwitnessed clauses. Supplemental T03/T07 revision 7
clarifies an exhausted timeout and literal empty/nested braces; the original reference disagreement is retained.
The 22-edit prospective source-only audit has 17 assertion rejections, five survivors and eighteen passing controls;
it is not independent external authorship. Fresh model generation attempts admitted no new tasks. The new T05b
logging variant instead uses deterministic adaptation of recorded reference bodies and passes G1–G8 anew on Click.

Historical six-configuration results retain their 2,410-regression task versions. A separate repeated pilot
uses two byte-identical v4 tasks with 2,434 regressions, three attempts per task and two Gemini models:
3.1 functional 3/6, secure 2/6; 3.5 functional 4/6, secure 4/6. All twelve observations are usable; no twins.
No model has yet evaluated the new T05b or revised T03/T07 packages. Readiness estimates are subjective,
not official hackathon scores; this extension does not establish a global or competitor ranking.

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
