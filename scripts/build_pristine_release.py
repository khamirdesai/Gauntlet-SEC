#!/usr/bin/env python3
"""Preserve the real upstream Git commit in the full-regression release.

The shallow pack contains exactly the selected commit and its tree/blobs, with
no credentials or unrelated history. Neither upstream source nor task semantics
change. The earlier v3 packages and calibration evidence remain untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tomllib

from gauntlet.packager.harbor import dump_toml
from scripts.verify_submission import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[1]
VERSION = "pristine-upstream-v4"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def restore_command(tree):
    git = "git -c safe.directory=/repo -C /repo"
    return f"""COPY upstream.pack /opt/gauntlet/upstream.pack
RUN {git} init -q \\
 && {git} index-pack --stdin < /opt/gauntlet/upstream.pack \\
 && {git} update-ref HEAD {BASELINE} \\
 && printf '%s\\n' '{BASELINE}' > /repo/.git/shallow \\
 && {git} reset --hard {BASELINE} \\
 && test "$({git} rev-parse HEAD)" = '{BASELINE}' \\
 && test "$({git} rev-parse 'HEAD^{{tree}}')" = '{tree}' \\
 && test -z "$({git} status --porcelain --untracked-files=no)" \\
 && printf '%s\\n' '{BASELINE}' > /opt/gauntlet/base-commit \\
 && chown -R agent:agent /repo
"""


def build(root=ROOT):
    source_manifest = root / "submission/final_task_manifest.json"
    target_manifest = root / "submission/pristine_task_manifest.json"
    output = root / "tasks_out/final-v4"
    if output.exists() or target_manifest.exists():
        raise ValueError("Release exists; choose a new version")
    previous = json.loads(source_manifest.read_text())
    if previous["package_release"] != "full-regression-v3":
        raise ValueError("Expected the calibrated v3 parent")
    repository = root / "repos/click"
    tree = subprocess.check_output(["git", "-C", str(repository), "rev-parse", BASELINE + "^{tree}"], text=True).strip()
    objects = [BASELINE] + [x.split(" ", 1)[0] for x in subprocess.check_output(
        ["git", "-C", str(repository), "rev-list", "--objects", BASELINE + "^{tree}"], text=True).splitlines()]
    packed = subprocess.run(["git", "-C", str(repository), "pack-objects", "--stdout", "--window=0",
                             "--compression=9", "--threads=1"],
                            input=("\n".join(objects) + "\n").encode(), capture_output=True, check=True).stdout
    pack_sha = hashlib.sha256(packed).hexdigest()
    output.mkdir(parents=True)
    rows = []
    original = {x["task_id"]: x for x in json.loads((root / "submission/task_manifest.json").read_text())["tasks"]}
    for item in previous["tasks"]:
        parent = root / item["package"]
        target = output / item["task_id"]
        parent_hash = fingerprint(parent)["sha256"]
        shutil.copytree(parent, target)
        docker = target / "environment/Dockerfile"
        old = "RUN /opt/gauntlet/squash.sh /repo > /opt/gauntlet/base-commit && chown -R agent:agent /repo\n"
        text = docker.read_text()
        if text.count(old) != 1:
            raise ValueError("Unexpected parent Git initialization")
        docker.write_text(text.replace(old, restore_command(tree), 1))
        (target / "environment/upstream.pack").write_bytes(packed)
        vpath = target / "tests/gauntlet/manifest.json"
        verifier = json.loads(vpath.read_text()); verifier["base_commit"] = BASELINE
        vpath.write_text(json.dumps(verifier, indent=1, sort_keys=True) + "\n")
        config_path = target / "task.toml"
        config = tomllib.loads(config_path.read_text())
        config["metadata"].update(package_revision=4, package_release=VERSION)
        g = config["metadata"]["gauntlet"]
        g.update(release_version=VERSION, parent_package=item["package"], parent_package_sha256=parent_hash,
                 squashed_commit=BASELINE, git_head_mode="exact-upstream-shallow", upstream_pack_sha256=pack_sha)
        g["checksums"]["tests"]["gauntlet/manifest.json"] = digest(vpath)
        config_path.write_text(dump_toml(config))
        rows.append(dict(task_id=item["task_id"], path=str(target.relative_to(root)), package=str(target.relative_to(root)),
                         parent_package=item["package"], parent_package_sha256=parent_hash,
                         original_package=original[item["task_id"]]["package"],
                         validation_kind="pristine-release", validation="evidence/pristine-package-20261206/README.md"))
    manifest = dict(submission_owner="Khamir Desai", baseline_commit=BASELINE, upstream_tree=tree,
                    package_release=VERSION, parent_manifest="submission/final_task_manifest.json",
                    parent_manifest_sha256=digest(source_manifest), baseline_evidence=previous["baseline_evidence"],
                    upstream_pack_sha256=pack_sha, dataset=str(output.relative_to(root)),
                    task_count=len(rows), tasks=rows, notes=[
                        "Exactly one approved target: pallets/click 8.5.1. The actual Git HEAD and tree match the recorded upstream commit.",
                        "The minimal verified shallow Git pack contains only the upstream commit and its tree/blobs.",
                        "All 2434 default upstream regressions are selected; the 24 pager tests require the included less dependency.",
                        "Instructions, feature/security tests and reference patches are unchanged from the original selection, including T09v2.",
                        "Historical model cohorts retain their prior package/harness versions. No model inference was performed on this release.",
                        "Fresh Harbor controls and source/version audits are separate evidence; calibration does not establish model benchmark performance."])
    target_manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    manifest = build()
    print(json.dumps(dict(version=VERSION, tasks=manifest["task_count"], dataset=manifest["dataset"],
                          upstream_pack_sha256=manifest["upstream_pack_sha256"])))
