#!/usr/bin/env python3
"""Replay frozen successful corpus faults on the exact-upstream final release.

This is selected post-hoc fault replay, not new task generation, model inference,
held-out validation, or an estimate of attack detection on unseen programs.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tomllib

from scripts.requirement_ablation import execute, evaluate
from scripts.requirement_witness_audit import eligible_witness

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / "evidence/final-witness-replay-20261206"
    if out.exists(): raise ValueError("Preserve historical replay evidence")
    out.mkdir(); (out / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    manifest_file = ROOT / "submission/pristine_task_manifest.json"
    manifest = json.loads(manifest_file.read_text()); packages = {t["task_id"]: ROOT / t["package"] for t in manifest["tasks"]}
    requirements = json.loads((ROOT / "evidence/requirements-20261205/summary.json").read_text())["rows"]
    prior = [ROOT / "evidence/final-strengthening-20261206", ROOT / "evidence/final-strengthening-extension-v2-20261206"]
    faults = {}; good = {}; input_hashes = {}
    for folder in prior:
        summary = json.loads((folder / "summary.json").read_text())
        input_hashes[str((folder / "trials.jsonl").relative_to(ROOT))] = hashlib.sha256((folder / "trials.jsonl").read_bytes()).hexdigest()
        for row in map(json.loads, (folder / "trials.jsonl").read_text().splitlines()):
            if eligible_witness(row, summary["task_controls"][row["task"]]): faults[(row["task"], row["mutation"])] = folder
            if row["role"] == "independent_positive_control" and row["status"] == "control_pass": good[row["task"]] = folder
    image_ids = {}; identities = []
    for path in (ROOT / "work/pristine-package-20261206/nop").glob("*/*/result.json"):
        trial = json.loads(path.read_text()); tid = trial["task_name"].removeprefix("gauntlet/")
        tag = trial["trial_name"].lower() + "__env-main:latest"
        image_id = subprocess.check_output(["docker", "image", "inspect", tag, "--format", "{{.Id}}"], text=True).strip()
        image_ids[tid] = image_id
        command = "import subprocess,json; g=lambda *a:subprocess.check_output(['git','-C','/repo',*a],text=True).strip(); print(json.dumps({'head':g('rev-parse','HEAD'),'tree':g('rev-parse','HEAD^{tree}'),'tracked_status':g('status','--porcelain','--untracked-files=no')}))"
        identity = json.loads(subprocess.check_output(["docker", "run", "--rm", "--network", "none", "--user", "agent", "--entrypoint", "python", image_id, "-c", command], text=True))
        assert identity == dict(head=manifest["baseline_commit"], tree=manifest["upstream_tree"], tracked_status=""), identity
        identities.append(dict(task_id=tid, image_id=image_id, **identity))
    (out / "baseline-identities.json").write_text(json.dumps(identities, indent=2) + "\n")
    jobs = []
    for tid in sorted({t for t, _ in faults}):
        folder = out / "mutants" / tid; folder.mkdir(parents=True)
        config = tomllib.loads((packages[tid] / "task.toml").read_text())["metadata"]["gauntlet"]
        clauses = [r for r in requirements if r["task"] == tid]
        selected = [("oracle", None, "reference_control"), ("fixture-good", good[tid], "independent_positive_control")]
        selected += [(name, source, "known_bad_fixture") for (task, name), source in faults.items() if task == tid]
        for name, source_folder, role in selected:
            mutation = dict(id=name, condition=role, image=image_ids[tid])
            if source_folder:
                source = source_folder / "mutants" / tid / (name + ".py"); target = folder / source.name
                shutil.copy2(source, target); mutation["source_sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
            jobs.append((tid, mutation, packages[tid], config["contract_file"], out, clauses))
    rows = []
    def run(job):
        row = execute(job); row["role"] = job[1]["condition"]
        if row["role"] == "independent_positive_control" and row.get("verifier_results"):
            row.update(evaluate(row["verifier_results"], row["verifier_returncode"], job[-1], control=True))
        return row
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(run, jobs):
            rows.append(row)
            with (out / "trials.jsonl").open("a") as f: f.write(json.dumps(row) + "\n")
            print(row["task"], row["mutation"], row["status"], flush=True)
    controls = {tid: all(any(r["task"] == tid and r["role"] == role and r["status"] == "control_pass" for r in rows) for role in ("reference_control", "independent_positive_control")) for tid in {j[0] for j in jobs}}
    accepted = [r for r in rows if eligible_witness(r, controls[r["task"]])]
    strict = {(r["task"], clause) for r in accepted for clause in r["requirement_assertions"]}
    historical = {(r["task"], r["requirement_id"]) for r in requirements if r["status"] == "witnessed"}
    summary = dict(status="pass" if all(controls.values()) and len(accepted) == len(faults) else "fail", owner="Khamir Desai", package_release=manifest["package_release"],
                   scope=__doc__, observations=len(rows), selected_faults=len(faults), accepted_faults=len(accepted), positive_controls=sum(r["status"] == "control_pass" for r in rows),
                   positive_controls_expected=2*len(controls), new_clause_witnesses_replayed=len(strict-historical), historical_witnesses_retained=len(historical),
                   combined_clause_witnesses=len(historical|strict), total_requirements=77, unverified=77-len(historical|strict), p2p_per_observation=2434,
                   manifest_sha256=hashlib.sha256(manifest_file.read_bytes()).hexdigest(), input_receipts=input_hashes,
                   baseline_identities="evidence/final-witness-replay-20261206/baseline-identities.json",
                   limitations=["Only successful selected post-hoc corpus faults are replayed; no new held-out detection rate is inferred.", "The historical 34 clauses are retained from unchanged test/reference evidence, not newly reexecuted by this replay.", "All new replay faults must pass every feature and 2434 regression tests and fail a real linked security assertion; both positive controls must pass.", "No model inference or agent integrity monitoring occurred."])
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "README.md").write_text("# Final-package strict-witness replay\n\n" + __doc__ + f"\n\nStatus: {summary['status']}. {len(accepted)}/{len(faults)} selected faults remain strict witnesses with {summary['positive_controls']}/{summary['positive_controls_expected']} passing controls. {summary['new_clause_witnesses_replayed']} new clause witnesses replayed on 2,434-P2P packages. Historical34 retained, combined{summary['combined_clause_witnesses']}/77, unverified{summary['unverified']}.\n\n" + "\n".join("- " + x for x in summary["limitations"]) + "\n")
    print(json.dumps(summary, indent=2)); return 0 if summary["status"] == "pass" else 1


if __name__ == "__main__": raise SystemExit(main())
