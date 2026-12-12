"""Export the experimental logging calibration as a separately labeled Harbor task."""
import hashlib
import json
from pathlib import Path

from gauntlet.config import Settings
from gauntlet.packager.harbor import HarborAdapter, build_package, dump_toml
from scripts.build_pristine_release import restore_command
from scripts.verify_submission import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION = "source-bound-logging-v2-20261209"
VERSION = "source-bound-logging-harbor-v2-20261209"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    evidence = ROOT / "evidence" / CALIBRATION
    summary = json.loads((evidence / "summary.json").read_text())
    source = evidence / "source"
    if summary["status"] != "pass" or fingerprint(source)["sha256"] != summary["source_sha256"]:
        raise ValueError("A passing frozen experimental calibration is required")
    output = ROOT / "tasks_out" / VERSION
    if output.exists():
        raise ValueError("Preserve existing export")
    pkg = build_package(source, ROOT / "work" / VERSION, Settings(evidence_dir=evidence))
    upstream = json.loads((ROOT / "submission/pristine_task_manifest.json").read_text())
    pack = (ROOT / "tasks_out/final-v4/t01a-click/environment/upstream.pack").read_bytes()
    if digest(pack) != upstream["upstream_pack_sha256"]:
        raise ValueError("Upstream pack changed")
    init = "RUN /opt/gauntlet/squash.sh /repo > /opt/gauntlet/base-commit && chown -R agent:agent /repo\n"
    docker = pkg.files["environment/Dockerfile"].decode()
    if docker.count(init) != 1:
        raise ValueError("Unexpected Git initialization")
    pkg.add("environment/Dockerfile", docker.replace(init, restore_command(upstream["upstream_tree"]), 1))
    pkg.add("environment/upstream.pack", pack)
    verifier = json.loads(pkg.files["tests/gauntlet/manifest.json"])
    verifier["base_commit"] = BASELINE
    pkg.add("tests/gauntlet/manifest.json", json.dumps(verifier, indent=1, sort_keys=True) + "\n")
    c = pkg.config; c["metadata"].update(package_revision=1, package_release=VERSION)
    g = c["metadata"]["gauntlet"]
    g.update(release_version=VERSION, admission_policy=CALIBRATION,
             admission_scope="Post-hoc experimental policy; not original validator admission or a model benchmark",
             squashed_commit=BASELINE, git_head_mode="exact-upstream-shallow", upstream_pack_sha256=digest(pack))
    g["checksums"]["tests"]["gauntlet/manifest.json"] = digest(pkg.files["tests/gauntlet/manifest.json"])
    pkg.add("task.toml", dump_toml(c))
    target = HarborAdapter().write(pkg, output)
    for path, expected in g["checksums"]["tests"].items():
        if digest((target / "tests" / path).read_bytes()) != expected:
            raise ValueError("Verifier checksum mismatch")
    receipt = {"task_id": "t05c-click", "package": target.relative_to(ROOT).as_posix(),
               "package_sha256": fingerprint(target)["sha256"], "counts": g["counts"],
               "admission_policy": CALIBRATION, "baseline_commit": BASELINE,
               "scope": "One experimental Harbor export. Original T05c rejection and all historical solver results remain unchanged. Fresh controls are separate."}
    (evidence / "package-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("Exported experimental task; no Harbor control result claimed yet")


if __name__ == "__main__":
    main()
