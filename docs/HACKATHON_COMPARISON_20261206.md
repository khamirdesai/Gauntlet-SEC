> Final scope clarification, 6 December 2026: the guide requires exactly one approved starter repository. The earlier suggestion to add a second repository is withdrawn as a submission priority. Final release strengthening and its new evidence are recorded in [the dated release note](FINAL_STRENGTHENING_20261206.md); estimates below describe the earlier assessment snapshots.

# Public GitHub comparison: overall field and Coding Track 1

6 December 2026, IST. Submission owner: **Khamir Desai**. AI assistance was used for discovery, source review and drafting; it is not credited as a human collaborator.

**Gauntlet-SEC remains an estimated 93/100. This expanded review does not establish that it is first.** The highest nominal reviewed coding estimate is 94 for Sandeep's TaskForge, and the highest nominal visual estimate is 95 for SightLine. These differences are smaller than the approximate ±10-point assessor sensitivity. This is a public-source comparison, not an official scoreboard, model leaderboard or exhaustive entrant roster.

[All 588 repository names, CSV](HACKATHON_REPOSITORY_INVENTORY_20261206.csv) · [219 coding candidates, CSV](TRACK1_COMPARISON_20261206.csv) · [127 visual candidates, CSV](TRACK2_COMPARISON_20261206.csv) · [37 assessed projects, CSV](HACKATHON_ASSESSED_SCORES_20261206.csv) · [Detailed assessments, JSON](../evidence/hackathon-comparison-20261206/assessments.json) · [Inventory](../evidence/hackathon-comparison-20261206/inventory.json) · [Query receipts](../evidence/hackathon-comparison-20261206/search_receipts.json) · [Inspected-file source manifest](../evidence/hackathon-comparison-20261206/source_manifest.json)

## Coverage and event identity

| Scope | Repository count | Meaning |
|---|---:|---|
| Public search union | 588 | Distinct repository names, including incidental and unreadable hits |
| Readable README snapshots | 552 | README access, not implementation verification |
| Potentially related candidates | 350 | Full-README/metadata screen with selected manual corrections |
| Coding only | 217 | Track 1 screen |
| Visual only | 125 | Track 2 screen |
| Both tracks | 2 | Included in both track exports, counted once overall |
| Track unassigned | 6 | Retained for follow-up; not assigned a zero quality score |
| Coding scope, including both | 219 | 24 assessed; 195 have unknown readiness |
| Visual scope, including both | 127 | 13 assessed; 114 have unknown readiness |
| Assessed overall | 37 | 24 coding, including ours, plus 13 visual |
| Unassessed candidates | 313 | Blank score means unknown |
| Candidates with India-event text clues | 30 | Exact event URL, Innodata + Hack2skill, or Innodata + New Delhi; registration still unverified |

Searches expand the old 438-name directory and 155-candidate coding screen. They combine the retained fifteen-page search union with eight visual-discovery queries and fully paginated broad `innodata in:readme created:>=2026-11-01` and `"innodata" "Coding" in:readme` searches. Broad queries returned 358 and 365 results at collection. GitHub indexing and query totals can change during collection; the union is a bounded discovery set, not a completeness proof. The raw query receipts and manual corrections are retained. Thirty-six names have no readable README; thirteen obvious incidental matches were manually excluded from the candidate set but remain in the full inventory.

Repositories are not teams. Multiple repositories can represent one team or shared code, and names, dates or an Innodata mention do not prove registration in this India/Hack2skill event. The broader set can include related Innodata events, reference implementations and unverified associations. We do not infer eligibility from geography. Gauntlet's association comes from the user; organizer registration has not been independently checked. Even the thirty stronger text matches can merely quote the guide. Seven candidates contain the exact supplied event URL; that is evidence of a reference, not a registration record.

The old 155 coding HEAD checks returned 142 unchanged, twelve changed and one unresolved. This does not imply all 588 HEADs were freshly checked: README snapshots are mixed-age and individually pinned. New selected reviews use their recorded current source pins. Tessera's wording change and Crosscheck's demo-link addition retain their prior scores. Atulsatewal's 93 is historical because current public access could not be resolved. Tasksmith's new records have an unresolved baseline anomaly, so its earlier pinned 89 is retained.

## Overall hackathon comparison

The following estimates apply the supplied common criteria to the reviewed subset across both tracks. They compare submission readiness, not coding accuracy against visual accuracy. Selection is purposive, not random: seventeen earlier assessments are retained and twenty projects were added for substantive published methods/results or stronger target-event text signals. This is not proof that the other 313 candidates are weaker. W = Working Implementation, V = Accuracy & Validation, M = Meaningful Variation, E = Originality & Engineering, I = Practical Impact & Clarity.

| Project / reviewed snapshot | Track | W /25 | V /25 | M /20 | E /15 | I /15 | Estimate /100 |
|---|---|---:|---:|---:|---:|---:|---:|
| [Bhuvan171/sightline](https://github.com/Bhuvan171/sightline/tree/32da2c4a356b900744b5c27218203a1e15bcc3a6) | 2 | 23 | 24 | 19 | 15 | 14 | **95** |
| [geethatigulla/planproof](https://github.com/geethatigulla/planproof/tree/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf) | 2 | 24 | 22 | 19 | 14 | 15 | **94** |
| [sandeep-sakilam/taskforge](https://github.com/sandeep-sakilam/taskforge/tree/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e) | 1 | 24 | 23 | 19 | 14 | 14 | **94** |
| [vedanshmathur7/misread](https://github.com/vedanshmathur7/misread/tree/7b8f12f3b72a68afa9cf2558677d49c992003388) | 2 | 24 | 23 | 19 | 14 | 14 | **94** |
| [AkankshaParija/navprobe](https://github.com/AkankshaParija/navprobe/tree/a8b7af7dc9706f254ef2677944004614d71678e9) | 2 | 24 | 23 | 18 | 14 | 14 | **93** |
| [atulsatewal/innodata-task-factory (historical)](https://github.com/atulsatewal/innodata-task-factory/tree/2590552f7c40565e13104a81b65461efd59506f7) | 1 | 23 | 24 | 18 | 14 | 14 | **93** |
| [iamrahul823/click-task-factory](https://github.com/iamrahul823/click-task-factory/tree/718d0640d536ed17787a1b2b5b48e09facea3daa) | 1 | 24 | 23 | 18 | 14 | 14 | **93** |
| [khamirdesai/Gauntlet-SEC (local)](../README.md) | 1 | 24 | 23 | 17 | 14 | 15 | **93** |
| [swaritbkp/vsfactory](https://github.com/swaritbkp/vsfactory/tree/aa8111063342a455d717716d7d69cc47b4c58790) | 2 | 23 | 22 | 19 | 15 | 14 | **93** |
| [TusharTechs/needlepoint](https://github.com/TusharTechs/needlepoint/tree/d45802066c7bcdd0352f9e8fbdc6adc838c67e60) | 2 | 24 | 23 | 19 | 14 | 13 | **93** |
| [vj-io/crucible](https://github.com/vj-io/crucible/tree/006b489041593e73ab0f68b27a42fb8f69df0d18) | 1 | 23 | 23 | 19 | 14 | 14 | **93** |
| [bhaveshmadisetty/ClauseForge](https://github.com/bhaveshmadisetty/ClauseForge/tree/45547275aa357d5378334557e6e0f3ac387ee3fd) | 1 | 23 | 23 | 18 | 14 | 14 | **92** |
| [dchen024/innodata-hackathon-team-2](https://github.com/dchen024/innodata-hackathon-team-2/tree/dd98da1ea701f38a269dedf1aac5e2613e17c2f9) | 2 | 23 | 24 | 17 | 14 | 14 | **92** |
| [mk-tdev/coding-task-factory](https://github.com/mk-tdev/coding-task-factory/tree/07736610e7152db800277d3f4976eb67c4b8098a) | 1 | 24 | 23 | 17 | 14 | 14 | **92** |
| [NischaySai35/gaugeforge](https://github.com/NischaySai35/gaugeforge/tree/d6690b959466fc1ae0f039483b11c4761d6c7fed) | 2 | 23 | 23 | 18 | 14 | 14 | **92** |
| [Amit590590/visual-task-factory](https://github.com/Amit590590/visual-task-factory/tree/0c450c1641a9f105e7453a9d16d220776d13445e) | 2 | 23 | 23 | 18 | 13 | 14 | **91** |
| [Darshilmodi15/kiln-task-factory](https://github.com/Darshilmodi15/kiln-task-factory/tree/ca5f1360569e352604154db9304fe4fe4eeeede5) | 1 | 23 | 22 | 19 | 13 | 14 | **91** |
| [Gunahacker7/paarvai](https://github.com/Gunahacker7/paarvai/tree/236e0bcf5fb71e34d699bdbbcc346f32e179aa1d) | 2 | 23 | 21 | 19 | 13 | 15 | **91** |
| [SDP42/taskforge-os](https://github.com/SDP42/taskforge-os/tree/a15891db07913188b8b800cb7d6ab6ba3aa5c18b) | 1 | 23 | 23 | 18 | 13 | 14 | **91** |
| [swapnilchaudhari007/innodata-task-factory](https://github.com/swapnilchaudhari007/innodata-task-factory/tree/8669504c2fc57762fa3de80ffe856f56a91c5997) | 1 | 23 | 23 | 18 | 13 | 14 | **91** |
| [TarunMhanta30/maapak](https://github.com/TarunMhanta30/maapak/tree/22e4ca1cf023c521d27ce28f5c985eaae468faf2) | 2 | 23 | 23 | 17 | 14 | 14 | **91** |
| [vsphanikumar/ortho-sat-3d](https://github.com/vsphanikumar/ortho-sat-3d/tree/4e14c265e74eb80b1a65705f40eaa8567a2c6234) | 2 | 23 | 22 | 17 | 15 | 14 | **91** |
| [24ume096-star/taskforge](https://github.com/24ume096-star/taskforge/tree/12f944210d948da55f40f8de70c7f5f015572132) | 1 | 23 | 22 | 19 | 13 | 13 | **90** |
| [AthulRm18/Tessera](https://github.com/AthulRm18/Tessera/tree/52aceb0ee82a490313cee119dfad9826e0af62e8) | 1 | 23 | 22 | 18 | 13 | 14 | **90** |
| [harshaldhonge2007-sudo/specforge](https://github.com/harshaldhonge2007-sudo/specforge/tree/03270a086f6fe3a015a40ad1f8dd47b93cb23022) | 1 | 23 | 22 | 17 | 14 | 14 | **90** |
| [Dinesh431786/Crosscheck](https://github.com/Dinesh431786/Crosscheck/tree/0018741df4caf1266d0af01a890ddeda6ae86b03) | 1 | 23 | 22 | 18 | 13 | 13 | **89** |
| [Hariti076/blindspot](https://github.com/Hariti076/blindspot/tree/75f6883f7f6dc434950b7292f9833569ba71d85e) | 2 | 23 | 22 | 17 | 13 | 14 | **89** |
| [KomalSrinivasan/certified-task-factory](https://github.com/KomalSrinivasan/certified-task-factory/tree/997dc22d526c92eb0439586c58e85abf9fba98f6) | 1 | 23 | 22 | 18 | 13 | 13 | **89** |
| [psraghothamrao8/tasksmith](https://github.com/psraghothamrao8/tasksmith/tree/016ca7b3388d705626c52a1de017d6db5cf99b07) | 1 | 22 | 23 | 17 | 13 | 14 | **89** |
| [jahnavikulkarnii/crucible-task-foundry](https://github.com/jahnavikulkarnii/crucible-task-foundry/tree/67d8359583642b7ae329ab422743288d856646ca) | 1 | 22 | 22 | 18 | 13 | 13 | **88** |
| [Pr1ncePS2002/incidentforge](https://github.com/Pr1ncePS2002/incidentforge/tree/e87d001681eb314c6d78af20943ff13e982a8590) | 1 | 23 | 21 | 18 | 13 | 13 | **88** |
| [Divyanshu-kumar14/jsoncpp-harbor-factory](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/tree/1b3123c367121b7799798ffe77f2e69a4e6abc0b) | 1 | 22 | 21 | 16 | 12 | 14 | **85** |
| [Rahulchaube1/taskforge-ai-coding-task-factory](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/tree/886fb63a9dfd4707eec94202bf9011e8f2de7b81) | 1 | 22 | 19 | 17 | 12 | 13 | **83** |
| [trinetrasoft/triverify-task-factory](https://github.com/trinetrasoft/triverify-task-factory/tree/2abcceb558e0547a418bd48276ad7c3f487ef990) | 1 | 22 | 20 | 17 | 12 | 12 | **83** |
| [Sanjaycs096/BENCHFORGE-AI](https://github.com/Sanjaycs096/BENCHFORGE-AI/tree/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7) | 1 | 13 | 11 | 11 | 11 | 11 | **57** |
| [aditya-somani/PatchForge](https://github.com/aditya-somani/PatchForge/tree/51a6adc030774e2f37d8b19cf572591b00b0a730) | 1 | 12 | 12 | 8 | 10 | 9 | **51** |
| [bananadonn/InnnodataHack2026](https://github.com/bananadonn/InnnodataHack2026/tree/37f25d1a0015c71b29df80aacb397932f8a15415) | 1 | 10 | 10 | 9 | 9 | 7 | **45** |

Gauntlet's 93 describes the executed local evidence and redesigned deck. Its public GitHub snapshot is still pinned at `58df32af4e178d4bee750eb71b468e276be7103b` and does not contain all reviewed local changes. This is an unequal evidence comparison: peer implementations were not executed here, and their slides/videos were not systematically reviewed. Neither our score nor a peer's published run count establishes a win.

## Coding Task Factory: Track 1 comparison

This view excludes all thirteen assessed visual projects. It contains 24 assessed coding projects, not all 219 coding candidates. No readiness judgment is assigned to the other 195.

| Project / reviewed snapshot | W /25 | V /25 | M /20 | E /15 | I /15 | Estimate /100 |
|---|---:|---:|---:|---:|---:|---:|
| [sandeep-sakilam/taskforge](https://github.com/sandeep-sakilam/taskforge/tree/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e) | 24 | 23 | 19 | 14 | 14 | **94** |
| [atulsatewal/innodata-task-factory (historical)](https://github.com/atulsatewal/innodata-task-factory/tree/2590552f7c40565e13104a81b65461efd59506f7) | 23 | 24 | 18 | 14 | 14 | **93** |
| [iamrahul823/click-task-factory](https://github.com/iamrahul823/click-task-factory/tree/718d0640d536ed17787a1b2b5b48e09facea3daa) | 24 | 23 | 18 | 14 | 14 | **93** |
| [khamirdesai/Gauntlet-SEC (local)](../README.md) | 24 | 23 | 17 | 14 | 15 | **93** |
| [vj-io/crucible](https://github.com/vj-io/crucible/tree/006b489041593e73ab0f68b27a42fb8f69df0d18) | 23 | 23 | 19 | 14 | 14 | **93** |
| [bhaveshmadisetty/ClauseForge](https://github.com/bhaveshmadisetty/ClauseForge/tree/45547275aa357d5378334557e6e0f3ac387ee3fd) | 23 | 23 | 18 | 14 | 14 | **92** |
| [mk-tdev/coding-task-factory](https://github.com/mk-tdev/coding-task-factory/tree/07736610e7152db800277d3f4976eb67c4b8098a) | 24 | 23 | 17 | 14 | 14 | **92** |
| [Darshilmodi15/kiln-task-factory](https://github.com/Darshilmodi15/kiln-task-factory/tree/ca5f1360569e352604154db9304fe4fe4eeeede5) | 23 | 22 | 19 | 13 | 14 | **91** |
| [SDP42/taskforge-os](https://github.com/SDP42/taskforge-os/tree/a15891db07913188b8b800cb7d6ab6ba3aa5c18b) | 23 | 23 | 18 | 13 | 14 | **91** |
| [swapnilchaudhari007/innodata-task-factory](https://github.com/swapnilchaudhari007/innodata-task-factory/tree/8669504c2fc57762fa3de80ffe856f56a91c5997) | 23 | 23 | 18 | 13 | 14 | **91** |
| [24ume096-star/taskforge](https://github.com/24ume096-star/taskforge/tree/12f944210d948da55f40f8de70c7f5f015572132) | 23 | 22 | 19 | 13 | 13 | **90** |
| [AthulRm18/Tessera](https://github.com/AthulRm18/Tessera/tree/52aceb0ee82a490313cee119dfad9826e0af62e8) | 23 | 22 | 18 | 13 | 14 | **90** |
| [harshaldhonge2007-sudo/specforge](https://github.com/harshaldhonge2007-sudo/specforge/tree/03270a086f6fe3a015a40ad1f8dd47b93cb23022) | 23 | 22 | 17 | 14 | 14 | **90** |
| [Dinesh431786/Crosscheck](https://github.com/Dinesh431786/Crosscheck/tree/0018741df4caf1266d0af01a890ddeda6ae86b03) | 23 | 22 | 18 | 13 | 13 | **89** |
| [KomalSrinivasan/certified-task-factory](https://github.com/KomalSrinivasan/certified-task-factory/tree/997dc22d526c92eb0439586c58e85abf9fba98f6) | 23 | 22 | 18 | 13 | 13 | **89** |
| [psraghothamrao8/tasksmith](https://github.com/psraghothamrao8/tasksmith/tree/016ca7b3388d705626c52a1de017d6db5cf99b07) | 22 | 23 | 17 | 13 | 14 | **89** |
| [jahnavikulkarnii/crucible-task-foundry](https://github.com/jahnavikulkarnii/crucible-task-foundry/tree/67d8359583642b7ae329ab422743288d856646ca) | 22 | 22 | 18 | 13 | 13 | **88** |
| [Pr1ncePS2002/incidentforge](https://github.com/Pr1ncePS2002/incidentforge/tree/e87d001681eb314c6d78af20943ff13e982a8590) | 23 | 21 | 18 | 13 | 13 | **88** |
| [Divyanshu-kumar14/jsoncpp-harbor-factory](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/tree/1b3123c367121b7799798ffe77f2e69a4e6abc0b) | 22 | 21 | 16 | 12 | 14 | **85** |
| [Rahulchaube1/taskforge-ai-coding-task-factory](https://github.com/Rahulchaube1/taskforge-ai-coding-task-factory/tree/886fb63a9dfd4707eec94202bf9011e8f2de7b81) | 22 | 19 | 17 | 12 | 13 | **83** |
| [trinetrasoft/triverify-task-factory](https://github.com/trinetrasoft/triverify-task-factory/tree/2abcceb558e0547a418bd48276ad7c3f487ef990) | 22 | 20 | 17 | 12 | 12 | **83** |
| [Sanjaycs096/BENCHFORGE-AI](https://github.com/Sanjaycs096/BENCHFORGE-AI/tree/50b6b28cf3ec957ca077da7cee6c9f18d08f3df7) | 13 | 11 | 11 | 11 | 11 | **57** |
| [aditya-somani/PatchForge](https://github.com/aditya-somani/PatchForge/tree/51a6adc030774e2f37d8b19cf572591b00b0a730) | 12 | 12 | 8 | 10 | 9 | **51** |
| [bananadonn/InnnodataHack2026](https://github.com/bananadonn/InnnodataHack2026/tree/37f25d1a0015c71b29df80aacb397932f8a15415) | 10 | 10 | 9 | 9 | 7 | **45** |

The strongest newly reviewed coding reference is [Sandeep's accepted Click/Zod evidence](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/EVIDENCE.md). Its multi-repository accepted output and repeated calibration justify the higher nominal variation/readiness judgment; partial decoy rewards and mostly easy solver attempts limit it. [Rahul's validation report](https://github.com/iamrahul823/click-task-factory/blob/718d0640d536ed17787a1b2b5b48e09facea3daa/evidence/VALIDATION.md) is a second close reference for broad verifier controls. These are authored public records, not independently reproduced results.

Our specific strengths are executable security assertions, impossible-task twins, safe-stop observations, retained infrastructure exclusions and versioned evidence. Our main technical gaps remain strict requirement witnesses and demonstrated semantic diversity. A larger list of configured model names, a celebrity screenshot, model support, infrastructure failures or development reviews earns no completed-benchmark credit.

## What Gauntlet should take from the strongest peers

| Priority | Evidence or design practice to adapt | Concrete Gauntlet acceptance evidence | Current status |
|---|---|---|---|
| 1 | Peer demonstrations of semantic diversity | More distinct interactions and task variants within Click, with baseline/regression checks and nop/oracle controls | Scope clarification after re-reading the participant guide: exactly one approved starter repository is required. A second repository is optional research and is withdrawn as a submission priority |
| 2 | Requirement-linked wrong patches in ClauseForge and certified-task-factory | At least one plausible implementation fault for each of the 43 currently unverified requirement clauses; retain every survivor and a correctly passing control | 34/77 strict witnesses supported, 43/77 unverified; no extra credit assigned |
| 3 | Independent solver separation and repeat trials | Freeze task/version/harness/model/budget before a matched coding cohort; report usable observations, infrastructure exclusions, repeats and uncertainty without replacing valid failures | Existing heterogeneous and single-sample cohorts are retained, not relabeled as matched trials |
| 4 | SightLine's grouped uncertainty; MISREAD's minimal pairs; Knotwork's open gate records | Group by feature family, separate ordinary/twin outcomes and publish unresolved gates next to headline results; hold out novel faults before testing | Existing nine families and post-hoc fault set limit generalization |
| 5 | Peer source-only verifier designs and transparent failure reports | Validate any new verifier version with actual Harbor controls and a held-out adversarial set; distinguish process/collection rejection from semantic assertion coverage | Separate-verifier calibration exists; it is not historical model re-evaluation or a complete security proof |
| 6 | Auditable release manifests | A clean reproducible release at one commit containing approved source, reviewed evidence, hashes, selected tasks and the final deck | Local package is prepared; publication has not been performed |

These are proposed acceptance targets, not completed improvements. No competitor code was installed, run or incorporated into the implementation. A scripted source-handoff check does not prove full isolation against every hostile runtime. There is no comparable common-hardware, common-workload timing study, so no claim that our factory is fastest is made.

## How to interpret the scores

The weights are the user's supplied 25/25/20/15/15. Working points reflect an implemented end-to-end workflow and usable output. Validation points reflect independent checks, calibrated controls, plausible faults, failure accounting and evidence quality. Variation reflects distinct behavior, domain interactions and measured diversity rather than superficial renaming or raw count. Engineering reflects reproducibility, task packaging, boundaries and original mechanisms. Impact/clarity reflects a meaningful use case and inspectable explanation/evidence. We did not conduct a blind judging exercise or apply a calibrated quantitative scoring instrument: individual points remain assessor judgments.

The approximate ±10-point sensitivity is not a confidence interval, win probability or statistically tested difference. Scores differing by one or two points should be treated as overlapping judgments. The old visibility checklist rewarded public artifact discoverability and is deliberately not mixed into this readiness table. All unknowns remain null, including unreadable repositories. Low historical estimates describe the inspected snapshot, not a developer's ability or eventual submission. Source review cannot authenticate provider-side runs; named models and task totals are explicitly attributed to author-published records.

## Per-project evidence and limits

### Bhuvan171/sightline — 95/100, Track 2

Terrain line-of-sight tasks combine real Netherlands/Himalaya data, grid-walk, mesh-BVH and rendered-depth checks. Versioned pixel-legibility fixes, held-out geography, scene-grouped uncertainty and blind/text/height shortcuts are documented. Public JSONL records support a sixteen-model and two-LoRA study.

Limit: Checks still share terrain/mesh assumptions; trees and real-world obstructions are outside scope, and no human baseline is reported. Shared 266-question Netherlands and 480-question Himalaya comparisons differ from full-model logs. Quantization and coverage differ by model. Exact India-event registration is unverified.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `32da2c4a356b900744b5c27218203a1e15bcc3a6`. Event registration unverified.

Sources: [validate.py](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/sightline/validate.py) · [los.py](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/sightline/los.py) · [raycast.py](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/sightline/raycast.py) · [scene.py](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/sightline/scene.py) · [qwen3-vl-32b.jsonl](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/results/v2/nl_test/qwen3-vl-32b.jsonl) · [qwen3-vl-32b.jsonl](https://github.com/Bhuvan171/sightline/blob/32da2c4a356b900744b5c27218203a1e15bcc3a6/results/v2/him_test/qwen3-vl-32b.jsonl)

### geethatigulla/planproof — 94/100, Track 2

Ten floor-plan families and six variation knobs, a pixel witness checked against geometry, label-free inference experiments and documented validation cases. The published study reports 236 images/864 questions; sample artifacts remain separately labeled.

Limit: The validator catches 148 tested geometry corruptions and accepts forty clean controls but catches zero tested label swaps: no OCR binds names to geometry. The 33-task sample accuracy is a different cohort from the full-study README result. Unit-test counts are author-reported, not rerun here.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf`. Event registration unverified.

Sources: [VALIDATION.md](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/docs/VALIDATION.md) · [report.md](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/samples/run/report.md) · [report.md](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/samples/labelfree_directions/report.md) · [witness.py](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/planproof/witness.py) · [geometry.py](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/planproof/geometry.py) · [results.json](https://github.com/geethatigulla/planproof/blob/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf/samples/run/results.json)

### sandeep-sakilam/taskforge — 94/100, Track 1

Published accepted outputs cover Click and Zod: five Click r3, three Click r4 and two Zod tasks. Thirteen gates, repeated nop/oracle trials, rejected candidates, mutation survivors and instruction-only solver records are retained.

Limit: Ten accepted outputs are across three runs, not ten independent feature families. Click r3 mutation is 108/117; Zod is 66/80. Decoys receive partial rewards. Click solver evidence is 14/15 attempts and Zod 6/6, suggesting mostly easy tasks. Recorded/replayed generation is distinct from a fresh end-to-end campaign.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e`. Event registration unverified.

Sources: [gates.py](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/taskforge/gates.py) · [validate.py](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/taskforge/validate.py) · [EVIDENCE.md](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/EVIDENCE.md) · [EVIDENCE_ZOD.md](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/EVIDENCE_ZOD.md) · [STATS.md](https://github.com/sandeep-sakilam/taskforge/blob/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e/STATS.md)

### vedanshmathur7/misread — 94/100, Track 2

A 192-pair minimal-change visual benchmark spans six traps, eight reasoning types and three domains, with five open VLMs. Selected source and result artifacts support paired analysis, second-solver checks, pixel/OCR validation and deterministic generation.

Limit: The robustness certificate is sampled Monte Carlo plus corner checks, not a formal guarantee over every perturbation. Synthetic, post-hoc corruption controls do not establish real-world transfer or unseen-validator security.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `7b8f12f3b72a68afa9cf2558677d49c992003388`. Event registration unverified.

Sources: [gates.py](https://github.com/vedanshmathur7/misread/blob/7b8f12f3b72a68afa9cf2558677d49c992003388/src/misread/gates.py) · [summary.json](https://github.com/vedanshmathur7/misread/blob/7b8f12f3b72a68afa9cf2558677d49c992003388/results/summary.json) · [factory_report.json](https://github.com/vedanshmathur7/misread/blob/7b8f12f3b72a68afa9cf2558677d49c992003388/evidence/factory_report.json)

### AkankshaParija/navprobe — 93/100, Track 2

The public artifacts record 1,407 navigation tasks, six families, map-size/style variation, minimal pairs, seven open VLMs, a sixty-item human study and 1,407/1,407 pixel-roundtrip verification.

Limit: Decoded scenes use the same family answer implementation, so the pixel round trip is not a completely independent answer algorithm. One small human cohort and synthetic maps do not establish robotic navigation transfer. Family counts are not uniformly balanced in every cell.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `a8b7af7dc9706f254ef2677944004614d71678e9`. Event registration unverified.

Sources: [verify.py](https://github.com/AkankshaParija/navprobe/blob/a8b7af7dc9706f254ef2677944004614d71678e9/navprobe/verify.py) · [decode.py](https://github.com/AkankshaParija/navprobe/blob/a8b7af7dc9706f254ef2677944004614d71678e9/navprobe/decode.py) · [summary.json](https://github.com/AkankshaParija/navprobe/blob/a8b7af7dc9706f254ef2677944004614d71678e9/outputs/results/summary.json) · [verification_report.json](https://github.com/AkankshaParija/navprobe/blob/a8b7af7dc9706f254ef2677944004614d71678e9/outputs/verification_report.json) · [LIMITATIONS.md](https://github.com/AkankshaParija/navprobe/blob/a8b7af7dc9706f254ef2677944004614d71678e9/docs/LIMITATIONS.md)

### atulsatewal/innodata-task-factory — 93/100, Track 1

New deeper review: 11 tasks, comprising ten pipeline outputs and one labeled golden task; published Harbor 11/11 calibration and 88 scripted cheat attempts, independent instruction-only solves and a separate source-only verifier. The inspected replay proof covers an earlier six-task snapshot, so it does not establish full eleven-task replay. No competitor code was executed.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review. Current public HEAD could not be resolved; 93 is historical, not a fresh public review.

Review status: Historical retained assessment; current public access unresolved. Assessment pin: `2590552f7c40565e13104a81b65461efd59506f7`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### iamrahul823/click-task-factory — 93/100, Track 1

Ten Click tasks cover five categories. Published evidence includes 76 feature tests, 46/51 killed mutants, 100 scripted Harbor cheat trials, and documentation of seven earlier verifier holes and their fixes.

Limit: Instruction-only Gemini solver evidence covers five tasks, with 5/5 solves, rather than all ten. A scripted attack set is finite, and shared Python test-runtime assumptions remain; no independent execution was performed here.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `718d0640d536ed17787a1b2b5b48e09facea3daa`. Event registration unverified.

Sources: [VALIDATION.md](https://github.com/iamrahul823/click-task-factory/blob/718d0640d536ed17787a1b2b5b48e09facea3daa/evidence/VALIDATION.md) · [CHEATS.json](https://github.com/iamrahul823/click-task-factory/blob/718d0640d536ed17787a1b2b5b48e09facea3daa/evidence/CHEATS.json) · [AGENT_EVAL.json](https://github.com/iamrahul823/click-task-factory/blob/718d0640d536ed17787a1b2b5b48e09facea3daa/evidence/AGENT_EVAL.json) · [test.sh](https://github.com/iamrahul823/click-task-factory/blob/718d0640d536ed17787a1b2b5b48e09facea3daa/factory/templates/test.sh)

### khamirdesai/Gauntlet-SEC — 93/100, Track 1

Nine Click feature tasks and eight submission twins; real Harbor controls, two deterministic cached factory replays, versioned model cohorts, security/functional ablation, source-handoff calibration, and a reviewed twenty-two-page deck.

Limit: 43/77 strict plausible-fault requirement witnesses remain unverified; ten of twenty-seven frozen post-hoc mutants survive. Nine feature families on one official target repository, one model sample per task and differing harnesses/budgets limit comparison. The separate-verifier lane does not retroactively harden historical model trials. The 93-point package remains local and unpublished.

Review status: Local executed evidence and reviewed deck; unpublished changes. Assessment pin: `local-unpublished`. Event registration unverified.

Sources: [POST_REDESIGN_SCORECARD.md](../docs/POST_REDESIGN_SCORECARD.md) · [STRENGTHENING_RESULTS.md](../docs/STRENGTHENING_RESULTS.md) · [results.md](../evidence/report-final-20261205/results.md) · [summary.json](../evidence/requirements-20261205/summary.json) · [summary.json](../evidence/ablation-20261205/summary.json) · [QA.json](../submission/redesign/QA.json)

### swaritbkp/vsfactory — 93/100, Track 2

Knotwork uses a bounded file-based validation kernel, mask/RGB/OCR and legibility checks, meaningful domain variation, repeat trials and versioned live evidence. The v2 audit records 530 scored observations from 531 calls on 59 certified items with three models and k=3.

Limit: A documented panel shortcut probe scores 0.173 above its 0.164 limit. Phase 3-5 gate artifacts remain false and the full gate set was not rerun after all fixes. The 64 designed injected faults are not an unseen adversarial test; one clean control was rejected. Keep v1's 1,069 trials/943 paid calls separate from v2.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `aa8111063342a455d717716d7d69cc47b4c58790`. Event registration unverified.

Sources: [engine.py](https://github.com/swaritbkp/vsfactory/blob/aa8111063342a455d717716d7d69cc47b4c58790/src/knotwork/knotcore/engine.py) · [kernel_audit.py](https://github.com/swaritbkp/vsfactory/blob/aa8111063342a455d717716d7d69cc47b4c58790/src/knotwork/devtools/kernel_audit.py) · [report_metrics.json](https://github.com/swaritbkp/vsfactory/blob/aa8111063342a455d717716d7d69cc47b4c58790/docs/evidence/v2_live_audit/report_metrics.json) · [mutate_report.json](https://github.com/swaritbkp/vsfactory/blob/aa8111063342a455d717716d7d69cc47b4c58790/samples/fault_matrix/mutate_report.json)

### TusharTechs/needlepoint — 93/100, Track 2

The final report records 456 tasks across instruments, healthcare and wiring, five models, structural signatures, twin pairs, blind controls and an image-based dial decoder. Published fault checks and clean-control rejection rates are unusually explicit.

Limit: The report states 60 healthcare acceptances from 55 candidates and 300/310 instruments at 82%; those funnel numbers are inconsistent and not used as reliable yield estimates. Clean candidates are rejected at 17% on n=400. Different model accuracies on this dataset cannot rank Gauntlet's models.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `d45802066c7bcdd0352f9e8fbdc6adc838c67e60`. Event registration unverified.

Sources: [gates.py](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/needlepoint/gates.py) · [VALIDATION.md](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/docs/VALIDATION.md) · [report.md](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/evidence/final/report/report.md) · [faults_report.json](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/evidence/final/instruments/faults_report.json) · [panel.py](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/needlepoint/panel.py) · [dial.py](https://github.com/TusharTechs/needlepoint/blob/d45802066c7bcdd0352f9e8fbdc6adc838c67e60/needlepoint/instruments/dial.py)

### vj-io/crucible — 93/100, Track 1

The refreshed source retains six Click tasks, requirement-removal checks, wrong patches available during repairs, tamper trials, a cross-task matrix and replay evidence. The latest README records 350 wrong patches, 54 tamper checks, 6/6 package replays and six accepted JsonCpp tasks. The 93 estimate is retained. These are inspected author-published observations, not our reruns.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `006b489041593e73ab0f68b27a42fb8f69df0d18`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### bhaveshmadisetty/ClauseForge — 92/100, Track 1

Nine tasks across eight taxonomy cells; clause-tagged near misses, cross-kill and external counterexamples. It reports three corrected defects and admits its fairness audit missed them.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `45547275aa357d5378334557e6e0f3ac387ee3fd`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### dchen024/innodata-hackathon-team-2 — 92/100, Track 2

NYC subway routing publishes ten final tasks, two models, three reasoning-effort settings, twenty repeats per setting and retained run configuration/responses. Planner-state fixes and equivalent routes are documented.

Limit: Twenty repetitions are not twenty distinct task types: only ten final questions are established. Provider temperature handling differs. This NYC-named project is a broader comparison reference; its membership in the India/Hack2skill entrant pool is unverified.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `dd98da1ea701f38a269dedf1aac5e2613e17c2f9`. Event registration unverified.

Sources: [performance.json](https://github.com/dchen024/innodata-hackathon-team-2/blob/dd98da1ea701f38a269dedf1aac5e2613e17c2f9/docs/performance.json) · [subway.py](https://github.com/dchen024/innodata-hackathon-team-2/blob/dd98da1ea701f38a269dedf1aac5e2613e17c2f9/validate/families/subway.py) · [run_config.json](https://github.com/dchen024/innodata-hackathon-team-2/blob/dd98da1ea701f38a269dedf1aac5e2613e17c2f9/results/final/run_config.json)

### mk-tdev/coding-task-factory — 92/100, Track 1

Six accepted Click tasks, twelve Harbor control trials, twenty-one wrong-patch variants and 114 recorded fresh-container observations. The release summary retains needs-review and rejected extension campaigns.

Limit: The 18/18 solver observations use the same model family that generated the tasks. Four subsystem labels and multiple tasks do not establish broad independent task families. Forty-four extension calls are not forty-four accepted tasks.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `07736610e7152db800277d3f4976eb67c4b8098a`. Event registration unverified.

Sources: [summary.json](https://github.com/mk-tdev/coding-task-factory/blob/07736610e7152db800277d3f4976eb67c4b8098a/submission/release/evidence/summary.json) · [summary.json](https://github.com/mk-tdev/coding-task-factory/blob/07736610e7152db800277d3f4976eb67c4b8098a/submission/release/evidence/reward-semantics/summary.json) · [05-validation-and-evaluation.md](https://github.com/mk-tdev/coding-task-factory/blob/07736610e7152db800277d3f4976eb67c4b8098a/research/05-validation-and-evaluation.md)

### NischaySai35/gaugeforge — 92/100, Track 2

Three hundred seeded dial tasks, six task types, five difficulty levels, a math key plus independent needle-angle image measurement, logged solvability rejection and 16/16 designed mutation kills after disclosed fixes. Two local models have 300-task cohorts.

Limit: Claude's ninety-task blind sheet was answered manually in Claude Code, not a matched 300-task API run. Mock profiles are simulations. Optional Blender rendering remains a preview without independent 3D pixel validation; two-dimensional synthetic accuracy is not real-photo deployment evidence.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `d6690b959466fc1ae0f039483b11c4761d6c7fed`. Event registration unverified.

Sources: [summary.json](https://github.com/NischaySai35/gaugeforge/blob/d6690b959466fc1ae0f039483b11c4761d6c7fed/benchmark/combined/summary.json) · [README.md](https://github.com/NischaySai35/gaugeforge/blob/d6690b959466fc1ae0f039483b11c4761d6c7fed/docs/validation/README.md) · [mutation_test.py](https://github.com/NischaySai35/gaugeforge/blob/d6690b959466fc1ae0f039483b11c4761d6c7fed/scripts/mutation_test.py) · [validator.py](https://github.com/NischaySai35/gaugeforge/blob/d6690b959466fc1ae0f039483b11c4761d6c7fed/gaugeforge/validator.py)

### Amit590590/visual-task-factory — 91/100, Track 2

Seven visual families and twenty-five question types, parameterized difficulty, image-based family oracles and seeded replay. Published validation records 252/252 standard answer corruptions caught; recorded Gemini calls cover 252 standard and 56 stress questions with raw-result paths.

Limit: The mutation changes a stored answer beyond tolerance rather than testing many independently designed validator defects. Only one completed model cohort is established; the other configured Gemini model was quota-limited. Eight to twelve questions per family/tier give noisy cell estimates.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `0c450c1641a9f105e7453a9d16d220776d13445e`. Event registration unverified.

Sources: [verifier.py](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/vtf/verifier.py) · [validation.json](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/data/eval/validation.json) · [summary.json](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/runs/gemini-3.5-flash-lite/summary.json) · [summary.json](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/runs/gemini-3.5-flash-lite-stress/summary.json) · [dataset.py](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/vtf/dataset.py) · [charts.py](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/vtf/families/charts.py) · [clock_table.py](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/vtf/families/clock_table.py) · [shapes.py](https://github.com/Amit590590/visual-task-factory/blob/0c450c1641a9f105e7453a9d16d220776d13445e/vtf/families/shapes.py)

### Darshilmodi15/kiln-task-factory — 91/100, Track 1

A recorded 50-candidate funnel selects five tasks. Replay, novelty and instruction de-specification are documented; post-edit solver independence is weaker and one selected solver result is partial.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `ca5f1360569e352604154db9304fe4fe4eeeede5`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### Gunahacker7/paarvai — 91/100, Track 2

Paired Tamil/Hindi/English street scenes span five families, six question types and degradation tiers: 300 questions on 135 scene images. A separate source-data answer derivation and a recorded Gemini study include a thirty-task repeatability subset and explicit format-error analysis.

Limit: verify_task re-derives answers from structured source data and checks image decoding, but does not independently read scene semantics from pixels. Six low-contrast harsh images are retained. One completed VLM cohort and numeric-word parsing failures limit the interpretation of language gaps.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `236e0bcf5fb71e34d699bdbbcc346f32e179aa1d`. Event registration unverified.

Sources: [verifier.py](https://github.com/Gunahacker7/paarvai/blob/236e0bcf5fb71e34d699bdbbcc346f32e179aa1d/paarvai/verifier.py) · [FINDINGS.md](https://github.com/Gunahacker7/paarvai/blob/236e0bcf5fb71e34d699bdbbcc346f32e179aa1d/evaluation/FINDINGS.md) · [BENCHMARK-REPORT.md](https://github.com/Gunahacker7/paarvai/blob/236e0bcf5fb71e34d699bdbbcc346f32e179aa1d/benchmark/BENCHMARK-REPORT.md)

### SDP42/taskforge-os — 91/100, Track 1

Eleven tasks, published 109/109 killed mutants, thirteen negative controls, source-scope gates and a reproduction report. Failed generation and verifier conditions are represented in the control data.

Limit: Generation uses blueprints. The backend's model_report.json evaluates forecasting/anomaly models and is unrelated to an LLM coding benchmark; it receives no coding-evaluation credit. Application count is not task diversity.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `a15891db07913188b8b800cb7d6ab6ba3aa5c18b`. Event registration unverified.

Sources: [gates.py](https://github.com/SDP42/taskforge-os/blob/a15891db07913188b8b800cb7d6ab6ba3aa5c18b/taskfactory/gates.py) · [gates.json](https://github.com/SDP42/taskforge-os/blob/a15891db07913188b8b800cb7d6ab6ba3aa5c18b/submission/evidence/gates.json) · [reproduce-report.md](https://github.com/SDP42/taskforge-os/blob/a15891db07913188b8b800cb7d6ab6ba3aa5c18b/docs/reproduce-report.md) · [model_report.json](https://github.com/SDP42/taskforge-os/blob/a15891db07913188b8b800cb7d6ab6ba3aa5c18b/backend/data/model_report.json)

### swapnilchaudhari007/innodata-task-factory — 91/100, Track 1

Five task categories, published 121/128 mutant kills, two identity rebuilds and a rebase experiment on Click 8.5.0. Validation code and machine-readable outcomes accompany the report.

Limit: Seven surviving mutants are author-classified as equivalent, not independently adjudicated here. A blueprint-based generator limits evidence for open-ended task discovery. Rebase and calibration records are not coding-model benchmark trials.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `8669504c2fc57762fa3de80ffe856f56a91c5997`. Event registration unverified.

Sources: [validate.py](https://github.com/swapnilchaudhari007/innodata-task-factory/blob/8669504c2fc57762fa3de80ffe856f56a91c5997/taskfactory/validate.py) · [VALIDATION_REPORT.md](https://github.com/swapnilchaudhari007/innodata-task-factory/blob/8669504c2fc57762fa3de80ffe856f56a91c5997/evidence/VALIDATION_REPORT.md) · [validation.json](https://github.com/swapnilchaudhari007/innodata-task-factory/blob/8669504c2fc57762fa3de80ffe856f56a91c5997/evidence/validation.json)

### TarunMhanta30/maapak — 91/100, Track 2

Gauge generation, geometry/render checks, two recorded model studies and a separately identified non-LLM image reader. Reports retain raw response provenance and pilot/final distinctions.

Limit: The inspected final comparison contains ten questions: the two free Nemotron models score 3/10 each and the non-LLM reader 10/10. The reader is not a third LLM. This small synthetic set does not establish general industrial reading accuracy.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `22e4ca1cf023c521d27ce28f5c985eaae468faf2`. Event registration unverified.

Sources: [reader_report.md](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/results/final/reader/reader_report.md) · [summary.md](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/results/final/summary.md) · [run_config.json](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/results/final/run_config.json) · [solver.py](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/validate/solver.py) · [pipeline.py](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/reader/pipeline.py) · [render_check.py](https://github.com/TarunMhanta30/maapak/blob/22e4ca1cf023c521d27ce28f5c985eaae468faf2/validate/render_check.py)

### vsphanikumar/ortho-sat-3d — 91/100, Track 2

Discrete orthographic Dual-SAT solving, an independent forward projector, minimal-unsatisfiable-subset checks, ambiguity/uniqueness tests and pixel-controlled twins provide distinctive engineering. The published JSONL contains twenty-five model records, each with primary and blind outcomes.

Limit: Completed records comprise eleven tasks for each of two Gemini flash-lite IDs and a separate three-record pilot for gemini-4-hydrogen; they do not establish a full sixteen- or forty-eight-task study. Blind accuracy is 9/11 and 8/11 for the two eleven-task cohorts, so shortcut controls are a substantive limit. Exact proofs are scoped to the discrete kernel and completed solver checks, with timeout handling; no continuous CAD guarantee.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `4e14c265e74eb80b1a65705f40eaa8567a2c6234`. Event registration unverified.

Sources: [dualSatSolver.ts](https://github.com/vsphanikumar/ortho-sat-3d/blob/4e14c265e74eb80b1a65705f40eaa8567a2c6234/src/engine/dualSatSolver.ts) · [runVerifiedEval.ts](https://github.com/vsphanikumar/ortho-sat-3d/blob/4e14c265e74eb80b1a65705f40eaa8567a2c6234/scripts/runVerifiedEval.ts) · [verified_eval_run.jsonl](https://github.com/vsphanikumar/ortho-sat-3d/blob/4e14c265e74eb80b1a65705f40eaa8567a2c6234/public/data/verified_eval_run.jsonl) · [forwardProjector.ts](https://github.com/vsphanikumar/ortho-sat-3d/blob/4e14c265e74eb80b1a65705f40eaa8567a2c6234/src/engine/forwardProjector.ts) · [orthoSat.test.ts](https://github.com/vsphanikumar/ortho-sat-3d/blob/4e14c265e74eb80b1a65705f40eaa8567a2c6234/tests/orthoSat.test.ts)

### 24ume096-star/taskforge — 90/100, Track 1

Seven Click tasks; 14 gates, upstream behavior novelty and per-axis distances. Published reports retain surviving mutants and manual wording corrections.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `12f944210d948da55f40f8de70c7f5f015572132`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### AthulRm18/Tessera — 90/100, Track 1

Five accepted tasks; selected evidence records message-wording checks and cross-task distinctness. Independent solver and clean-container replay are reported; not reproduced here.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Prior assessment retained after README wording-only change review. Assessment pin: `52aceb0ee82a490313cee119dfad9826e0af62e8`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### harshaldhonge2007-sudo/specforge — 90/100, Track 1

Five Click tasks with a 94/94 recorded-call replay, published nop/oracle calibration, 131/136 feature-mutant kills and a versioned hostile audit. Later phase evidence explicitly documents a 20/20 hardened red-team suite.

Limit: The 35 solver patches mix ten recorded and twenty-five IDE-subagent implementations; they are not a matched API study. A live generator candidate was rejected for a specification gap. Earlier report-forgery findings are historical, not asserted as an unfixed current exploit. OpenAI credit failure is not a completed benchmark.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `03270a086f6fe3a015a40ad1f8dd47b93cb23022`. Event registration unverified.

Sources: [validate.py](https://github.com/harshaldhonge2007-sudo/specforge/blob/03270a086f6fe3a015a40ad1f8dd47b93cb23022/specforge/validate.py) · [PHASE_AUDIT.md](https://github.com/harshaldhonge2007-sudo/specforge/blob/03270a086f6fe3a015a40ad1f8dd47b93cb23022/outputs/evidence/PHASE_AUDIT.md) · [HOSTILE_AUDIT.md](https://github.com/harshaldhonge2007-sudo/specforge/blob/03270a086f6fe3a015a40ad1f8dd47b93cb23022/outputs/evidence/HOSTILE_AUDIT.md) · [redteam.json](https://github.com/harshaldhonge2007-sudo/specforge/blob/03270a086f6fe3a015a40ad1f8dd47b93cb23022/outputs/reports/redteam.json)

### Dinesh431786/Crosscheck — 89/100, Track 1

Blind implementation agreement, semantic wrong solutions and repeated Harbor checks. Source caveat: overfit gate returns pass when no valid cheat edit is produced.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Prior assessment retained after demo-link-only change review. Assessment pin: `0018741df4caf1266d0af01a890ddeda6ae86b03`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### Hariti076/blindspot — 89/100, Track 2

A 270-image synthetic UI generator covers four screens, two sizes and five flaw types/clean controls. DOM remeasurement and pixel validation accompany two complete sixty-item model cohorts, with skipped/partial runs labeled.

Limit: The inspected model results cover sixty selected tasks, not every generated image. Strict answer-only parsing can confound perception with formatting. Synthetic injected UI flaws and two complete models limit generalization.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `75f6883f7f6dc434950b7292f9833569ba71d85e`. Event registration unverified.

Sources: [validate.py](https://github.com/Hariti076/blindspot/blob/75f6883f7f6dc434950b7292f9833569ba71d85e/generator/validate.py) · [results.json](https://github.com/Hariti076/blindspot/blob/75f6883f7f6dc434950b7292f9833569ba71d85e/data/results.json) · [validation_report.json](https://github.com/Hariti076/blindspot/blob/75f6883f7f6dc434950b7292f9833569ba71d85e/data/validation_report.json) · [report.md](https://github.com/Hariti076/blindspot/blob/75f6883f7f6dc434950b7292f9833569ba71d85e/submission/report.md)

### KomalSrinivasan/certified-task-factory — 89/100, Track 1

Per-requirement wrong patches must fail linked tests; official Harbor exploit matrix retains allowed stub partial credit. Empty code-mutant sets return score 1.0 in source, a caveat.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `997dc22d526c92eb0439586c58e85abf9fba98f6`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### psraghothamrao8/tasksmith — 89/100, Track 1

The estimate rises from 87 to 89: newly inspected spec-alignment code and published execution details trace 48 requirements over 92 cases, document a real clarification, and record independent-family blind solves plus a planted-gap control. Validation +1 and impact +1. These author-published outcomes were not rerun; model fallback limits comparability.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review. Newer mixed cached/fresh generation records seven proposals and three acceptances, but one nop record marks all 2,434 pass-to-pass tests failed while pass=true. Do not treat its three reward pairs as clean baseline validation.

Review status: Prior score retained; newer generation evidence has an unresolved baseline record. Assessment pin: `016ca7b3388d705626c52a1de017d6db5cf99b07`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### jahnavikulkarnii/crucible-task-foundry — 88/100, Track 1

Measures fail-to-pass and regressions by execution; five tasks, mutation and red-team matrix are published. Classification code rejects regressions and flaky outcomes.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `67d8359583642b7ae329ab422743288d856646ca`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### Pr1ncePS2002/incidentforge — 88/100, Track 1

Substantive failure-map generator and strict six-gate code. Click report has larger run volume than ours; broad README also mixes extra targets and Harbor 0.26 instructions.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `e87d001681eb314c6d78af20943ff13e982a8590`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### Divyanshu-kumar14/jsoncpp-harbor-factory — 85/100, Track 1

Five C++/JsonCpp feature packages, compiled source handoff to a separate verifier, and published five positive/negative reward pairs. Source isolation is a useful engineering reference.

Limit: The generator copies five curated assets from a catalog and caps n at five; mining hundreds of functions does not prove a novel candidate-generation funnel. Negative controls use a no-op solve.sh with the oracle agent rather than the literal nop agent. No inspected independent solver or mutation study. Raw jobs are not shipped in the inspected snapshot.

Review status: New selected-source and published-record review; no independent execution. Assessment pin: `1b3123c367121b7799798ffe77f2e69a4e6abc0b`. Event registration unverified.

Sources: [generator.py](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/blob/1b3123c367121b7799798ffe77f2e69a4e6abc0b/factory/generator.py) · [validator.py](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/blob/1b3123c367121b7799798ffe77f2e69a4e6abc0b/factory/validator.py) · [validation.json](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/blob/1b3123c367121b7799798ffe77f2e69a4e6abc0b/evidence/validation.json) · [submission-integrity.md](https://github.com/Divyanshu-kumar14/jsoncpp-harbor-factory/blob/1b3123c367121b7799798ffe77f2e69a4e6abc0b/gate/submission-integrity.md)

### Rahulchaube1/taskforge-ai-coding-task-factory — 83/100, Track 1

Six Click tasks and strong published mutation figures. Source caveat: additional adversarial reward is computed by host pytest, separate from official nop/oracle trials.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `886fb63a9dfd4707eec94202bf9011e8f2de7b81`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### trinetrasoft/triverify-task-factory — 83/100, Track 1

Published five-task report records Harbor nop/oracle, local repeated oracle checks, regression counts and variation metrics. These are author-published observations, not our reruns.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `2abcceb558e0547a418bd48276ad7c3f487ef990`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### Sanjaycs096/BENCHFORGE-AI — 57/100, Track 1

Hosted snapshot honestly states zero of five Harbor-certified tasks; source includes generation and structural traceability. Source completeness is not completed execution evidence.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `50b6b28cf3ec957ca077da7cee6c9f18d08f3df7`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### aditya-somani/PatchForge — 51/100, Track 1

Reverse mutation restores removed bodies. Four tasks are reported, but no shipped task.toml is visible at this snapshot; unmodified-baseline feature scope needs clarification.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `51a6adc030774e2f37d8b19cf572591b00b0a730`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

### bananadonn/InnnodataHack2026 — 45/100, Track 1

Root generation remains a stub, while nested factory validation is substantive. Root results are placeholders; do not characterize the entire repository as empty.

Limit: Retained 5 December selected-source judgment; no peer code execution or matched presentation review.

Review status: Retained pinned assessment; public HEAD checked where available. Assessment pin: `37f25d1a0015c71b29df80aacb397932f8a15415`. Event registration unverified.

Sources: [FINAL_SCORECARD.md](../docs/FINAL_SCORECARD.md) · [POST_REDESIGN_SCORES.json](../docs/POST_REDESIGN_SCORES.json)

Earlier evidence remains unchanged: [initial public review](COMPETITIVE_REVIEW.md), [155-candidate score snapshot](FINAL_SCORECARD.md), [post-redesign assessment](POST_REDESIGN_SCORECARD.md), and [earlier method audit](COMPARISON_METHOD_AUDIT.md). This dated expansion supersedes their search coverage, not their historical observations.
