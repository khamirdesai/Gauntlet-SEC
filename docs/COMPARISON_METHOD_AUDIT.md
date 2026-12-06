# Comparison coverage and method audit

5 December 2026 IST. Submission owner: Khamir Desai. Read-only audit of retained local comparison evidence; no fresh GitHub query, competitor execution, or score change is implied.

## What the existing counts actually cover

| Count | Verified meaning in retained files | What it does not mean |
|---:|---|---|
| 944 | Repository-result rows returned by 15 cached GitHub search pages | Unique projects or registered teams |
| 438 | Unique repository names in the union of those pages | All public hackathon entries |
| 427 | Discovered repository receipts containing a commit SHA | 427 inspected implementations |
| 406 | Receipts containing readable README text | 406 eligible submissions |
| 155 | Repositories admitted by the Track 1 keyword screen, each with a recursive tree and visibility checklist | 155 verified competitors or executed factories |
| 17 | Selected-source readiness judgments, including Gauntlet-SEC; 16 peers | Deep inspection of all 155 candidates |
| 88 | READMEs classified as explicitly Track 2 by the existing heuristic | The complete visual-task field |
| 163 | READMEs with no direct Track 1 match under that heuristic | Irrelevant work; this group contains additional visual projects |
| 32 | No readable README in the original receipt | Failed implementations or empty repositories |

All 438 directory tree-truncation flags are false, but **283 trees were not inspected**; false must not be interpreted as complete inspection. The 155 candidate trees are present and non-truncated. Fourteen candidate rows have self-described India-event clues, plus Gauntlet's user-specified identity. Across the full directory there are 34 self-described India clues, four New York clues, 399 unverified identities, and our user-specified identity. These are repository signals, not registration verification. Deduplication is by repository name, not team, submission, fork lineage, or shared codebase.

The latest post-redesign table retains 17 judgments and changes only our clarity score, 92 to 93. Its stated approximately ±10-point band is assessor sensitivity, not a calibrated statistical interval. It establishes no sole winner. The 138 other Track 1 candidates have visibility points but no readiness judgment.

## Concrete coverage and method gaps

1. **The current comparison is Track 1 only.** Track 2 has no readiness scores in `FINAL_SCORES.json`; applying that table to the whole event omits a major part of the field.
2. **Track classification misses undeclared visual work.** `work/build_competitive_scorecard.py` recognizes Track 2 phrases only in the first 100 README lines. `2-BrainCells/labreport-vlm-bench` describes synthetic visual medical-report evaluation and says it was built for the Innodata hackathon, yet is in the 163-row no-direct-Track-1 group. Review that entire group, not just the 88 explicit visual matches.
3. **Missing READMEs conceal plausible entrants.** Descriptions identify `ifbbmadhankumar-png/innodata-coding-task-factory`, `rohitbhamare-hub/innodata-coding-task-factory`, `Rafin010/prova`, and `ankitnair01/Berserk` as priority manual checks. `memonaisha2403-ship-it/innodata_hackthon_track2` supplies a Track 2 name clue. Fetch a tree and likely report/source files before assigning a track or excluding them.
4. **Search completeness is unproved.** The cached `innodata Coding in:readme` query reports 303 results but retains only its first 100. The recent-README query is fully paginated, but its creation-date restriction can miss older repositories repurposed for the event. There is no Track 2-specific search in the 15-page expanded search receipt. No explicit fork search appears, and all 438 cached metadata records have `fork=false`; fork coverage is unresolved. Search receipts retain query/page/total/error but omit an explicit result-completeness flag and retrieval time.
5. **Visibility points reward words and paths.** The checklist can award points for any 40-character SHA next to an approved repository name, historical/template package layouts, and README claims of mutation, novelty, isolation or replay. It does not verify that a SHA is the actual baseline, a package is selected, a log is genuine, or tests reject plausible wrong code. `selected_source_paths` and `candidate_evidence_paths` in the directory are heuristic path suggestions, not proof that those files were read.
6. **Evidence depth is unequal.** Our local executed, unpublished state is compared with peers' selected public files and author-published logs. The clarity increment has no matched peer presentation review. Keep this local assessment, but do not use its advantage to assert an impartial overall rank.
7. **Freshness differs by metric.** All 155 candidate HEADs were checked at `2026-12-05T08:15:01.224340+00:00`; nine had advanced. Visibility remains pinned to earlier SHAs. Only explicitly reviewed new snapshots support a changed readiness judgment. The full 438-repository set did not receive that HEAD refresh.

## Fair comparison for the two requested scopes

Publish an **overall public-project directory** with track labels, followed by **separate Track 1 and Track 2 readiness tables**. Within each, split self-described India participation from event-unverified engineering peers. An optional overall readiness comparison may apply the same five official weights to both tracks, with the track-specific evidence anchors below; it must retain track and evidence level beside every score. It is not a combined model-performance leaderboard.

| Official criterion | Track 1 evidence anchor | Track 2 evidence anchor |
|---|---|---|
| Working implementation /25 | Reusable factory, approved pinned upstream, current runnable Harbor packages | Runnable visual-task generator, rendered images/questions, executable evaluation route |
| Accuracy and validation /25 | Base/reference/regression execution, instruction consistency, independent or adversarial checks | Answer derivation, pixel/label consistency, independent ground-truth checks, ambiguity and failed-case accounting |
| Meaningful variation /20 | Distinct behavior and integration points; behavioral diversity beyond interface mismatch | Distinct visual/reasoning factors; controlled variation beyond cosmetic re-rendering |
| Originality and engineering /15 | Isolation, verifier integrity, provenance, replay, coherent implementation | Rendering/data provenance, reproducibility, leakage controls, coherent implementation |
| Practical impact and clarity /15 | Demonstrated evaluation gap, understandable evidence and usable delivery | Demonstrated visual-evaluation gap, understandable evidence and usable delivery |

Record evidence levels separately: **README claim**, **structural paths**, **inspected source plus retained results**, or **independently reproduced execution**. Every criterion judgment should cite exact pinned files and state its unresolved facts. Unknown evidence is **unassessed**, not zero quality. Publish numeric totals only after all five criteria have a source-backed assessment; otherwise show missing dimensions. Keep visibility as a separate checklist without a quality rank.

For a symmetric public-source comparison, assess Gauntlet's public snapshot at the same cutoff and depth as peers; show its newer local readiness separately. Review packages, reports and presentation routes with the same minimum file protocol for each assessed project. Use coarse readiness bands when subjective one-point differences dominate. A valid task pass, safe stop, control run, infrastructure failure and development review remain separate observations. No cross-project speed or accuracy winner follows without a matched workload and execution protocol.

## Reusable retained evidence

- `docs/COMPETITIVE_DIRECTORY.json`: 438 classifications, original SHA/README/tree status, event clues, suggested paths, visibility inputs, 15 search descriptors.
- `work/competitor-search-expanded-20261205.json`: 15 raw result pages; `work/competitor-discovery-20261205.json`: 438 full repository metadata objects, including descriptions, topics, fork/archive flags, creation/update/push times and default branches.
- `work/competitor-snapshots-20261205/`: 438 commit/README receipts and 155 recursive tree receipts; these preserve the stronger raw evidence omitted from the compact directory.
- `work/competitor-deep-20261205/`, `work/competitor-gaps-20261205/`, `work/final-peer-refresh/`: selected source/report caches. Consult `inspected_paths` and snapshot SHA in `docs/FINAL_SCORES.json` rather than treating every cached file as a completed review.
- `work/review_public_competitors.py`, `work/review_public_trees.py`, `work/build_competitive_scorecard.py`: README acquisition, tree acquisition, classification and visibility implementation. `work/write_competitive_scorecard.py` and `work/finalize_scores.py` contain manually entered readiness judgments; `scripts/render_final_scorecard.py` renders them without judging projects.
- `evidence/final-score-review-20261205/remote_heads.json`: 155 candidate HEAD refresh receipt. `docs/POST_REDESIGN_SCORES.json` preserves the later local clarity-only change.

Historical counts and scores should remain unchanged as historical evidence. A broader two-track review needs a new dated cohort with discovery, screening, assessment and execution counts reported separately.
