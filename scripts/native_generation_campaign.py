#!/usr/bin/env python3
"""Bounded native-Codex task authoring, separate from solver evaluation.

Each A/B request starts an ephemeral, read-only CLI context in an empty temporary
directory. Only the serialized request is supplied. B receives no A patch/tests.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMClient, LLMError
from gauntlet.pipeline import generate
from scripts.judge import clean_environment

ROOT = Path(__file__).resolve().parents[1]
LABEL = "native-authoring-v2-20261208"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NativeTransport:
    def __init__(self, out, protocol):
        self.out, self.protocol = out, protocol
        self.started, self.records = time.monotonic(), []

    def __call__(self, request):
        if len(self.records) >= self.protocol["max_native_calls"] or time.monotonic() - self.started >= self.protocol["max_seconds"]:
            raise LLMError("Native authoring campaign budget exhausted")
        number = len(self.records) + 1
        folder = self.out / "native-calls" / f"{number:03}"
        folder.mkdir(parents=True)
        (folder / "request.json").write_text(json.dumps(request.payload(), indent=2) + "\n")
        prompt = ("Task-authoring request. Use ONLY the supplied context; do not call tools, browse, "
                  "inspect other directories, or delegate. Return exactly one JSON object, without markdown. "
                  "This is drafting, not a benchmark claim.\n\n" + request.as_markdown())
        row = {"request": number, "model": request.model, "request_key": request.key,
               "started_at_utc": now(), "status": "running", "purpose": request.params.get("purpose")}
        self.records.append(row)
        command = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
                   "--sandbox", "read-only", "--model", request.model, "--json", "--color", "never",
                   "--output-last-message", str(folder / "response.txt"), "-"]
        row["command"] = command
        remaining = self.protocol["max_seconds"] - (time.monotonic() - self.started)
        try:
            with tempfile.TemporaryDirectory(prefix="gauntlet-native-request-") as empty:
                process = subprocess.Popen(command, cwd=empty, env=clean_environment(os.environ),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    start_new_session=True)
                try:
                    stdout, stderr = process.communicate(prompt, timeout=min(self.protocol["per_call_seconds"], remaining))
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        stdout, stderr = process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        stdout, stderr = process.communicate()
                    (folder / "events.jsonl").write_text(stdout)
                    (folder / "stderr.txt").write_text(stderr)
                    row["status"] = "timeout"
                    raise LLMError("Native CLI authoring request timed out") from None
            (folder / "events.jsonl").write_text(stdout)
            (folder / "stderr.txt").write_text(stderr)
            row["returncode"] = process.returncode
            if process.returncode or not (folder / "response.txt").is_file():
                row["status"] = "cli_error"
                raise LLMError("Native CLI did not return a usable authoring response; raw events retained")
            row["status"] = "response"
            row["response_sha256"] = sha(folder / "response.txt")
            return (folder / "response.txt").read_text()
        finally:
            row["finished_at_utc"] = now()
            (self.out / "native-usage.json").write_text(json.dumps(self.records, indent=2) + "\n")


def prepare(parent=None, max_calls=12):
    out = ROOT / "evidence" / LABEL
    if out.exists() or (ROOT / "work" / LABEL).exists():
        raise ValueError("Preserve previous runs")
    out.mkdir()
    protocol = {"cohort": LABEL, "owner": "Khamir Desai", "member": "Daksh Rathod", "prepared_at_utc": now(),
                "scope": "New post-submission native authoring experiment. CLI responses draft tasks; this is not a coding-model benchmark.",
                "models": {"a": "gpt-6-astra", "b": "gpt-6-sol"}, "seed": 20261223,
                "previous_attempt": "evidence/native-authoring-v1-20261208/operation-summary.json",
                "model_selection": "The installed CLI refreshed its accessible catalog after rejecting newer desktop model labels; these two labels appear in that CLI catalog. Availability is still subject to actual execution.",
                "plans": 2, "templates": ["T01", "T05"], "repair_rounds": 3, "reference_reruns": 5,
                "coverage_min": 0.8, "authoring_contract_version": 2, "prompt_context_chars": 60000,
                "max_native_calls": max_calls, "per_call_seconds": 180, "max_seconds": 1800,
                "token_limit": "No per-call token cap is asserted for native CLI; wall time and invocation counts are bounded.",
                "cost": "Uses the already configured ChatGPT native CLI session. No dollar cost or API price equivalence is asserted.",
                "cli_version": subprocess.check_output(["codex", "--version"], text=True).strip(),
                "driver_sha256": sha(Path(__file__)),
                "baseline_proof_sha256": sha(ROOT / "evidence/full-baseline-20261206/summary.json"),
                "isolation": "Each CLI request has a fresh ephemeral read-only context in an empty directory; instructed to use only its serialized prompt. B is built by the existing independent-reference prompt builder without A patch or hidden tests.",
                "selection": "Same two seed/template plans as earlier authoring attempts; all outcomes retained.",
                "cache": "New empty response/validation caches; no prior provider completions copied.",
                "acceptance": "Existing full G1-G8 admission with five A reruns and independent B; package Harbor controls are separate.",
                "limitations": ["Prompt isolation is not an external independent authorship attestation.",
                                "Model labels identify requested CLI configurations, not an independently verified model identity.",
                                "No native output is counted as a solver evaluation or a new human collaborator."]}
    if parent:
        directory = ROOT / "evidence" / parent
        protocol["parent_cohort"] = parent
        protocol["continuation_scope"] = "Replay prior valid drafts and validations; continue the interrupted repair only. Carried-forward admission is not fresh generation."
        protocol["parent_inputs"] = {p.relative_to(directory).as_posix(): sha(p)
            for name in ("responses", "validation-history") for p in sorted((directory / name).rglob("*")) if p.is_file()}
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    (out / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    print("Prepared native authoring protocol; commit before --execute.")


def run():
    out, work = ROOT / "evidence" / LABEL, ROOT / "work" / LABEL
    path = out / "protocol.json"
    protocol = json.loads(path.read_text())
    if sha(Path(__file__)) != protocol["driver_sha256"] or subprocess.check_output(
            ["git", "show", "HEAD:" + path.relative_to(ROOT).as_posix()], cwd=ROOT) != path.read_bytes():
        raise ValueError("Commit the unchanged protocol and driver first")
    if work.exists() or (out / "operation-summary.json").exists():
        raise ValueError("Preserve previous executions")
    proof_path = ROOT / "evidence/full-baseline-20261206/summary.json"
    if sha(proof_path) != protocol["baseline_proof_sha256"]:
        raise ValueError("Baseline proof changed")
    proof = json.loads(proof_path.read_text())
    if proof["status"] != "pass" or proof["p2p"] != 2434:
        raise ValueError("Missing full baseline proof")
    baseline = json.loads((proof_path.parent / "baseline.json").read_text())
    profile = json.loads((ROOT / "evidence/click/profile.json").read_text())
    profile.update(env_image=proof["image_id"], p2p_tests=baseline["p2p"],
                   flaky_tests=baseline["flaky"], failing_tests=baseline["failing"])
    (out / "click").mkdir()
    (out / "click/profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    settings = Settings(seed=protocol["seed"], run_label=LABEL, generator_contract_version=2,
        cache_dir=work / "cache/llm", work_dir=work, tasks_out=ROOT / "tasks_out" / LABEL, evidence_dir=out,
        drafter_model=protocol["models"]["a"], second_drafter_model=protocol["models"]["b"],
        prompt_context_chars=protocol["prompt_context_chars"], repair_rounds=protocol["repair_rounds"],
        reference_reruns=protocol["reference_reruns"], coverage_min=protocol["coverage_min"])
    if protocol.get("parent_cohort"):
        parent = ROOT / "evidence" / protocol["parent_cohort"]
        for rel, checksum in protocol["parent_inputs"].items():
            if sha(parent / rel) != checksum:
                raise ValueError("Declared parent evidence changed")
        shutil.copytree(parent / "responses", settings.cache_dir)
        shutil.copytree(parent / "validation-history", work / "cache/validations/click")
    transport = NativeTransport(out, protocol)
    client = LLMClient(settings, provider="native_codex", transport=transport)
    summary = {"started_at_utc": now(), "code_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "protocol_sha256": sha(path)}
    try:
        result = generate(ROOT / "repos/click", profile["sha"], protocol["plans"], settings.seed,
            settings=settings, client=client, templates=protocol["templates"], workers=2,
            say=lambda message: print(message, flush=True))
        summary.update(status="completed_attempt", shipped=len(result.shipped), plans=len(result.outcomes),
                       tasks=[{"task_id": t.task_id, "status": t.status, "history": t.history,
                               "counts": t.counts} for t in result.outcomes])
    except Exception as exc:
        summary.update(status="infrastructure_error", error_type=type(exc).__name__)
        raise
    finally:
        summary.update(finished_at_utc=now(), llm_calls=client.calls, native_invocations=len(transport.records),
                       elapsed_seconds=round(time.monotonic() - transport.started, 3))
        (out / "operation-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        responses = out / "responses"
        responses.mkdir(exist_ok=True)
        for f in settings.cache_dir.glob("*.json"):
            shutil.copy2(f, responses / f.name)
        (out / "SHA256.json").write_text(json.dumps({f.relative_to(out).as_posix(): sha(f)
            for f in sorted(out.rglob("*")) if f.is_file() and f.name != "SHA256.json"}, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--label", default=LABEL)
    parser.add_argument("--parent")
    parser.add_argument("--max-calls", type=int, choices=range(1, 13), default=12)
    args = parser.parse_args()
    if not args.label.replace("-", "").isalnum() or (args.parent and not args.parent.replace("-", "").isalnum()):
        parser.error("Use simple cohort labels")
    LABEL = args.label
    run() if args.execute else prepare(args.parent, args.max_calls)
