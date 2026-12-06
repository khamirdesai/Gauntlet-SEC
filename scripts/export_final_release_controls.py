#!/usr/bin/env python3
"""Export actual nop/oracle Harbor proofs; no model or control is run by this tool."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import verify_submission as base
from scripts.verify_final_release import VERSION, check_trial


def export(root: Path, manifest_path: Path, jobs_path: Path, out: Path) -> dict:
    root = root.resolve()
    manifest_file = base.relative_path(root, manifest_path.as_posix())
    manifest = base.load_json(manifest_file)
    version = manifest.get("package_release")
    base.require(version in {VERSION, "pristine-upstream-v4"} and manifest.get("task_count") == 9,
                 "Expected the final nine-task release")
    jobs = (root / jobs_path).resolve()
    base.require(jobs.is_relative_to(root / "work") and jobs.is_dir(), "Expected existing local Harbor jobs")
    destination = base.relative_path(root, out.as_posix(), exists=False)
    base.require(destination != root and not destination.exists(), "Output exists or is unsafe")
    records, copies = [], []
    for item in manifest["tasks"]:
        task_id = item["task_id"]
        package = base.relative_path(root, item["package"])
        import tomllib
        config = tomllib.loads((package / "task.toml").read_text())
        g = config["metadata"]["gauntlet"]
        record = dict(task_id=task_id, package=item["package"], package_sha256=base.fingerprint(package)["sha256"])
        for agent, want in (("nop", 0), ("oracle", 1)):
            matches = [p for p in (jobs / agent).glob("*/*/verifier/results.json")
                       if base.load_json(p.parent.parent / "result.json").get("task_name")
                       in {task_id, f"gauntlet/{task_id}"}]
            base.require(len(matches) == 1, f"{task_id}/{agent}: exactly one verifier proof required")
            proof_path = matches[0]
            trial_path = proof_path.parent.parent / "result.json"
            base.require(not proof_path.is_symlink() and not trial_path.is_symlink(), "Symlink control evidence refused")
            proof, trial = base.load_json(proof_path), base.load_json(trial_path)
            base.require(proof.get("task_id") == g["source_task"] and proof.get("twin") is False, "Wrong verifier identity")
            base.check_rewards(proof, want, g["counts"], f"{task_id}/{agent}")
            check_trial(trial, task_id, agent, want)
            folder = destination / agent / task_id
            public_proof, public_trial = folder / "results.json", folder / "trial-result.json"
            record[agent] = dict(reward=proof["rewards"], exception=None,
                                 proof=public_proof.relative_to(root).as_posix(),
                                 trial_result=public_trial.relative_to(root).as_posix())
            copies.extend([(public_proof, proof_path.read_bytes()), (public_trial, trial_path.read_bytes())])
        records.append(record)
    summary = dict(schema_version=1, status="pass", package_release=version,
                   scope="Exact verifier JSON and Harbor trial metadata from eighteen actual nop/oracle controls; no model benchmark.",
                   manifest_sha256=base.digest(manifest_file), tasks=9, controls=18, records=records,
                   local_job_source=jobs_path.as_posix(), owner="Khamir Desai")
    destination.mkdir(parents=True)
    for target, data in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (destination / "README.md").write_text("# Final full-regression package calibration\n\n" + summary["scope"] +
        "\n\nNine packages: nop reward 0 and oracle reward 1, no Harbor exceptions. " +
        "Each has 2,434 baseline regressions, including the restored twenty-four pager cases. " +
        "Instructions, feature/security tests and reference patches retain their parent bytes. " +
        "Historical model evaluations remain separate; this is package calibration.\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("submission/final_task_manifest.json"))
    parser.add_argument("--jobs", type=Path, default=Path("work/final-package-20261206"))
    parser.add_argument("--out", type=Path, default=Path("evidence/final-package-20261206"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        summary = export(root, args.manifest, args.jobs, args.out)
        print(f"Exported {summary['controls']} actual Harbor control proofs; no new execution")
    except (base.AuditError, OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"FAIL: {exc}") from None


if __name__ == "__main__":
    main()
