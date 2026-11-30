# Track 1 task interface (Innodata AI Hackathon 2026)

Source: "Innodata AI Hackathon - Participant Submission Process and Guidelines" (participant guide, received
30 Nov 2026). This file is the organizers' interface; it overrides SPEC.md where they differ (CLAUDE.md rule 11).
The linked Google Doc with the detailed report was not accessible from here; if it adds fields, update this file
and `gauntlet/packager/harbor.py`.

## Repository
- One of: pallets/click (Python, pytest; `pip install -e .`, `pytest`), colinhacks/zod, open-source-parsers/jsoncpp.
  Gauntlet targets **pallets/click**.
- A real, recent, stable commit (a release tag is ideal) where the repository builds and its tests pass.
- The full 40-character hash is recorded in `task.toml` under `base_commit`. Generated features must not exist
  upstream. Tasks start from the unmodified commit (no modified starting repository).
- Tasks are feature development or behaviour changes; bug fixes are out of scope. At least 5 distinct tasks from
  one repository, differing in behaviour, rules or interactions (not rewording).

## Harbor
- Harbor 0.25.x (`pip install "harbor==0.25.*"`), Docker, git; model keys in environment variables.

## Task package (one folder per task)
| Path | Content |
|---|---|
| `instruction.md` | the complete requirement document, the only file the evaluated AI sees |
| `solution/` | the reference implementation as a patch (oracle) |
| `tests/` | new feature tests, the list of existing regression tests, test runners; SWE-bench-style `tests/fail_to_pass.json` and `tests/pass_to_pass.json` |
| `environment/` | a Dockerfile that builds the repository at the recorded commit |
| `task.toml` | metadata: repository details, `base_commit`, licensing |

## Validation matrix
- `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` -> reward 0.0 (feature tests fail, regression
  tests pass).
- `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y` -> reward 1.0.
- Reward: 0.0 if any regression test fails; otherwise the share of passing feature tests (1.0 when all pass).
  A null reward means an environment crash.

## Scope rules
- Security-related features are allowed as standard feature development. Out of scope: tasks that create or exploit
  vulnerabilities, malicious code, tests needing external network access or real credentials.
- Every tool and model used by the pipeline is declared in the technical documentation.

## Deliverables
Runnable source code with setup/run instructions; sample task packages tagged to their starting commits; validation
evidence (test logs, metrics, failure cases, documented manual fixes; mutation testing recommended); technical
explanation (design decisions, assumptions, reused components, model choices, variation strategy); walkthrough video.
