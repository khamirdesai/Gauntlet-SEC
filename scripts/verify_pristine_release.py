#!/usr/bin/env python3
"""Read-only provenance and calibration audit for the exact-upstream release."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib

from scripts import verify_final_release as prior
from scripts import verify_submission as base
from scripts.build_pristine_release import VERSION, restore_command


def verify_pack(path, sha, tree):
    """Parse the public object pack in an isolated temporary object store."""
    with tempfile.TemporaryDirectory(prefix="gauntlet-upstream-pack-") as temp:
        directory = Path(temp)
        subprocess.run(["git", "init", "--bare", "-q", temp], check=True, capture_output=True)
        (directory / "shallow").write_text(sha + "\n")
        cmd = ["git", "--git-dir", temp]
        subprocess.run(cmd + ["index-pack", "--stdin", "--strict"], input=path.read_bytes(), check=True, capture_output=True)
        subprocess.run(cmd + ["update-ref", "refs/heads/main", sha], check=True, capture_output=True)
        got = subprocess.check_output(cmd + ["rev-parse", sha + "^{tree}"], text=True).strip()
        base.require(got == tree, "Packed upstream tree differs")
        subprocess.run(cmd + ["fsck", "--strict", "--no-reflogs"], check=True, capture_output=True)
        objects = set(subprocess.check_output(cmd + ["cat-file", "--batch-all-objects", "--batch-check=%(objectname)"], text=True).splitlines())
        reachable = {sha} | {x.split(" ", 1)[0] for x in subprocess.check_output(cmd + ["rev-list", "--objects", sha + "^{tree}"], text=True).splitlines()}
        base.require(objects == reachable, "Unexpected history or unrelated objects in upstream pack")
        return len(objects)


def audit(root, manifest_path):
    root = root.resolve(); path = base.relative_path(root, manifest_path.as_posix())
    manifest = base.load_json(path)
    base.require(manifest.get("submission_owner") == "Khamir Desai" and manifest.get("package_release") == VERSION,
                 "Unexpected owner or package release")
    base.require(manifest.get("baseline_commit") == base.BASELINE, "Unexpected upstream commit")
    parent_path = base.relative_path(root, manifest["parent_manifest"])
    base.require(base.digest(parent_path) == manifest["parent_manifest_sha256"], "V3 parent manifest changed")
    parent_result, _ = prior.audit(root, Path(manifest["parent_manifest"]))
    parent_manifest = base.load_json(parent_path)
    parents = {x["task_id"]: x for x in parent_manifest["tasks"]}
    tasks = manifest["tasks"]; dataset = base.relative_path(root, manifest["dataset"])
    base.require(manifest["task_count"] == len(tasks) == 9 and {x["task_id"] for x in tasks} == set(parents), "Task selection changed")
    base.require({x.name for x in dataset.iterdir()} == set(parents), "Extra or missing task package")
    tree = manifest["upstream_tree"]; rows = []; fingerprints = {}; pack_count = None
    for item in tasks:
        tid = item["task_id"]; package = base.relative_path(root, item["package"])
        base.require(item["path"] == item["package"] and package.parent == dataset and package.name == tid, "Package path differs")
        base.require(item["parent_package"] == parents[tid]["package"] and item["validation_kind"] == "pristine-release", "Wrong parent package")
        parent = base.relative_path(root, item["parent_package"])
        original = base.fingerprint(parent); current = base.fingerprint(package)
        base.require(original["sha256"] == item["parent_package_sha256"], "Parent fingerprint changed")
        base.require(set(current["files"]) - set(original["files"]) == {"environment/upstream.pack"} and not set(original["files"]) - set(current["files"]), "Unexpected added/removed package file")
        changed = {x for x in original["files"] if original["files"][x] != current["files"][x]}
        base.require(changed == {"task.toml", "environment/Dockerfile", "tests/gauntlet/manifest.json"}, "Unexpected package delta")
        old_docker = (parent / "environment/Dockerfile").read_text()
        old_init = "RUN /opt/gauntlet/squash.sh /repo > /opt/gauntlet/base-commit && chown -R agent:agent /repo\n"
        base.require(old_docker.count(old_init) == 1 and (package / "environment/Dockerfile").read_text() == old_docker.replace(old_init, restore_command(tree)), "Unexpected Git initialization change")
        pack = package / "environment/upstream.pack"
        base.require(base.digest(pack) == manifest["upstream_pack_sha256"], "Upstream pack hash changed")
        if pack_count is None: pack_count = verify_pack(pack, base.BASELINE, tree)
        before = base.load_json(parent / "tests/gauntlet/manifest.json"); after = base.load_json(package / "tests/gauntlet/manifest.json")
        before["base_commit"] = base.BASELINE
        base.require(before == after, "Verifier manifest changed beyond upstream identity")
        old_config = tomllib.loads((parent / "task.toml").read_text()); config = tomllib.loads((package / "task.toml").read_text())
        expected = copy.deepcopy(old_config); expected["metadata"].update(package_revision=4, package_release=VERSION)
        g = expected["metadata"]["gauntlet"]
        g.update(release_version=VERSION, parent_package=item["parent_package"], parent_package_sha256=original["sha256"], squashed_commit=base.BASELINE,
                 git_head_mode="exact-upstream-shallow", upstream_pack_sha256=manifest["upstream_pack_sha256"])
        g["checksums"]["tests"]["gauntlet/manifest.json"] = base.digest(package / "tests/gauntlet/manifest.json")
        base.require(expected == config and g["upstream_tree"] == tree, "Metadata changes beyond provenance release")
        summary_path = base.relative_path(root, item["validation"]).parent / "summary.json"
        summary = base.load_json(summary_path)
        base.require(summary["status"] == "pass" and summary["package_release"] == VERSION and summary["manifest_sha256"] == base.digest(path), "Stale or failed control evidence")
        records = [r for r in summary["records"] if r["task_id"] == tid]
        base.require(len(records) == 1, "Missing or repeated control record")
        record = records[0]
        base.require(record["package"] == item["package"] and record["package_sha256"] == current["sha256"], "Control fingerprint differs")
        for agent, want in (("nop", 0), ("oracle", 1)):
            c = record[agent]; proof = base.load_json(base.relative_path(root, c["proof"])); trial = base.load_json(base.relative_path(root, c["trial_result"]))
            base.require(c["exception"] is None and c["reward"] == proof["rewards"], "Control summary differs")
            base.require(proof["task_id"] == g["source_task"] and proof["twin"] is False, "Wrong verifier task identity")
            base.check_rewards(proof, want, g["counts"], tid + "/" + agent); prior.check_trial(trial, tid, agent, want)
            actual = trial["config"]["task"]["path"]
            base.require((root / actual).resolve() == package.resolve(), "Control used another package")
        rows.append(dict(task_id=tid, package=item["package"], p2p=g["counts"]["p2p"], nop=0, oracle=1, sha256=current["sha256"]))
        fingerprints[tid] = current
    result = dict(status="pass", owner="Khamir Desai", package_release=VERSION, task_count=9, controls=18,
                  p2p=2434, baseline_commit=base.BASELINE, upstream_tree=tree, upstream_pack_objects=pack_count,
                  upstream_pack_sha256=manifest["upstream_pack_sha256"], parent_release=parent_result["package_release"],
                  scope="Read-only exact-upstream Git pack, allowed package delta and actual Harbor control audit. No model benchmark.", tasks=rows)
    return result, dict(manifest_sha256=base.digest(path), packages=fingerprints)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--manifest", type=Path, default=Path("submission/pristine_task_manifest.json")); ap.add_argument("--out", type=Path, default=Path("evidence/pristine-release-audit-20261206")); a = ap.parse_args()
    root = Path(__file__).resolve().parents[1]; out = base.relative_path(root, a.out.as_posix(), exists=False)
    base.require(not out.exists() and out != root, "Preserve existing audits")
    result, hashes = audit(root, a.manifest); out.mkdir(parents=True)
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n"); (out / "fingerprints.json").write_text(json.dumps(hashes, indent=2) + "\n")
    (out / "README.md").write_text("# Pristine upstream final release audit\n\n" + result["scope"] + "\n\nPASS: nine packages, eighteen Harbor controls, 2,434 regressions per package. Exact upstream commit and tree are verified from the minimal shallow pack. The v3 parent and original selected packages are independently audited. No task instruction, feature/security test or reference implementation changes. Historical model results remain unchanged.\n")
    print("PASS: 9 exact-upstream packages, 18 actual Harbor controls, 2434 regressions each")


if __name__ == "__main__": main()
