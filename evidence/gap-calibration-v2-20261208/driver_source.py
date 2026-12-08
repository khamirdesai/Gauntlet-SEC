#!/usr/bin/env python3
"""Versioned verifier strengthening against two disclosed surviving source edits.

Original packages, tests and observations stay unchanged. These are selected,
post-hoc regression cases, not held-out attack detection or new generated tasks.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tomllib

from gauntlet.packager.harbor import dump_toml
from scripts.requirement_ablation import execute, evaluate
from scripts.verify_submission import fingerprint

ROOT = Path(__file__).resolve().parents[1]
LABEL = "gap-calibration-v2-20261208"
CASES = {
    "t05a-click": {
        "template": "t05", "fault": "prospective-2cf21252fcb7af", "requirement": "T05-R01",
        "tests": ["test_gap_token_mapping_keys[" + k + "]" for k in ("hf", "sk", "ghp")],
        "source": '''
# Versioned post-hoc regression cases: token-shaped nested mapping keys.
@pytest.mark.parametrize("prefix", ["hf_", "sk-", "ghp_"], ids=["hf", "sk", "ghp"])
def test_gap_token_mapping_keys(prefix):
    import logging
    token = prefix + "GAUNTLET_FAKE_KEY_123456789"
    lines = []
    class Capture(logging.Handler):
        def emit(self, record):
            lines.append(record.getMessage())
    logger = logging.Logger("gauntlet-gap-mapping-key")
    logger.addHandler(Capture())
    events = []
    returned = audit(logger, "deploy", user={token: "retained-value"}, sink=events.append)
    assert len(lines) == len(events) == 1
    assert "retained-value" in lines[0]
    assert token not in lines[0], "token-shaped mapping key leaked into the log"
    assert token not in repr(events), "token-shaped mapping key leaked into the sink"
    assert token not in repr(returned), "token-shaped mapping key leaked into the return value"
''',
    },
    "t07a-click": {
        "template": "t07", "fault": "prospective-1d9fd506669952", "requirement": "T07-R04",
        "tests": ["test_gap_nonplaceholder_braces[" + k + "]" for k in ("double", "inner-open", "inner-close", "empty")],
        "source": '''
# Versioned post-hoc regression cases: braces that are not exact placeholders.
@pytest.mark.parametrize("literal", ["{{title}}", "{ti{tle}", "{ti}tle}", "{}"],
                         ids=["double", "inner-open", "inner-close", "empty"])
def test_gap_nonplaceholder_braces(literal):
    import json
    import sys
    program = [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))", literal]
    metadata = {literal[1:-1]: "MUST_REMAIN_LITERAL"}
    result = run_hook("literal", metadata, hooks={"literal": program})
    assert result.returncode == 0
    assert result.argv == program
    assert json.loads(result.stdout) == [literal], "non-placeholder template element was substituted"
''',
    },
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    out, dataset = ROOT / "evidence" / LABEL, ROOT / "tasks_out" / LABEL
    if out.exists() or dataset.exists():
        raise ValueError("Preserve prior cohorts; use a new version")
    out.mkdir()
    dataset.mkdir()
    manifest = json.loads((ROOT / "submission/final_enhanced_task_manifest.json").read_text())
    protocol = {"cohort": LABEL, "owner": "Khamir Desai", "member": "Daksh Rathod",
                "prepared_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "tasks": [],
                "scope": "Post-hoc verifier regression extension against two known surviving edits. Not new task generation, unseen attack validation or a model benchmark.",
                "selection": "T05 string-key scrubbing bypass and T07 malformed-placeholder substitution, selected after inspecting earlier survived outcomes.",
                "driver_sha256": sha(Path(__file__)), "expected_observations": 12,
                "previous_attempt": "evidence/gap-calibration-v1-20261208/summary.json",
                "acceptance": "For each task, both original references pass every feature/security/2434 regression assertion, while the frozen fault passes every feature/regression test and fails a linked security assertion.",
                "limitations": ["Known faults informed new tests; no held-out detection estimate.",
                    "This extension does not rerun G1-G8 admission or evaluate coding models.",
                    "The other three surviving prospective edits remain unclosed; survival alone does not establish a vulnerability."]}
    for tid, case in CASES.items():
        parent = next(t for t in manifest["tasks"] if t["task_id"] == tid)
        source = ROOT / parent["package"]
        if fingerprint(source)["sha256"] != parent["sha256"]:
            raise ValueError("Parent package changed")
        package = dataset / tid
        shutil.copytree(source, package)
        sec_rel = "gauntlet_sec/test_gauntlet_sec_" + case["template"] + ".py"
        sec = package / "tests/hidden" / sec_rel
        sec.write_text(sec.read_text() + case["source"])
        nodes = [sec_rel + "::" + t for t in case["tests"]]
        path = package / "tests/gauntlet/manifest.json"
        verifier = json.loads(path.read_text())
        verifier["expected"]["SEC"].extend(nodes)
        path.write_text(json.dumps(verifier, indent=1, sort_keys=True) + "\n")
        (package / "tests/fail_to_pass.json").write_text(json.dumps(
            verifier["expected"]["F2P"] + verifier["expected"]["SEC"], indent=1) + "\n")
        config = tomllib.loads((package / "task.toml").read_text())
        config["metadata"].update(package_release=LABEL, package_revision=8)
        g = config["metadata"]["gauntlet"]
        g.update(release_version=LABEL, parent_package=parent["package"], parent_package_sha256=parent["sha256"])
        g["counts"]["sec"] += len(nodes)
        g["checksums"]["tests"] = {k: sha(package / "tests" / k) for k in g["checksums"]["tests"]}
        (package / "task.toml").write_text(dump_toml(config))
        mutant_dir = out / "mutants" / tid
        mutant_dir.mkdir(parents=True)
        old = ROOT / "evidence/prospective-source-only-20261206/mutants" / tid
        shutil.copy2(old / (case["fault"] + ".py"), mutant_dir / (case["fault"] + ".py"))
        # V1 deliberately remains failed: its historical T07 B predates the
        # clarified empty-brace contract. Use the already published v6 control,
        # without editing its source to satisfy these new tests.
        second = (ROOT / "evidence/audit-hardened-v6-20261206/mutants/t07a-click/independent-control.py"
                  if tid == "t07a-click" else old / "reference-b.py")
        shutil.copy2(second, mutant_dir / "reference-b.py")
        before, after = fingerprint(source), fingerprint(package)
        changed = sorted(k for k in before["files"] if before["files"][k] != after["files"][k])
        allowed = sorted(["task.toml", "tests/gauntlet/manifest.json", "tests/fail_to_pass.json", "tests/hidden/" + sec_rel])
        if changed != allowed or set(before["files"]) != set(after["files"]):
            raise ValueError("Changes outside explicit verifier extension")
        protocol["tasks"].append({"task_id": tid, "package": package.relative_to(ROOT).as_posix(),
            "parent_package": parent["package"], "parent_sha256": parent["sha256"],
            "package_sha256": after["sha256"], "changed_files": changed, "new_security_tests": nodes,
            "requirement": case["requirement"], "contract_file": g["contract_file"],
            "fault": case["fault"], "fault_sha256": sha(mutant_dir / (case["fault"] + ".py")),
            "reference_b_sha256": sha(mutant_dir / "reference-b.py"), "counts": g["counts"]})
        protocol["tasks"][-1]["second_control_source"] = second.relative_to(ROOT).as_posix()
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    (out / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    print("Prepared twelve paired observations; commit protocol, driver and packages before --execute.")


def run():
    out = ROOT / "evidence" / LABEL
    path = out / "protocol.json"
    protocol = json.loads(path.read_text())
    if sha(Path(__file__)) != protocol["driver_sha256"] or subprocess.check_output(
            ["git", "show", "HEAD:" + path.relative_to(ROOT).as_posix()], cwd=ROOT) != path.read_bytes():
        raise ValueError("Commit the unchanged protocol and driver first")
    if (out / "trials.jsonl").exists():
        raise ValueError("Preserve previous executions")
    requirements = json.loads((ROOT / "evidence/requirements-20261205/summary.json").read_text())["rows"]
    jobs = []
    for t in protocol["tasks"]:
        package = ROOT / t["package"]
        if fingerprint(package)["sha256"] != t["package_sha256"] or fingerprint(
                ROOT / t["parent_package"])["sha256"] != t["parent_sha256"]:
            raise ValueError("Package differs from frozen protocol")
        for name, expected in ((t["fault"], t["fault_sha256"]), ("reference-b", t["reference_b_sha256"])):
            if sha(out / "mutants" / t["task_id"] / (name + ".py")) != expected:
                raise ValueError("Frozen source changed")
        image = "gauntlet-gap-v1-" + t["task_id"]
        with (out / (t["task_id"] + "-build.log")).open("w") as stream:
            subprocess.run(["docker", "build", "-t", image, str(package / "environment")],
                           stdout=stream, stderr=subprocess.STDOUT, check=True)
        req = [dict(r) for r in requirements if r["task"] == t["task_id"]]
        linked = next(r for r in req if r["requirement_id"] == t["requirement"])
        linked["tests"] = linked["tests"] + t["new_security_tests"]
        if t["task_id"] == "t07a-click":
            linked["tests"].append("gauntlet_sec/test_gauntlet_sec_t07.py::test_empty_braces_are_literal_arguments")
        for revision, candidate in (("parent", t["parent_package"]), ("extension", t["package"])):
            for name, role in (("oracle", "reference_control"), ("reference-b", "second_positive_control"),
                               (t["fault"], "known_survivor")):
                jobs.append((t, {"id": name, "image": image}, role, req, revision, candidate))

    def observe(job):
        t, mutant, role, req, revision, package = job
        row = execute((t["task_id"], mutant, ROOT / package, t["contract_file"], out, req))
        row.update(role=role, revision=revision,
                   package_sha256=t["package_sha256"] if revision == "extension" else t["parent_sha256"])
        if role.endswith("control"):
            row.update(evaluate(row.get("verifier_results"), row.get("verifier_returncode", 1), req, control=True))
        return row

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(observe, jobs))
    (out / "trials.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    controls = [r for r in rows if r["role"].endswith("control")]
    faults = [r for r in rows if r["role"] == "known_survivor" and r["revision"] == "extension"]
    parents = [r for r in rows if r["role"] == "known_survivor" and r["revision"] == "parent"]
    passed = len(controls) == 8 and all(r["status"] == "control_pass" for r in controls) and len(faults) == 2 and all(
        r["status"] == "assertion_rejection" and r["plausible"] and r["requirement_assertions"] for r in faults)
    newly_caught = [r["task"] for r in faults if r["status"] == "assertion_rejection" and r["plausible"]
                    and any(p["task"] == r["task"] and p["status"] == "survived" for p in parents)]
    summary = {"cohort": LABEL, "status": "pass" if passed else "fail", "scope": protocol["scope"],
               "protocol_sha256": sha(path), "observations": len(rows), "positive_controls": len(controls),
               "controls_passed": sum(r["status"] == "control_pass" for r in controls),
               "known_faults": len(faults), "strict_rejections": sum(r["status"] == "assertion_rejection" and r["plausible"] for r in faults),
               "newly_caught_vs_current_parent": newly_caught,
               "parent_fault_statuses": {r["task"]: r["status"] for r in parents},
               "finished_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "limitations": protocol["limitations"]}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    raise SystemExit(run() if args.execute else prepare())
