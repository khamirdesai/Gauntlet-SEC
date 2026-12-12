#!/usr/bin/env python3
"""Keyless, fresh-checkout review of a committed Gauntlet release.

This runs engineering checks and Harbor controls, never model inference. Saved
evidence verification and fresh container execution have separate receipt fields.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import tomllib
import uuid

ROOT = Path(__file__).resolve().parents[1]


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def clean_environment(environ):
    """The review needs no model credentials or user-specific Gauntlet settings."""
    return {k: v for k, v in environ.items() if not (
        k.startswith("GAUNTLET_") or k.upper().endswith("_TOKEN") or any(s in k.upper() for s in
        ("API_KEY", "API_TOKEN", "ACCESS_TOKEN", "AUTH_TOKEN")))}


def inspect_control(job, item, agent):
    """Reject missing/duplicate trials, harness exceptions and stale suite counts."""
    rewards = list(job.glob("*/verifier/reward.txt"))
    if len(rewards) != 1:
        raise ValueError("Expected exactly one trial reward")
    trial = rewards[0].parent.parent
    result = json.loads((trial / "result.json").read_text())
    if result.get("exception_info"):
        raise ValueError("Harbor infrastructure exception is not a control result")
    proof_path = trial / "verifier/results.json"
    proof = json.loads(proof_path.read_text())
    want = 1 if agent == "oracle" else 0
    if float(rewards[0].read_text()) != want or proof.get("rewards", {}).get("reward") != want:
        raise ValueError("Wrong control reward")
    if proof.get("report_found") is not True:
        raise ValueError("Missing report")
    errors = proof.get("collect_errors", [])
    if errors:
        # On the pristine baseline the new feature module does not exist yet.
        # Accept only that exact absence, never another dependency/import error.
        module = item.get("contract_module")
        marker = f"ModuleNotFoundError: No module named '{module}'"
        if agent != "nop" or not module or not all(isinstance(e, str) and e.rstrip().endswith(marker) for e in errors):
            raise ValueError("Unexpected collection error")
    if proof.get("task_id") != item.get("source_task", item["task_id"]) or proof.get("twin") is not False:
        raise ValueError("Wrong task identity")
    suites = {}
    for suite, key in (("F2P", "f2p"), ("SEC", "sec"), ("P2P", "p2p")):
        row = proof.get("suites", {}).get(suite, {})
        expected = item["counts"][key]
        if row.get("expected") != expected or row.get("passed") != (
                expected if want or suite == "P2P" else 0):
            raise ValueError(f"{suite}: control counts differ from frozen package")
        suites[suite] = {"expected": expected, "passed": row["passed"]}
    return {"task": item["task_id"], "agent": agent, "reward": want, "suites": suites,
            "proof": str(proof_path), "proof_sha256": hashlib.sha256(proof_path.read_bytes()).hexdigest(),
            "trial_result": str(trial / "result.json"),
            "baseline_missing_feature_errors": errors if agent == "nop" else []}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--full", action="store_true", help="Run fresh nop/oracle on all ten packages (default: T02)")
    ap.add_argument("--no-docker", action="store_true", help="Partial source-only review; never reports a complete pass")
    ap.add_argument("--out", type=Path, help="New receipt/check-out directory; never overwrites evidence")
    args = ap.parse_args()
    out = (args.out or ROOT / "work" / ("judge-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                                      + "-" + uuid.uuid4().hex[:6])).resolve()
    out.mkdir(parents=True, exist_ok=False)
    checkout = out / "checkout"
    env = clean_environment(os.environ)
    receipt = {"version": "fresh-checkout-judge-v1", "owner": "Khamir Desai", "member": "Daksh Rathod",
               "started_at_utc": now(), "status": "running", "stages": [], "fresh_controls": [],
               "scope": "Engineering checks and existing-package controls; no model calls, new tasks or benchmark samples.",
               "mode": "source-only" if args.no_docker else "full" if args.full else "one-task-smoke",
               "checkout": str(checkout), "source_commit": subprocess.check_output(
                   ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}

    def save():
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")

    def stage(name, command, cwd=checkout):
        row = {"name": name, "command": list(map(str, command)), "started_at_utc": now()}
        receipt["stages"].append(row)
        log = out / f"{len(receipt['stages']):02}-{name}.log"
        row["log"] = str(log)
        save()
        print(f"RUN  {name}", flush=True)
        started = time.monotonic()
        with log.open("w") as stream:
            result = subprocess.run(row["command"], cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT)
        row.update(returncode=result.returncode, elapsed_seconds=round(time.monotonic() - started, 3),
                   finished_at_utc=now(), status="pass" if result.returncode == 0 else "fail")
        save()
        if result.returncode:
            raise RuntimeError(f"{name} failed; inspect {log}")
        print(f"PASS {name}", flush=True)

    try:
        stage("clone", ["git", "clone", "--no-hardlinks", "--quiet", str(ROOT), str(checkout)], cwd=ROOT)
        stage("pin", ["git", "checkout", "--detach", "--quiet", receipt["source_commit"]])
        stage("install", ["uv", "sync", "--frozen", "--python", "3.12"])
        py = str(checkout / ".venv/bin/python")
        # The default review should give useful feedback without executing the
        # complete subprocess-heavy probe fixture corpus. FULL=1 retains it.
        test_paths = (["tests/"] if args.full else ["tests/test_judge.py", "tests/test_source_bound_logging.py", "tests/test_generation_campaign.py",
            "tests/test_replay_native_campaign.py", "tests/test_native_generation_campaign.py",
            "tests/test_live_generator.py", "tests/test_requirement_witness_audit.py",
            "tests/test_prospective_audit.py", "tests/drafter/test_generator_v2.py"])
        receipt["unit_scope"] = "all non-Docker tests" if args.full else "focused generator, audit and judge tests"
        stage("unit", [py, "-m", "pytest", "-q", "-m", "not docker", *test_paths])
        stage("release-evidence", [py, "-m", "scripts.verify_enhanced_selection"])
        stage("experimental-logging-evidence", [py, "-m", "scripts.verify_logging"])
        stage("native-funnel-replay", [py, "-m", "scripts.replay_native_campaign", "--out",
                                      str(out / "native-funnel-replay")])
        receipt["saved_evidence_verified"] = True
        if not args.no_docker:
            stage("docker", ["docker", "info", "--format", "{{.ServerVersion}}"])
            manifest = json.loads((checkout / "submission/final_enhanced_task_manifest.json").read_text())
            items = manifest["tasks"] if args.full else [r for r in manifest["tasks"] if r["task_id"] == "t02a-click"]
            if len(items) != (10 if args.full else 1):
                raise ValueError("Unexpected task selection")
            receipt["planned_fresh_controls"] = len(items) * 2
            for item in items:
                config = tomllib.loads((checkout / item["package"] / "task.toml").read_text())
                contract = config["metadata"]["gauntlet"]["contract_file"]
                item = dict(item, source_task=config["metadata"]["gauntlet"]["source_task"],
                            contract_module=contract.removeprefix("src/").removesuffix(".py").replace("/", "."))
                for agent in ("nop", "oracle"):
                    name = item["task_id"] + "-" + agent
                    jobs = out / "harbor"
                    stage(name, ["uv", "tool", "run", "--from", "harbor==0.25.0", "harbor", "run",
                                 "-p", item["package"], "-a", agent, "-k", "1", "-o", str(jobs),
                                 "--job-name", name, "--no-delete", "-y", "-q"])
                    receipt["fresh_controls"].append(inspect_control(jobs / name, item, agent))
                    save()
        receipt["status"] = "partial-source-only" if args.no_docker else "pass"
    except Exception as exc:
        receipt.update(status="fail", error_type=type(exc).__name__, error=str(exc))
        print(f"FAIL {exc}", flush=True)
    finally:
        receipt["finished_at_utc"] = now()
        save()
    print(f"Receipt: {out / 'receipt.json'}", flush=True)
    return 1 if receipt["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
