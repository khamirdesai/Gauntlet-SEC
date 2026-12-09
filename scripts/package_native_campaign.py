#!/usr/bin/env python3
"""Export an admitted native-authoring task with the exact upstream Git baseline.

Each task has separate source, admission and packaging receipts. No frozen
submission package or model observation is replaced. Harbor controls are separate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from gauntlet.config import Settings
from gauntlet.packager.harbor import HarborAdapter, build_package, dump_toml
from gauntlet.pipeline import _digest_dir, validator_digest
from scripts.build_pristine_release import restore_command
from scripts.verify_submission import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = "native-authoring-v2-20261208"
VERSION = "native-generation-harbor-v1-20261208"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def package(task_id):
    if task_id not in ("t01b-click", "t05c-click"):
        raise ValueError("Only the two preregistered native-authoring plans are eligible")
    source = ROOT / "work" / CAMPAIGN / "generate/click/tasks" / task_id
    settings = Settings(evidence_dir=ROOT / "evidence" / CAMPAIGN, reference_reruns=5, coverage_min=0.8)
    source_digest = _digest_dir(list(source.rglob("*")), source)
    v_digest = validator_digest(settings)
    key = sha((source_digest + v_digest).encode())
    cache = ROOT / "work" / CAMPAIGN / "cache/validations/click" / key
    result = json.loads((cache / "result.json").read_text())
    if not result.get("ship") or {g["gate"] for g in result["gates"] if g["passed"]} != {f"G{i}" for i in range(1, 9)}:
        raise ValueError("The exact current source has no all-gate admission")
    output = ROOT / "tasks_out" / VERSION
    source_set = ("native-admitted-sources-v1-20261208" if CAMPAIGN == "native-authoring-v2-20261208"
                  else CAMPAIGN + "-admitted-sources")
    stable_source = ROOT / "tasks_out" / source_set / task_id
    evidence = ROOT / "evidence" / VERSION / task_id
    if (output / task_id).exists() or stable_source.exists() or evidence.exists():
        raise ValueError("Preserve existing exports")
    evidence.mkdir(parents=True)
    stable_source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, stable_source)
    if _digest_dir(list(stable_source.rglob("*")), stable_source) != source_digest:
        raise ValueError("Source changed during export")
    for name in ("result.json", "evidence.tar.gz"):
        shutil.copy2(cache / name, evidence / name)
    pkg = build_package(stable_source, ROOT / "work" / VERSION / task_id, settings=settings, repo_plants=False)
    # Use the same verified minimal upstream pack as the original exact-HEAD release.
    parent = json.loads((ROOT / "submission/pristine_task_manifest.json").read_text())
    pack = (ROOT / "tasks_out/final-v4/t01a-click/environment/upstream.pack").read_bytes()
    if sha(pack) != parent["upstream_pack_sha256"]:
        raise ValueError("Verified upstream pack changed")
    docker = pkg.files["environment/Dockerfile"].decode()
    init = "RUN /opt/gauntlet/squash.sh /repo > /opt/gauntlet/base-commit && chown -R agent:agent /repo\n"
    if docker.count(init) != 1:
        raise ValueError("Unexpected Git initialization")
    pkg.add("environment/Dockerfile", docker.replace(init, restore_command(parent["upstream_tree"]), 1))
    pkg.add("environment/upstream.pack", pack)
    verifier = json.loads(pkg.files["tests/gauntlet/manifest.json"])
    verifier["base_commit"] = BASELINE
    pkg.add("tests/gauntlet/manifest.json", json.dumps(verifier, indent=1, sort_keys=True) + "\n")
    config = pkg.config
    config["metadata"].update(package_revision=1, package_release=VERSION)
    g = config["metadata"]["gauntlet"]
    g.update(release_version=VERSION, squashed_commit=BASELINE, git_head_mode="exact-upstream-shallow",
             upstream_pack_sha256=sha(pack), authoring_cohort=CAMPAIGN,
             admitted_source=stable_source.relative_to(ROOT).as_posix(), admitted_source_digest=source_digest)
    g["checksums"]["tests"]["gauntlet/manifest.json"] = sha(pkg.files["tests/gauntlet/manifest.json"])
    pkg.add("task.toml", dump_toml(config))
    target = HarborAdapter().write(pkg, output)
    for rel, digest in g["checksums"]["tests"].items():
        if sha((target / "tests" / rel).read_bytes()) != digest:
            raise ValueError("Exported verifier checksum mismatch")
    receipt = {"task_id": task_id, "owner": "Khamir Desai", "member": "Daksh Rathod",
               "scope": "Fresh native-authored task source passed G1-G8; exact-upstream Harbor export. No solver evaluation. Controls require separate proof.",
               "authoring_cohort": CAMPAIGN, "package_version": VERSION, "baseline_commit": BASELINE,
               "package": target.relative_to(ROOT).as_posix(), "package_sha256": fingerprint(target)["sha256"],
               "source": stable_source.relative_to(ROOT).as_posix(), "source_digest": source_digest,
               "source_files": fingerprint(stable_source)["files"], "validator_digest": v_digest,
               "validation_cache_key": key, "admission_result_sha256": sha((evidence / "result.json").read_bytes()),
               "admission_archive_sha256": sha((evidence / "evidence.tar.gz").read_bytes()), "counts": g["counts"],
               "packaging_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    (evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["t01b-click", "t05c-click"])
    parser.add_argument("--campaign", default=CAMPAIGN)
    parser.add_argument("--version", default=VERSION)
    args = parser.parse_args()
    if not all(v.replace("-", "").isalnum() for v in (args.campaign, args.version)):
        parser.error("Use simple version labels")
    CAMPAIGN, VERSION = args.campaign, args.version
    package(args.task)
