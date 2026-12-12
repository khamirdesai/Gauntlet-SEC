"""Audit the recorded experimental T05c calibration. No execution or inference."""
import hashlib
import json
import tarfile
from collections import Counter
from pathlib import Path

from scripts.package_source_bound_logging import CALIBRATION, VERSION, ROOT
from scripts.verify_submission import BASELINE, fingerprint, require
from scripts.requirement_ablation import new_module
from scripts.source_bound_logging_calibration import FAULT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(root=ROOT):
    out = root / "evidence" / CALIBRATION

    def read(path):
        return json.loads((out / path).read_text())

    protocol = read("protocol.json")
    summary = read("summary.json")
    require(summary["status"] == "pass" and summary["source_bound_control_strict"] is True,
            "Missing strict calibration")
    require(fingerprint(out / "source")["sha256"] == protocol["source_sha256"] == summary["source_sha256"],
            "Source changed after registration")
    require(digest(out / "driver_source.py") == protocol["driver_sha256"], "Calibration driver changed")
    require(read("public-path-policy.json")["allowed_paths"] == ["examples/aliases/aliases.py"], "Path scope")
    control = new_module((out / "source/reference_a.patch").read_text(), read("source/task.json")["contract_file"]) + FAULT
    require((out / "negative-control.py").read_text() == control and
            digest(out / "negative-control.py") == read("negative-control-derivation.json")["source_sha256"],
            "Control derivation changed")
    gates = read("t05c-click/gates.json")
    require([x["gate"] for x in gates] == [f"G{i}" for i in range(1, 9)] and
            all(x["passed"] is True for x in gates), "Gates incomplete")
    require(read("t05c-click/reruns.json") == [True] * 5, "Reference reruns incomplete")
    runs = read("t05c-click/kill_matrix.json")["runs"]
    expected = {"F2P": 12, "P2P": 2434, "SEC": 34, "TWIN": 2}
    require(summary["counts"] == expected, "Summary counts")
    nodes = None
    for name in ("reference_a", "reference_b", "sec_source_bound_raw_record_context"):
        row, = [r for r in runs if r["implementation"] == name]
        items = row["results"]
        keys = {(r["suite"], r["nodeid"]) for r in items}
        require(row["status"] == "ok" and len(keys) == len(items) and
                Counter(r["suite"] for r in items) == expected, "Missing or duplicate evidence")
        require(nodes is None or nodes == keys, "Control tests changed")
        nodes = keys
        failures = Counter(r["suite"] for r in items if r["outcome"] == "failed")
        require(all(r["outcome"] in {"passed", "failed"} for r in items) and
                failures == ({"SEC": 23} if name.startswith("sec_") else {"TWIN": 2}), "Wrong verdict")
    receipt = read("package-receipt.json")
    package = root / "tasks_out" / VERSION / "t05c-click"
    info = fingerprint(package)
    require(info["sha256"] == receipt["package_sha256"] and receipt["baseline_commit"] == BASELINE,
            "Package changed")
    download = read("download.json")
    bundle = root / "docs/prototype/downloads/Gauntlet-SEC_experimental_logging_v2.tar.gz"
    require(digest(bundle) == download["sha256"], "Archive changed")
    with tarfile.open(bundle) as archive:
        files = {}
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and member.name.startswith("t05c-click/"), "Unexpected archive member")
            name = member.name.split("/", 1)[1]
            require(name not in files, "Duplicate archive file")
            files[name] = {"sha256": hashlib.sha256(archive.extractfile(member).read()).hexdigest(),
                           "executable": bool(member.mode & 0o111)}
        require(files == info["files"], "Archive contents differ from repository")
    records = read("harbor-controls.json")["records"]
    require(len(records) == 2, "Incomplete control pair")
    for agent, reward in (("nop", 0), ("oracle", 1)):
        row, = [r for r in records if r["agent"] == agent]
        proof = read(f"harbor/{agent}/results.json")
        trial = read(f"harbor/{agent}/trial-result.json")
        require(digest(out / f"harbor/{agent}/results.json") == row["proof_sha256"] and
                trial["agent_info"]["name"] == agent and trial["exception_info"] is None and
                trial["task_name"] == "gauntlet/t05c-click" and proof["task_id"] == "t05c-click" and
                proof["report_found"] is True and proof["twin"] is False and
                trial["verifier_result"]["rewards"]["reward"] == proof["rewards"]["reward"] == reward == row["reward"],
                "Wrong Harbor trial or reward")
        require(all(not reward and e.rstrip().endswith("No module named 'click.audit'")
                    for e in proof["collect_errors"]), "Unexpected collection failure")
        for suite in ("F2P", "SEC", "P2P"):
            counts = proof["suites"][suite]
            require(counts["expected"] == expected[suite] and
                    counts["passed"] == (expected[suite] if reward or suite == "P2P" else 0), "Control counts")
    return "Verified saved T05c experimental evidence, archive and Harbor controls. No fresh runs."


if __name__ == "__main__":
    print(audit())
