# Unified workbench and recovery update — 8 December 2026

Owner: Khamir Desai. Member: Daksh Rathod.

The deployed workbench now uses one light surface system, a navy header, consistent typography and blue
primary actions across results, generation, browser checks, task inspection and the developer guide.
The earlier abrupt dark/light change between sections is removed. Colored verdicts indicate outcomes;
numeric counts and explicit expectations explain the same information without relying on color.

## Clearer results

- Cohort selection and search stay visible. Model-family shortcuts and pilot-only sorting are under
  **Filter options**, with the active family identified on the disclosure label.
- **Share & export** groups CSV, JSON, chart SVG, share links and scoring help. It is available in all
  three result views. Comparing configurations appears after a first selection.
- Original-source verification, archived report links and qualifications remain available in a dedicated
  provenance disclosure. The broad campaign's 6/36 usability warning stays visible in the main view.
- Tables, charts, matrices, dialogs and mobile cards share the light palette. The mobile heading and
  controls are more compact, with single-column result cards and legible numeric output.

Native HTML disclosure controls support Enter/Space, focus return, Escape and outside dismissal. Selecting
an action closes its popover. Skip navigation and vertical workspace keyboard navigation were improved.
The local UI guidance catalog had no exact disclosure-pattern match; native elements and behavioral
browser checks were used rather than treating an unrelated catalog result as a design requirement.

## Clearer task validation

Control cards state their expected outcome: accept the two references; reject the missing feature and
the feature-passing security fault. UTC timestamps use a human-readable format; the raw receipts retain
their original exact timestamps. Changed verdicts are announced without rewriting identical live-region
text on every poll. The real generator, tests, dataset, original cohorts and model counts are unchanged.

Submitting a job retains its ID in the URL. After three unsuccessful progress polls, **Resume progress**
reconnects to that same ID instead of creating another task. Reconnection reloads the published runner
configuration so a changed temporary tunnel endpoint can be recovered. Manual status refresh also reloads
configuration. Browser tests simulate a changed endpoint and assert exactly one POST throughout recovery.
Those simulated requests are UI fixtures, not fresh Harbor executions.

## PC-hosted recovery and its limits

The optional `scripts/supervise_live_runner.py` session watchdog restarts the fixed loopback API after a
process exit. It keeps the existing one-worker, two-slot queue and persisted six/hour, twelve/day limits.
An actual idle API termination/restart was tested: four completed jobs were preserved and public health
returned Docker-ready. This is an operations check, not a model observation or new task calibration.

A per-user login-service attempt was blocked by macOS permissions on the Desktop checkout. That service
was removed; no login agent remains installed. The working fallback is **session-level supervision**.
It does not start Docker, manage power, preserve a tunnel hostname after tunnel restart, or provide cloud
hosting. Fresh public execution still requires the owner PC, Docker and temporary HTTPS tunnel online.

## Validation scope

The refinement browser suite checks shared surfaces, disclosure behavior, keyboard navigation, cohort
warnings, 320–1440 pixel layouts, enlarged base font and mocked connection recovery. Existing suites cover
Python contract execution, package hashes, source corruption, HTTP errors, downloads, video seeking and
cohort exports. The original generator/server tests and read-only preservation audit are also rerun.
No official competition rank, complete accessibility certification or global design superiority is implied.
