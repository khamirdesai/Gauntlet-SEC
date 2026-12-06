#!/usr/bin/env python3
"""Read-only audit of the full-regression release and its actual Harbor controls.

Historical selection/model evidence is unchanged. This audit admits one explicit
package delta: install less and restore the proven upstream pager regressions.
It never runs a model or claims historical models were tested on this release.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import verify_submission as parent_audit

VERSION = "full-regression-v3"
ALLOWED_FILES = {"task.toml", "environment/Dockerfile", "tests/pass_to_pass.json", "tests/gauntlet/manifest.json"}
require = parent_audit.require
AuditError = parent_audit.AuditError
digest = parent_audit.digest
relative_path = parent_audit.relative_path
load_json = parent_audit.load_json
fingerprint = parent_audit.fingerprint


def baseline_inputs(root: Path, manifest: dict) -> tuple[dict, list[str]]:
    path = relative_path(root, manifest["baseline_evidence"])
    summary = load_json(path)
    require(summary.get("status") == "pass" and summary.get("baseline_commit") == parent_audit.BASELINE,
            "Full baseline is absent or uses a different commit")
    full = load_json(path.parent / "baseline.json")
    expected = full.get("p2p", [])
    require(isinstance(expected, list) and len(set(expected)) == len(expected) == summary.get("p2p"),
            "Full baseline case count differs")
    require(not full.get("failing") and not full.get("flaky") and summary.get("failing") == summary.get("flaky") == 0,
            "Full baseline has failures or flaky cases")
    runs = full.get("runs", [])
    require(len(runs) == 3, "Three full baseline runs are required")
    for run in runs:
        require(run.get("exit_code") == 0 and not run.get("collect_errors"), "Full baseline run did not complete cleanly")
        passed = {k for k, v in run.get("outcomes", {}).items() if v == "passed"}
        require(passed == set(expected), "Full baseline run differs from selected regressions")
    restored = summary.get("restored_tests", [])
    require(len(restored) == len(set(restored)) == 24 and all("test_echo_via_pager" in s for s in restored),
            "Exactly the 24 restored pager regressions are required")
    return summary, sorted(expected)


def package_delta(root: Path, item: dict, expected: list[str], restored: list[str]) -> dict:
    package = relative_path(root, item["package"])
    parent = relative_path(root, item["parent_package"])
    require(package.is_dir() and not package.is_symlink(), "Final package must be a real directory")
    original = fingerprint(parent)
    current = fingerprint(package)
    require(item.get("parent_package_sha256") == original["sha256"], "Parent package fingerprint differs")
    require(set(original["files"]) == set(current["files"]), "Release adds or removes an unexpected file")
    changed = {name for name in original["files"] if original["files"][name] != current["files"][name]}
    require(changed == ALLOWED_FILES, "Release changes files outside its declared regression-only delta")
    for name in original["files"]:
        require(original["files"][name]["executable"] == current["files"][name]["executable"], "Release changes an executable bit")
    old_docker = (parent / "environment/Dockerfile").read_text()
    new_docker = (package / "environment/Dockerfile").read_text()
    require(new_docker.count(" less") == 1 and new_docker.replace(" less", "", 1) == old_docker and
            re.search(r"apt-get install [^\n]*\bless\b", new_docker) is not None,
            "Docker delta must only install less")
    before = load_json(parent / "tests/pass_to_pass.json")
    after = load_json(package / "tests/pass_to_pass.json")
    require(after == expected and set(after) == set(before) | set(restored) and not set(before) & set(restored),
            "Release must add exactly the restored regressions")
    original_tests = load_json(parent / "tests/gauntlet/manifest.json")
    current_tests = load_json(package / "tests/gauntlet/manifest.json")
    expected_tests = copy.deepcopy(original_tests)
    expected_tests["expected"]["P2P"] = expected
    require(current_tests == expected_tests, "Verifier manifest changes more than its regression list")
    old_config = tomllib.loads((parent / "task.toml").read_text())
    config = tomllib.loads((package / "task.toml").read_text())
    expected_config = copy.deepcopy(old_config)
    expected_config["metadata"].update(package_revision=3, package_release=VERSION)
    g = expected_config["metadata"]["gauntlet"]
    g.update(release_version=VERSION, parent_package=item["parent_package"], parent_package_sha256=original["sha256"])
    g["counts"]["p2p"] = len(expected)
    checks = g["checksums"]["tests"]
    for name in checks:
        checks[name] = digest(relative_path((package / "tests").resolve(), name))
    require(config == expected_config, "Task metadata changes beyond the declared release delta")
    return {"fingerprint": current, "config": config, "parent_sha256": original["sha256"]}


def check_trial(trial: dict, task_id: str, agent: str, expected: int) -> None:
    require(not trial.get("exception_info"), f"{task_id}/{agent}: Harbor exception")
    require(trial.get("task_name") in {task_id, f"gauntlet/{task_id}"}, f"{task_id}/{agent}: Harbor task identity differs")
    require(trial.get("agent_info", {}).get("name") == agent, f"{task_id}/{agent}: wrong Harbor control agent")
    require(trial.get("verifier_result", {}).get("rewards", {}).get("reward") == expected,
            f"{task_id}/{agent}: Harbor reward differs")
    require(bool(trial.get("started_at")) and bool(trial.get("finished_at")), f"{task_id}/{agent}: trial timestamps absent")


def audit(root: Path, manifest_path: Path) -> tuple[dict, dict]:
    root = root.resolve()
    path = relative_path(root, manifest_path.as_posix())
    manifest = load_json(path)
    require(manifest.get("submission_owner") == "Khamir Desai", "Unexpected submission owner")
    require(manifest.get("package_release") == VERSION and manifest.get("baseline_commit") == parent_audit.BASELINE,
            "Unexpected release or baseline")
    parent_path = relative_path(root, manifest["parent_manifest"])
    require(digest(parent_path) == manifest.get("parent_manifest_sha256"), "Parent manifest hash differs")
    original, _ = parent_audit.audit(root, Path(manifest["parent_manifest"]),
                                   against=Path("evidence/submission-audit-20261205/fingerprints.json"))
    original_rows = {r["task_id"]: r for r in original["tasks"]}
    baseline, expected = baseline_inputs(root, manifest)
    tasks = manifest.get("tasks", [])
    require(manifest.get("task_count") == len(tasks) == 9 and {t["task_id"] for t in tasks} == set(original_rows),
            "Final selection must preserve exactly the original nine task identities")
    dataset = relative_path(root, manifest["dataset"])
    require({p.name for p in dataset.iterdir()} == set(original_rows), "Final dataset has missing or extra entries")
    rows, packages, evidence = [], {}, {manifest["baseline_evidence"]: digest(relative_path(root, manifest["baseline_evidence"]))}
    for item in tasks:
        task_id = item["task_id"]
        require(item.get("validation_kind") == "release", "Explicit release validation is required")
        require(item["path"] == item["package"] and relative_path(root, item["path"]).parent == dataset and
                Path(item["path"]).name == task_id, "Final package mapping differs")
        require(item["parent_package"] == original_rows[task_id]["package"], "Final package selects another parent")
        values = package_delta(root, item, expected, baseline["restored_tests"])
        packages[task_id] = values["fingerprint"]
        validation = relative_path(root, item["validation"])
        summary_path = validation.parent / "summary.json"
        summary = load_json(summary_path)
        require(summary.get("status") == "pass" and summary.get("manifest_sha256") == digest(path) and
                summary.get("package_release") == VERSION, "Final control summary is stale or failed")
        records = [r for r in summary.get("records", []) if r.get("task_id") == task_id]
        require(len(records) == 1, "Final control record missing or duplicated")
        record = records[0]
        require(record.get("package") == item["package"] and record.get("package_sha256") == packages[task_id]["sha256"],
                "Control record package fingerprint differs")
        g = values["config"]["metadata"]["gauntlet"]
        proof_paths = {}
        for agent, want in (("nop", 0), ("oracle", 1)):
            control = record.get(agent, {})
            require(control.get("exception") is None, f"{task_id}/{agent}: control exception")
            proof_path = relative_path(root, control.get("proof", ""))
            trial_path = relative_path(root, control.get("trial_result", ""))
            proof, trial = load_json(proof_path), load_json(trial_path)
            require(proof.get("task_id") == g["source_task"] and proof.get("twin") is False,
                    f"{task_id}/{agent}: verifier identity differs")
            parent_audit.check_rewards(proof, want, g["counts"], f"{task_id}/{agent}")
            check_trial(trial, task_id, agent, want)
            require(control.get("reward") == proof["rewards"], "Control summary differs from raw verifier proof")
            config_path = trial.get("config", {}).get("task", {}).get("path")
            require(isinstance(config_path, str) and (root / config_path).resolve() == (root / item["package"]).resolve(),
                    "Harbor trial used another package path")
            proof_paths[agent] = control["proof"]
            evidence[control["proof"]] = digest(proof_path)
            evidence[control["trial_result"]] = digest(trial_path)
        evidence[summary_path.relative_to(root).as_posix()] = digest(summary_path)
        evidence[item["validation"]] = digest(validation)
        rows.append(dict(task_id=task_id, package=item["package"], parent_package=item["parent_package"],
                         p2p=len(expected), nop=0, oracle=1, proof=proof_paths, sha256=packages[task_id]["sha256"]))
    fingerprints = dict(schema_version=1, manifest_sha256=digest(path), packages=packages, evidence_sha256=evidence)
    return dict(schema_version=1, status="pass", owner="Khamir Desai", package_release=VERSION,
                scope="Read-only source-delta/hash audit of final packages and recorded actual Harbor calibration; no new model benchmark.",
                task_count=9, controls=18, p2p=len(expected), baseline_commit=parent_audit.BASELINE,
                historical_model_results_unchanged=True, tasks=rows), fingerprints


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("submission/final_task_manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("evidence/final-release-audit-20261206"))
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        out = relative_path(root, args.out.as_posix(), exists=False)
        require(out != root and not out.exists(), "Output exists or is unsafe; preserve previous audits")
        result, hashes = audit(root, args.manifest)
        out.mkdir(parents=True)
        (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
        (out / "fingerprints.json").write_text(json.dumps(hashes, indent=2) + "\n")
        (out / "README.md").write_text("# Final package release audit\n\n" + result["scope"] +
            f"\n\nStatus: PASS. Nine packages, eighteen recorded Harbor controls, {result['p2p']} regressions per package.\n\n" +
            "The only allowed package changes install less and restore twenty-four upstream pager cases. " +
            "Instructions, feature/security tests and reference patches remain byte-identical to their audited parents. " +
            "Historical model cohorts remain on their original versions; no model was reevaluated here.\n")
        print(f"PASS: 9 final packages, 18 recorded Harbor controls, {result['p2p']} regressions each")
        return 0
    except (AuditError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
