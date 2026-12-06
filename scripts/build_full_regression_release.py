#!/usr/bin/env python3
"""Version selected tasks with the restored default upstream regression suite.

This is deterministic repackaging of validated source, not fresh LLM generation
or model evaluation. Historical packages, tests and observations are preserved.
Feature/security tests, reference patches and instructions are byte-identical.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tomllib

from gauntlet.packager.harbor import dump_toml
from scripts.verify_submission import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[1]
VERSION = "full-regression-v3"


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(root: Path, output: Path, manifest_path: Path) -> dict:
    parent_manifest = root / "submission/task_manifest.json"
    selected = json.loads(parent_manifest.read_text())
    baseline_path = root / "evidence/full-baseline-20261206/summary.json"
    baseline = json.loads(baseline_path.read_text())
    full = json.loads((baseline_path.parent / "baseline.json").read_text())
    restored = set(baseline["restored_tests"])
    expected = sorted(full["p2p"])
    if baseline.get("status") != "pass" or baseline.get("baseline_commit") != BASELINE:
        raise ValueError("A clean full-suite baseline at the approved commit is required")
    if len(expected) != len(set(expected)) or len(expected) != baseline["p2p"] or not restored:
        raise ValueError("Invalid restored regression set")
    if output.exists() or manifest_path.exists():
        raise ValueError("Release output exists; choose a new package version")
    if not output.resolve().is_relative_to(root) or not manifest_path.resolve().is_relative_to(root):
        raise ValueError("Release output must stay inside this checkout")
    rows = []
    output.mkdir(parents=True)
    for item in selected["tasks"]:
        parent = root / item["package"]
        target = output / item["task_id"]
        previous = json.loads((parent / "tests/pass_to_pass.json").read_text())
        if set(expected) != set(previous) | restored or set(previous) & restored:
            raise ValueError("Release must add exactly the newly restored baseline tests")
        parent_hash = fingerprint(parent)["sha256"]
        shutil.copytree(parent, target)
        docker = target / "environment/Dockerfile"
        old = "--no-install-recommends git inotify-tools ca-certificates procps \\\n"
        new = "--no-install-recommends git inotify-tools ca-certificates procps less \\\n"
        text = docker.read_text()
        if text.count(old) != 1:
            raise ValueError("Unexpected Docker dependency layer")
        docker.write_text(text.replace(old, new, 1))
        (target / "tests/pass_to_pass.json").write_text(json.dumps(expected, indent=1) + "\n")
        verifier = target / "tests/gauntlet/manifest.json"
        v = json.loads(verifier.read_text())
        v["expected"]["P2P"] = expected
        verifier.write_text(json.dumps(v, indent=1, sort_keys=True) + "\n")
        config_path = target / "task.toml"
        c = tomllib.loads(config_path.read_text())
        c["metadata"].update(package_revision=3, package_release=VERSION)
        g = c["metadata"]["gauntlet"]
        g.update(release_version=VERSION, parent_package=item["package"], parent_package_sha256=parent_hash)
        g["counts"]["p2p"] = len(expected)
        for f in (target / "tests").rglob("*"):
            if f.is_file():
                g["checksums"]["tests"][f.relative_to(target / "tests").as_posix()] = digest(f)
        config_path.write_text(dump_toml(c))
        rows.append(dict(task_id=item["task_id"], path=str(target.relative_to(root)),
                         package=str(target.relative_to(root)), parent_package=item["package"],
                         parent_package_sha256=parent_hash, validation_kind="release",
                         validation="evidence/final-package-20261206/README.md"))
    manifest = dict(submission_owner="Khamir Desai", baseline_commit=BASELINE,
                    package_release=VERSION, parent_manifest="submission/task_manifest.json",
                    parent_manifest_sha256=digest(parent_manifest),
                    baseline_evidence=str(baseline_path.relative_to(root)),
                    dataset=str(output.relative_to(root)), task_count=len(rows), tasks=rows,
                    notes=["Exactly one approved target repository: pallets/click at the verified release baseline.",
                           "Adds the 24 less-dependent pager regressions; all 2434 default upstream cases pass in three clean baseline runs.",
                           "Features, security tests, reference patches and instructions are unchanged from the parent selection, including T09v2.",
                           "Historical model cohorts keep their 2410-P2P package versions; no model has been reevaluated on this release.",
                           "Calibration status must be established by separate fresh Harbor nop/oracle controls before submission."])
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "tasks_out/final-v3")
    ap.add_argument("--manifest", type=Path, default=ROOT / "submission/final_task_manifest.json")
    a = ap.parse_args()
    m = build(ROOT, a.out.resolve(), a.manifest.resolve())
    print(json.dumps(dict(tasks=m["task_count"], dataset=m["dataset"], version=VERSION)))


if __name__ == "__main__":
    main()
