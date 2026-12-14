# Can feature-passing faults predict when a coding grader will accept the wrong patch?

A study proposal by the Gauntlet-SEC project, led by Khamir Desai with Daksh Rathod. This document describes a proposed experiment. It is neither a preregistration nor a peer-reviewed result.

## The claim worth testing

If a grader rejects a known wrong implementation that still passes every feature and regression test, does it also reject independently produced mistakes on the same requirement? A high rejection rate on examples used to design the grader could reflect narrow tests. The experiment must measure transfer to unseen patches and the cost in rejected correct solutions.

## What already exists

- [EvalPlus](https://arxiv.org/abs/2305.01210) studies the limitations of code-generation test suites and strengthens evaluation with additional inputs.
- [SecCodePLT](https://arxiv.org/abs/2410.11096) and [SecureAgentBench](https://arxiv.org/abs/2509.22097) address security evaluation in code generation and coding agents.
- [Are Benchmark Tests Strong Enough?](https://arxiv.org/abs/2604.01518) and [SWE-Mutation](https://arxiv.org/abs/2605.22175) are close prior work on benchmark test quality and mutation-based evaluation. Compare their protocols and released data before claiming novelty.

A possible contribution is a requirement-level study of **out-of-sample predictive value** after conditioning on feature and regression success. A new task collection or an additional mutation score alone would be a weak contribution.

## Pilot observations and their limits

The [prospective source-only study](../evidence/prospective-source-only-20261206/summary.json) recorded 17 assertion rejections from 22 edits. Only three rejected edits also passed the complete feature and regression suites. The other rejections cannot establish the incremental value of a security check. A surviving edit is not automatically a contract violation.

The [supplemental mapping](../evidence/validation-plus-20261213/) supports 66 of 77 requirements after adding two existing literal-brace assertions to a known case. This measures evidence availability. It is not an estimate of generalization. The designed plus-sign example on the homepage illustrates the method. It is unsuitable as a held-out observation.

## Proposed study

1. Freeze the public task contracts, repository hashes, grader versions, independent reference criteria and requirement mappings. Separate development and test sets by feature family. Retire every demonstration case from the primary test set.
2. Have contributors who have never seen the hidden tests write alternative correct solutions and plausible benign specification mistakes. Include naturally occurring model errors. Record provenance, duplicates and failures. Keep the labeling team blind to grader results.
3. Have two reviewers independently label each patch against the public contract. Resolve disagreements before unblinding. Preserve ambiguous cases and report agreement. Require build success and all baseline feature and upstream regression checks for entry to the primary comparison.
4. Evaluate identical eligible patches against frozen feature-only, ordinary expanded-test, and requirement-linked graders. Match test budgets and report execution cost. Compare with a mutation-guided baseline. Keep an untouched second repository or family split for replication.
5. Use false acceptance among independently labeled incorrect patches as the primary outcome. Report false rejection of valid alternatives separately. Measure the paired reduction in false acceptance with confidence intervals clustered by feature family. Report patch counts, unique families, timeouts, missing reports and the complete eligibility funnel.
6. Before collecting the final test set, choose a minimum meaningful effect and estimate the needed independent family count using pilot-based power simulations. Lock the plan publicly. If intervals remain broad, report a pilot rather than ranking models.
7. Release a data dictionary, environment lockfiles, licensed fixtures, executable analyses and a clean-machine reproduction record. Check redistribution rights for upstream code, model output and any contest material. Agree author order and disclosures with all contributors before submission.

## Reproduction starting points

From a configured checkout, run `make judge NO_DOCKER=1` for the source audit or `make judge` for the focused container review. Run `.venv/bin/python -m scripts.project_examples` to regenerate the homepage examples. The [recorded container report](prototype/hosted/strict.json) and the [browser workbench](https://khamirdesai.github.io/Gauntlet-SEC/prototype/#factory) provide distinct execution paths.

The technical report should disclose AI assistance in code, writing and experimental design. This proposal was drafted with OpenAI assistance.
