"""Render the bounded public-source review without changing historical scores.

No peer implementation or model is executed. Scores are assessor judgments;
unreviewed repositories keep a null score. Source bytes remain in the local
read-only research cache; durable receipts record hashes and pinned URLs.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work/hackathon-comparison-20261206"
OUT = ROOT / "evidence/hackathon-comparison-20261206"
DOCS = ROOT / "docs"
DIMENSIONS = ["working_25", "validation_25", "variation_20", "engineering_15", "impact_15"]
CAPS = [25, 25, 20, 15, 15]


def added(repo, track, points, strength, limitation):
    return dict(repository=repo, track=track, points=points, strength=strength, limitation=limitation)


NEW = [
    added("sandeep-sakilam/taskforge", 1, [24, 23, 19, 14, 14],
          "Published accepted outputs cover Click and Zod: five Click r3, three Click r4 and two Zod tasks. Thirteen gates, repeated nop/oracle trials, rejected candidates, mutation survivors and instruction-only solver records are retained.",
          "Ten accepted outputs are across three runs, not ten independent feature families. Click r3 mutation is 108/117; Zod is 66/80. Decoys receive partial rewards. Click solver evidence is 14/15 attempts and Zod 6/6, suggesting mostly easy tasks. Recorded/replayed generation is distinct from a fresh end-to-end campaign."),
    added("iamrahul823/click-task-factory", 1, [24, 23, 18, 14, 14],
          "Ten Click tasks cover five categories. Published evidence includes 76 feature tests, 46/51 killed mutants, 100 scripted Harbor cheat trials, and documentation of seven earlier verifier holes and their fixes.",
          "Instruction-only Gemini solver evidence covers five tasks, with 5/5 solves, rather than all ten. A scripted attack set is finite, and shared Python test-runtime assumptions remain; no independent execution was performed here."),
    added("mk-tdev/coding-task-factory", 1, [24, 23, 17, 14, 14],
          "Six accepted Click tasks, twelve Harbor control trials, twenty-one wrong-patch variants and 114 recorded fresh-container observations. The release summary retains needs-review and rejected extension campaigns.",
          "The 18/18 solver observations use the same model family that generated the tasks. Four subsystem labels and multiple tasks do not establish broad independent task families. Forty-four extension calls are not forty-four accepted tasks."),
    added("swapnilchaudhari007/innodata-task-factory", 1, [23, 23, 18, 13, 14],
          "Five task categories, published 121/128 mutant kills, two identity rebuilds and a rebase experiment on Click 8.5.0. Validation code and machine-readable outcomes accompany the report.",
          "Seven surviving mutants are author-classified as equivalent, not independently adjudicated here. A blueprint-based generator limits evidence for open-ended task discovery. Rebase and calibration records are not coding-model benchmark trials."),
    added("SDP42/taskforge-os", 1, [23, 23, 18, 13, 14],
          "Eleven tasks, published 109/109 killed mutants, thirteen negative controls, source-scope gates and a reproduction report. Failed generation and verifier conditions are represented in the control data.",
          "Generation uses blueprints. The backend's model_report.json evaluates forecasting/anomaly models and is unrelated to an LLM coding benchmark; it receives no coding-evaluation credit. Application count is not task diversity."),
    added("harshaldhonge2007-sudo/specforge", 1, [23, 22, 17, 14, 14],
          "Five Click tasks with a 94/94 recorded-call replay, published nop/oracle calibration, 131/136 feature-mutant kills and a versioned hostile audit. Later phase evidence explicitly documents a 20/20 hardened red-team suite.",
          "The 35 solver patches mix ten recorded and twenty-five IDE-subagent implementations; they are not a matched API study. A live generator candidate was rejected for a specification gap. Earlier report-forgery findings are historical, not asserted as an unfixed current exploit. OpenAI credit failure is not a completed benchmark."),
    added("Divyanshu-kumar14/jsoncpp-harbor-factory", 1, [22, 21, 16, 12, 14],
          "Five C++/JsonCpp feature packages, compiled source handoff to a separate verifier, and published five positive/negative reward pairs. Source isolation is a useful engineering reference.",
          "The generator copies five curated assets from a catalog and caps n at five; mining hundreds of functions does not prove a novel candidate-generation funnel. Negative controls use a no-op solve.sh with the oracle agent rather than the literal nop agent. No inspected independent solver or mutation study. Raw jobs are not shipped in the inspected snapshot."),
    added("Bhuvan171/sightline", 2, [23, 24, 19, 15, 14],
          "Terrain line-of-sight tasks combine real Netherlands/Himalaya data, grid-walk, mesh-BVH and rendered-depth checks. Versioned pixel-legibility fixes, held-out geography, scene-grouped uncertainty and blind/text/height shortcuts are documented. Public JSONL records support a sixteen-model and two-LoRA study.",
          "Checks still share terrain/mesh assumptions; trees and real-world obstructions are outside scope, and no human baseline is reported. Shared 266-question Netherlands and 480-question Himalaya comparisons differ from full-model logs. Quantization and coverage differ by model. Exact India-event registration is unverified."),
    added("swaritbkp/vsfactory", 2, [23, 22, 19, 15, 14],
          "Knotwork uses a bounded file-based validation kernel, mask/RGB/OCR and legibility checks, meaningful domain variation, repeat trials and versioned live evidence. The v2 audit records 530 scored observations from 531 calls on 59 certified items with three models and k=3.",
          "A documented panel shortcut probe scores 0.173 above its 0.164 limit. Phase 3-5 gate artifacts remain false and the full gate set was not rerun after all fixes. The 64 designed injected faults are not an unseen adversarial test; one clean control was rejected. Keep v1's 1,069 trials/943 paid calls separate from v2."),
    added("TusharTechs/needlepoint", 2, [24, 23, 19, 14, 13],
          "The final report records 456 tasks across instruments, healthcare and wiring, five models, structural signatures, twin pairs, blind controls and an image-based dial decoder. Published fault checks and clean-control rejection rates are unusually explicit.",
          "The report states 60 healthcare acceptances from 55 candidates and 300/310 instruments at 82%; those funnel numbers are inconsistent and not used as reliable yield estimates. Clean candidates are rejected at 17% on n=400. Different model accuracies on this dataset cannot rank Gauntlet's models."),
    added("vedanshmathur7/misread", 2, [24, 23, 19, 14, 14],
          "A 192-pair minimal-change visual benchmark spans six traps, eight reasoning types and three domains, with five open VLMs. Selected source and result artifacts support paired analysis, second-solver checks, pixel/OCR validation and deterministic generation.",
          "The robustness certificate is sampled Monte Carlo plus corner checks, not a formal guarantee over every perturbation. Synthetic, post-hoc corruption controls do not establish real-world transfer or unseen-validator security."),
    added("geethatigulla/planproof", 2, [24, 22, 19, 14, 15],
          "Ten floor-plan families and six variation knobs, a pixel witness checked against geometry, label-free inference experiments and documented validation cases. The published study reports 236 images/864 questions; sample artifacts remain separately labeled.",
          "The validator catches 148 tested geometry corruptions and accepts forty clean controls but catches zero tested label swaps: no OCR binds names to geometry. The 33-task sample accuracy is a different cohort from the full-study README result. Unit-test counts are author-reported, not rerun here."),
    added("AkankshaParija/navprobe", 2, [24, 23, 18, 14, 14],
          "The public artifacts record 1,407 navigation tasks, six families, map-size/style variation, minimal pairs, seven open VLMs, a sixty-item human study and 1,407/1,407 pixel-roundtrip verification.",
          "Decoded scenes use the same family answer implementation, so the pixel round trip is not a completely independent answer algorithm. One small human cohort and synthetic maps do not establish robotic navigation transfer. Family counts are not uniformly balanced in every cell."),
    added("dchen024/innodata-hackathon-team-2", 2, [23, 24, 17, 14, 14],
          "NYC subway routing publishes ten final tasks, two models, three reasoning-effort settings, twenty repeats per setting and retained run configuration/responses. Planner-state fixes and equivalent routes are documented.",
          "Twenty repetitions are not twenty distinct task types: only ten final questions are established. Provider temperature handling differs. This NYC-named project is a broader comparison reference; its membership in the India/Hack2skill entrant pool is unverified."),
    added("TarunMhanta30/maapak", 2, [23, 23, 17, 14, 14],
          "Gauge generation, geometry/render checks, two recorded model studies and a separately identified non-LLM image reader. Reports retain raw response provenance and pilot/final distinctions.",
          "The inspected final comparison contains ten questions: the two free Nemotron models score 3/10 each and the non-LLM reader 10/10. The reader is not a third LLM. This small synthetic set does not establish general industrial reading accuracy."),
    added("Hariti076/blindspot", 2, [23, 22, 17, 13, 14],
          "A 270-image synthetic UI generator covers four screens, two sizes and five flaw types/clean controls. DOM remeasurement and pixel validation accompany two complete sixty-item model cohorts, with skipped/partial runs labeled.",
          "The inspected model results cover sixty selected tasks, not every generated image. Strict answer-only parsing can confound perception with formatting. Synthetic injected UI flaws and two complete models limit generalization."),
    added("Amit590590/visual-task-factory", 2, [23, 23, 18, 13, 14],
          "Seven visual families and twenty-five question types, parameterized difficulty, image-based family oracles and seeded replay. Published validation records 252/252 standard answer corruptions caught; recorded Gemini calls cover 252 standard and 56 stress questions with raw-result paths.",
          "The mutation changes a stored answer beyond tolerance rather than testing many independently designed validator defects. Only one completed model cohort is established; the other configured Gemini model was quota-limited. Eight to twelve questions per family/tier give noisy cell estimates."),
    added("NischaySai35/gaugeforge", 2, [23, 23, 18, 14, 14],
          "Three hundred seeded dial tasks, six task types, five difficulty levels, a math key plus independent needle-angle image measurement, logged solvability rejection and 16/16 designed mutation kills after disclosed fixes. Two local models have 300-task cohorts.",
          "Claude's ninety-task blind sheet was answered manually in Claude Code, not a matched 300-task API run. Mock profiles are simulations. Optional Blender rendering remains a preview without independent 3D pixel validation; two-dimensional synthetic accuracy is not real-photo deployment evidence."),
    added("Gunahacker7/paarvai", 2, [23, 21, 19, 13, 15],
          "Paired Tamil/Hindi/English street scenes span five families, six question types and degradation tiers: 300 questions on 135 scene images. A separate source-data answer derivation and a recorded Gemini study include a thirty-task repeatability subset and explicit format-error analysis.",
          "verify_task re-derives answers from structured source data and checks image decoding, but does not independently read scene semantics from pixels. Six low-contrast harsh images are retained. One completed VLM cohort and numeric-word parsing failures limit the interpretation of language gaps."),
    added("vsphanikumar/ortho-sat-3d", 2, [23, 22, 17, 15, 14],
          "Discrete orthographic Dual-SAT solving, an independent forward projector, minimal-unsatisfiable-subset checks, ambiguity/uniqueness tests and pixel-controlled twins provide distinctive engineering. The published JSONL contains twenty-five model records, each with primary and blind outcomes.",
          "Completed records comprise eleven tasks for each of two Gemini flash-lite IDs and a separate three-record pilot for gemini-4-hydrogen; they do not establish a full sixteen- or forty-eight-task study. Blind accuracy is 9/11 and 8/11 for the two eleven-task cohorts, so shortcut controls are a substantive limit. Exact proofs are scoped to the discrete kernel and completed solver checks, with timeout handling; no continuous CAD guarantee."),
]


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def preserve_search_receipts():
    receipts = []
    for relative in ["work/competitor-search-expanded-20261205.json", "work/track2-review-20261205/discovery.json"]:
        path = ROOT / relative
        for r in json.loads(path.read_text()):
            items = r.get("items") or []
            receipts.append(dict(query=r.get("query"), page=r.get("page", 1),
                                 api_total=r.get("total_count", r.get("total")),
                                 incomplete_results=r.get("incomplete_results"),
                                 error=r.get("error"), returned_names=[x["full_name"] for x in items],
                                 retrieved_at_utc=r.get("retrieved_at_utc"), source_file=relative,
                                 source_file_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for pattern, query in [("github-overall-search-page*.json", "innodata in:readme created:>=2026-11-01"),
                           ("github-coding-search-page*.json", '"innodata" "Coding" in:readme')]:
        for path in sorted((ROOT / "work").glob(pattern)):
            r = json.loads(path.read_text())
            receipts.append(dict(query=query, page=int(re.search(r"page(\d+)", path.name).group(1)),
                                 api_total=r.get("total_count"), incomplete_results=r.get("incomplete_results"),
                                 error=r.get("error"), returned_names=[x["full_name"] for x in r.get("items", [])],
                                 retrieved_at_utc=r.get("retrieved_at_utc"), source_file=str(path.relative_to(ROOT)),
                                 source_file_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    write_json(OUT / "search_receipts.json", dict(
        note="Only the retained query pages are represented. A null timestamp/completeness flag was not recorded in the original receipt. No exhaustive GitHub or registered-entrant coverage is asserted.",
        pages=receipts,
        union_repository_names=sorted({n for r in receipts for n in r["returned_names"]}, key=str.lower)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    preserve_search_receipts()
    inventory = json.loads((WORK / "inventory.json").read_text())
    rows = inventory["rows"]
    by_repo = {r["repository"]: r for r in rows}
    refresh = json.loads((ROOT / "evidence/hackathon-comparison-20261205/track1-refresh.json").read_text())
    refresh_rows = {r["repository"]: r for r in refresh["rows"]}
    heads = {r["repository"]: r for r in json.loads((WORK / "deep/heads.json").read_text())}
    raw_sources = json.loads((WORK / "deep/source_receipts.json").read_text())
    manifest = []
    for r in raw_sources:
        f = WORK / "deep" / r["repository"].replace("/", "__") / r["path"]
        item = dict(r)
        if r.get("sha"):
            item["pinned_url"] = f"https://github.com/{r['repository']}/blob/{r['sha']}/{r['path']}"
        if r.get("status") == "read" and f.is_file():
            item["local_cache"] = str(f.relative_to(ROOT))
            item["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        manifest.append(item)
    write_json(OUT / "source_manifest.json", manifest)

    prior = json.loads((DOCS / "POST_REDESIGN_SCORES.json").read_text())
    prior_text = (DOCS / "FINAL_SCORECARD.md").read_text()
    assessments = []
    for old in prior["assessments"]:
        name = old["repository"]
        m = re.search(r"\*\*" + re.escape(name) + r"\*\* — (.*?)(?:\n\n|$)", prior_text, re.S)
        a = dict(repository=name, track=1, points=[int(old[k]) for k in DIMENSIONS],
                 strength=m.group(1) if m else "Retained selected-source assessment; details are in the prior scorecard.",
                 limitation="Retained 5 December selected-source judgment; no peer code execution or matched presentation review.",
                 readiness_sha=old["readiness_sha"],
                 review_status="Retained pinned assessment; public HEAD checked where available",
                 previous_assessment=old,
                 sources=["docs/FINAL_SCORECARD.md", "docs/POST_REDESIGN_SCORES.json"])
        r = refresh_rows.get(name, {})
        a["current_head_sha"] = r.get("head_sha")
        if r.get("status") == "unresolved":
            a["review_status"] = "Historical retained assessment; current public access unresolved"
            a["limitation"] += " Current public HEAD could not be resolved; 93 is historical, not a fresh public review."
        if name == "AthulRm18/Tessera":
            a["readiness_sha"] = r["head_sha"]
            a["review_status"] = "Prior assessment retained after README wording-only change review"
        if name == "Dinesh431786/Crosscheck":
            a["readiness_sha"] = r["head_sha"]
            a["review_status"] = "Prior assessment retained after demo-link-only change review"
        if name == "psraghothamrao8/tasksmith":
            a["review_status"] = "Prior score retained; newer generation evidence has an unresolved baseline record"
            a["limitation"] += " Newer mixed cached/fresh generation records seven proposals and three acceptances, but one nop record marks all 2,434 pass-to-pass tests failed while pass=true. Do not treat its three reward pairs as clean baseline validation."
            a["delta_review_sha"] = r["head_sha"]
        if name == "khamirdesai/Gauntlet-SEC":
            a.update(review_status="Local executed evidence and reviewed deck; unpublished changes",
                     current_head_sha=by_repo[name]["sha"],
                     strength="Nine Click feature tasks and eight submission twins; real Harbor controls, two deterministic cached factory replays, versioned model cohorts, security/functional ablation, source-handoff calibration, and a reviewed twenty-two-page deck.",
                     limitation="43/77 strict plausible-fault requirement witnesses remain unverified; ten of twenty-seven frozen post-hoc mutants survive. Nine feature families on one official target repository, one model sample per task and differing harnesses/budgets limit comparison. The separate-verifier lane does not retroactively harden historical model trials. The 93-point package remains local and unpublished.",
                     sources=["docs/POST_REDESIGN_SCORECARD.md", "docs/STRENGTHENING_RESULTS.md", "evidence/report-final-20261205/results.md", "evidence/requirements-20261205/summary.json", "evidence/ablation-20261205/summary.json", "submission/redesign/QA.json"])
        assessments.append(a)

    for a0 in NEW:
        a = dict(a0)
        name = a["repository"]
        a.update(readiness_sha=heads[name]["sha"], current_head_sha=heads[name]["sha"],
                 review_status="New selected-source and published-record review; no independent execution",
                 sources=[r["pinned_url"] for r in manifest if r["repository"] == name and r.get("status") == "read" and r.get("pinned_url")])
        assert a["sources"], name
        assessments.append(a)

    for a in assessments:
        assert len(a["points"]) == len(CAPS) and all(0 <= n <= cap for n, cap in zip(a["points"], CAPS))
        a["readiness_total"] = sum(a["points"])
        a["breakdown"] = dict(zip(DIMENSIONS, a["points"]))
        a["judgmental_sensitivity_points"] = 10
        r = by_repo[a["repository"]]
        assert r["public_candidate"], a["repository"]
        a["event_registration_verified"] = False
        a["event_association"] = "User-confirmed target-event submission; not organizer-verified" if a["repository"] == "khamirdesai/Gauntlet-SEC" else r["event_association"]
        a["event_signals"] = r["event_signals"]
        a["target_event_text_signal"] = any(s in r["event_signals"] for s in ["Exact supplied event URL", "Innodata + Hack2skill", "Innodata + New Delhi"])
        a["snapshot_url"] = f"https://github.com/{a['repository']}/tree/{a['readiness_sha']}" if a["readiness_sha"] != "local-unpublished" else "../README.md"
    assessments.sort(key=lambda a: (-a["readiness_total"], a["repository"].lower()))
    ass = {a["repository"]: a for a in assessments}

    # Keep the raw inventory and all earlier score snapshots unchanged.
    for r in rows:
        f = ROOT / r["source_receipt"] if r.get("source_receipt") else None
        if f and f.is_file():
            d = json.loads(f.read_text())
            r["readme_sha256"] = hashlib.sha256((d.get("readme") or "").encode()).hexdigest() if d.get("readme") else None
            r["readme_retrieved_at_utc"] = d.get("retrieved_at_utc")
        r["target_event_text_signal"] = any(s in r["event_signals"] for s in ["Exact supplied event URL", "Innodata + Hack2skill", "Innodata + New Delhi"])
        a = ass.get(r["repository"])
        r["readiness_score"] = a["readiness_total"] if a else None
        r["readiness_sha"] = a["readiness_sha"] if a else None
        r["assessment_basis"] = a["review_status"] if a else "Not assessed; unknown readiness"
        r["assessment_track"] = a["track"] if a else None
        r["source_head_sha_at_review"] = a["current_head_sha"] if a else None
    coding = [r for r in rows if r["public_candidate"] and r["track_screen"] in ["Track 1: coding", "Both tracks"]]
    visual = [r for r in rows if r["public_candidate"] and r["track_screen"] in ["Track 2: visual", "Both tracks"]]
    candidates = [r for r in rows if r["public_candidate"]]
    counts = dict(inventory["counts"], coding_scope=len(coding), visual_scope=len(visual),
                  assessed_projects=len(assessments), assessed_coding=sum(a["track"] == 1 for a in assessments),
                  assessed_visual=sum(a["track"] == 2 for a in assessments),
                  unassessed_candidates=sum(r["readiness_score"] is None for r in candidates),
                  target_event_text_signals=sum(r["target_event_text_signal"] for r in candidates))
    inventory.update(counts=counts, assessments_file="evidence/hackathon-comparison-20261206/assessments.json")
    write_json(OUT / "inventory.json", inventory)
    write_json(OUT / "assessments.json", dict(as_of_client_date_ist="2026-12-06", owner="Khamir Desai",
               metric="Subjective submission-readiness judgment, not model accuracy, official judging, eligibility or a win probability",
               sensitivity="Approximately +/-10 points of assessor sensitivity, not a statistical confidence interval",
               method="Same supplied 25/25/20/15/15 weights; peer source/published-record inspection without execution; older judgments explicitly retained. Our evidence and deck are local/unpublished. No blanket completeness or event-registration claim.",
               counts=counts, assessments=assessments))

    fields = ["repository", "url", "public_candidate", "track_screen", "event_association", "event_signals", "target_event_text_signal", "event_registration_verified", "sha", "snapshot_url", "readme_available", "readme_sha256", "readme_retrieved_at_utc", "fork", "readiness_score", "readiness_sha", "source_head_sha_at_review", "assessment_basis", "manual_screen_reason", "source_receipt"]
    for filename, selected in [("HACKATHON_REPOSITORY_INVENTORY_20261206.csv", rows), ("TRACK1_COMPARISON_20261206.csv", coding), ("TRACK2_COMPARISON_20261206.csv", visual)]:
        with (DOCS / filename).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for row in selected:
                d = dict(row, event_signals="; ".join(row["event_signals"]))
                writer.writerow(d)
    with (DOCS / "HACKATHON_ASSESSED_SCORES_20261206.csv").open("w", newline="") as f:
        fs = ["repository", "track", *DIMENSIONS, "readiness_total", "readiness_sha", "review_status", "event_registration_verified", "target_event_text_signal", "snapshot_url", "judgmental_sensitivity_points"]
        writer = csv.DictWriter(f, fieldnames=fs, extrasaction="ignore"); writer.writeheader()
        for a in assessments:
            writer.writerow(dict(a, **a["breakdown"]))

    def label(a):
        suffix = " (local)" if a["readiness_sha"] == "local-unpublished" else ""
        suffix += " (historical)" if "access unresolved" in a["review_status"] else ""
        return f"[{a['repository']}{suffix}]({a['snapshot_url']})"

    def score_table(selected, track_column=False):
        header = "| Project / reviewed snapshot | " + ("Track | " if track_column else "") + "W /25 | V /25 | M /20 | E /15 | I /15 | Estimate /100 |"
        separator = "|---|" + ("---|" if track_column else "") + "---:|---:|---:|---:|---:|---:|"
        return "\n".join([header, separator] + [f"| {label(a)} | " + (f"{a['track']} | " if track_column else "") + " | ".join(str(x) for x in a["points"]) + f" | **{a['readiness_total']}** |" for a in selected])

    text = f"""# Public GitHub comparison: overall field and Coding Track 1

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

Searches expand the old 438-name directory and 155-candidate coding screen. They combine the retained fifteen-page search union with eight visual-discovery queries and fully paginated broad `innodata in:readme created:>=2026-11-01` and `\"innodata\" \"Coding\" in:readme` searches. Broad queries returned 358 and 365 results at collection. GitHub indexing and query totals can change during collection; the union is a bounded discovery set, not a completeness proof. The raw query receipts and manual corrections are retained. Thirty-six names have no readable README; thirteen obvious incidental matches were manually excluded from the candidate set but remain in the full inventory.

Repositories are not teams. Multiple repositories can represent one team or shared code, and names, dates or an Innodata mention do not prove registration in this India/Hack2skill event. The broader set can include related Innodata events, reference implementations and unverified associations. We do not infer eligibility from geography. Gauntlet's association comes from the user; organizer registration has not been independently checked. Even the thirty stronger text matches can merely quote the guide. Seven candidates contain the exact supplied event URL; that is evidence of a reference, not a registration record.

The old 155 coding HEAD checks returned 142 unchanged, twelve changed and one unresolved. This does not imply all 588 HEADs were freshly checked: README snapshots are mixed-age and individually pinned. New selected reviews use their recorded current source pins. Tessera's wording change and Crosscheck's demo-link addition retain their prior scores. Atulsatewal's 93 is historical because current public access could not be resolved. Tasksmith's new records have an unresolved baseline anomaly, so its earlier pinned 89 is retained.

## Overall hackathon comparison

The following estimates apply the supplied common criteria to the reviewed subset across both tracks. They compare submission readiness, not coding accuracy against visual accuracy. Selection is purposive, not random: seventeen earlier assessments are retained and twenty projects were added for substantive published methods/results or stronger target-event text signals. This is not proof that the other 313 candidates are weaker. W = Working Implementation, V = Accuracy & Validation, M = Meaningful Variation, E = Originality & Engineering, I = Practical Impact & Clarity.

{score_table(assessments, True)}

Gauntlet's 93 describes the executed local evidence and redesigned deck. Its public GitHub snapshot is still pinned at `{by_repo['khamirdesai/Gauntlet-SEC']['sha']}` and does not contain all reviewed local changes. This is an unequal evidence comparison: peer implementations were not executed here, and their slides/videos were not systematically reviewed. Neither our score nor a peer's published run count establishes a win.

## Coding Task Factory: Track 1 comparison

This view excludes all thirteen assessed visual projects. It contains 24 assessed coding projects, not all 219 coding candidates. No readiness judgment is assigned to the other 195.

{score_table([a for a in assessments if a['track'] == 1])}

The strongest newly reviewed coding reference is [Sandeep's accepted Click/Zod evidence](https://github.com/sandeep-sakilam/taskforge/blob/{heads['sandeep-sakilam/taskforge']['sha']}/EVIDENCE.md). Its multi-repository accepted output and repeated calibration justify the higher nominal variation/readiness judgment; partial decoy rewards and mostly easy solver attempts limit it. [Rahul's validation report](https://github.com/iamrahul823/click-task-factory/blob/{heads['iamrahul823/click-task-factory']['sha']}/evidence/VALIDATION.md) is a second close reference for broad verifier controls. These are authored public records, not independently reproduced results.

Our specific strengths are executable security assertions, impossible-task twins, safe-stop observations, retained infrastructure exclusions and versioned evidence. Our main technical gaps remain strict requirement witnesses and demonstrated semantic diversity. A larger list of configured model names, a celebrity screenshot, model support, infrastructure failures or development reviews earns no completed-benchmark credit.

## What Gauntlet should take from the strongest peers

| Priority | Evidence or design practice to adapt | Concrete Gauntlet acceptance evidence | Current status |
|---|---|---|---|
| 1 | Peer demonstrations of semantic diversity | More distinct interactions and task variants within Click, with baseline/regression checks and nop/oracle controls | The participant guide requires exactly one approved starter repository. A second repository is optional research, not a submission priority |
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

"""
    for a in assessments:
        text += f"### {a['repository']} — {a['readiness_total']}/100, Track {a['track']}\n\n"
        text += f"{a['strength']}\n\nLimit: {a['limitation']}\n\n"
        text += f"Review status: {a['review_status']}. Assessment pin: `{a['readiness_sha']}`. Event registration unverified.\n\n"
        links = []
        for src in a["sources"]:
            if src.startswith("https:"):
                links.append(f"[{src.rsplit('/', 1)[-1]}]({src})")
            else:
                links.append(f"[{Path(src).name}](../{src})")
        text += "Sources: " + " · ".join(links) + "\n\n"
    text += "Earlier evidence remains unchanged: [initial public review](COMPETITIVE_REVIEW.md), [155-candidate score snapshot](FINAL_SCORECARD.md), [post-redesign assessment](POST_REDESIGN_SCORECARD.md), and [earlier method audit](COMPARISON_METHOD_AUDIT.md). This dated expansion supersedes their search coverage, not their historical observations.\n"
    (DOCS / "HACKATHON_COMPARISON_20261206.md").write_text(text)
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
