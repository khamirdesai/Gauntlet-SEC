# Final public-source scorecard

Team: **Gauntlet-SEC**. Team leader and submission owner: **Khamir Desai**. Team member: **Daksh Rathod**.

**Gauntlet-SEC: 94/100 estimated readiness. These are assessor judgments, not official hackathon scores or proof of first place.** Approximate assessor sensitivity is ±10 points, not a statistical confidence interval.

Coverage: 588 discovered names, 350 potential projects, 37 assessed (24 coding, 13 visual); 313 candidates have unknown readiness and are not assigned zero. Repository-to-registered-team membership is unverified. This is not an exhaustive ranking of all submissions.

Freshness: current HEADs were checked for all 37. Thirty-six were accessible; Atulsatewal is unresolved and retains its historical assessment. Eight HEADs differ from their scored snapshots, including ours. Peer scores below remain attached to their previously inspected commits; current changes have not been fully re-reviewed or executed. The detailed CSV includes scored and current SHAs.

## Our weighted estimate

| Criterion | Points | Reason / remaining limit |
|---|---:|---|
| Working Implementation | 24/25 | Runnable factory, nine packaged tasks, public demo and fresh CI; the demonstrated generation replay is cache-only. |
| Accuracy & Validation | 24/25 | Exact upstream Git identity, 2,434 regressions, 18 fresh Harbor controls and 64/77 strict clause witnesses; thirteen clauses remain unverified. |
| Meaningful Variation | 17/20 | Nine security families and four touchpoint levels; one shipped variant/family and one model sample/task limit breadth. |
| Originality & Engineering | 14/15 | Versioned contracts, impossible twins, provenance and independent references; optional verifier is not an absolute Python isolation boundary. |
| Practical Impact & Clarity | 15/15 | Clear observed functional/security gap, public evidence console, 147-second demo and organizer-format deck. |
| Total | **94/100** | One-point validation increase over the prior 93 estimate; team size and model-name count add no points. |

Code release assessed: [acd42f8](https://github.com/khamirdesai/Gauntlet-SEC/tree/acd42f8c34f22b1e3af250332dd07f46423aaaf3). [Fresh CI](https://github.com/khamirdesai/Gauntlet-SEC/actions/runs/47639476437): 1,765 passed, five deselected; separate Harbor job has nine nop=0 and nine oracle=1. CI and corpus calibration are not new model benchmark observations.

## All 37 assessed snapshots

W=Working Implementation; V=Accuracy & Validation; M=Meaningful Variation; E=Originality & Engineering; I=Practical Impact & Clarity. Tracks 1 and 2 are compared for readiness, not by pooling their task-accuracy metrics.

| Repository / scored snapshot | Track | W/25 | V/25 | M/20 | E/15 | I/15 | Total/100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Bhuvan171/sightline](https://github.com/Bhuvan171/sightline/tree/32da2c4a356b900744b5c27218203a1e15bcc3a6) | 2 | 23 | 24 | 19 | 15 | 14 | **95** |
| [geethatigulla/planproof](https://github.com/geethatigulla/planproof/tree/523b8ddf9bcdcfd6c57b9c60719b42dcd6de2eaf) | 2 | 24 | 22 | 19 | 14 | 15 | **94** |
| [khamirdesai/Gauntlet-SEC](https://github.com/khamirdesai/Gauntlet-SEC/tree/acd42f8c34f22b1e3af250332dd07f46423aaaf3) | 1 | 24 | 24 | 17 | 14 | 15 | **94** |
| [sandeep-sakilam/taskforge](https://github.com/sandeep-sakilam/taskforge/tree/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e) | 1 | 24 | 23 | 19 | 14 | 14 | **94** |
| [vedanshmathur7/misread](https://github.com/vedanshmathur7/misread/tree/7b8f12f3b72a68afa9cf2558677d49c992003388) | 2 | 24 | 23 | 19 | 14 | 14 | **94** |
| [AkankshaParija/navprobe](https://github.com/AkankshaParija/navprobe/tree/a8b7af7dc9706f254ef2677944004614d71678e9) | 2 | 24 | 23 | 18 | 14 | 14 | **93** |
| [atulsatewal/innodata-task-factory](https://github.com/atulsatewal/innodata-task-factory/tree/2590552f7c40565e13104a81b65461efd59506f7) | 1 | 23 | 24 | 18 | 14 | 14 | **93** |
| [iamrahul823/click-task-factory](https://github.com/iamrahul823/click-task-factory/tree/718d0640d536ed17787a1b2b5b48e09facea3daa) | 1 | 24 | 23 | 18 | 14 | 14 | **93** |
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

Source lineage: [prior detailed comparison](HACKATHON_COMPARISON_20261206.md), [all weighted values and pins](FINAL_PUBLIC_SCORES_20261206.csv), [fresh HEAD receipts](../evidence/final-score-team-update-20261206/heads.json). Peer code was not run here. Nominally, Gauntlet ties the highest retained Coding Track 1 estimate (94); SightLine has the highest retained overall estimate (95). Changed or unassessed repositories can be stronger; the point differences do not establish an actual rank.

## Later technical extension

The [enhanced release](ENHANCED_RELEASE_20261206.md) adds a tenth task, two clarified contracts, a prospective fault challenge and a twelve-attempt common-harness pilot. The readiness estimate above remains pinned to its assessed snapshot; no peer was re-run and no new official or global rank is inferred from this extension.
