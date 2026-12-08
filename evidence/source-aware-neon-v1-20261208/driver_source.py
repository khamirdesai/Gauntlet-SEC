#!/usr/bin/env python3
"""Preregister a bounded fresh source-aware authoring attempt, then execute it.

The two plans retain the earlier seed/templates. No existing response or validation
cache is reused. All G1-G8 gates apply; this is authoring, not a solver benchmark.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMClient, LLMError
from gauntlet.pipeline import generate

ROOT = Path(__file__).resolve().parents[1]
LABEL = "source-aware-v24-campaign-20261208"
RATES = {"gemini-3.5-flash-lite": (0.3, 2.5), "gemini-3.1-flash-lite": (0.25, 1.5),
         "gemini-4-neon": (3.0, 15.0)}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CampaignClient(LLMClient):
    def __init__(self, settings, out, protocol):
        super().__init__(settings)
        self.out, self.protocol = out, protocol
        self.started, self.spent, self.records = time.monotonic(), 0.0, []

    def _post(self, url, body, headers):
        inp, output = RATES[body["model"]]
        # Each UTF-8 byte is conservatively reserved as an input token. Reserve
        # every allowed HTTP attempt and maximum output, including failed calls.
        reserve = self.settings.llm_max_attempts * (
            len(json.dumps(body).encode()) * inp + body["max_tokens"] * output) / 1e6
        if (len(self.records) >= self.protocol["max_completion_requests"]
                or time.monotonic() - self.started >= self.protocol["max_seconds"]
                or self.spent + reserve > self.protocol["max_estimated_text_cost_usd"]):
            raise LLMError("Preregistered authoring budget exhausted")
        number = len(self.records) + 1
        row = {"request": number, "model": body["model"], "started_at_utc": now(),
               "reservation_usd": reserve, "status": "provider_error"}
        self.records.append(row)
        self.spent += reserve
        try:
            response = super()._post(url, body, headers)
            dest = self.out / "provider-responses" / f"{number:03}.json"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(response, indent=2) + "\n")
            usage = response.get("usage", {})
            cost = ((usage.get("prompt_tokens", 0) * inp + usage.get("completion_tokens", 0) * output)
                    / 1e6) if usage else reserve
            # Retain the reservation for any unobserved failed/retried HTTP call.
            # Thus this ledger is a conservative cap, not an invoice estimate.
            row.update(status="response", usage=usage, returned_usage_cost_usd=cost,
                       response_sha256=digest(dest))
            return response
        finally:
            row["finished_at_utc"] = now()
            (self.out / "provider-usage.json").write_text(json.dumps({
                "reserved_cost_usd": self.spent, "requests": self.records}, indent=2) + "\n")


def prepare(label, model_a="gemini-3.5-flash-lite", model_b="gemini-3.1-flash-lite"):
    out = ROOT / "evidence" / label
    if out.exists() or (ROOT / "work" / label).exists():
        raise ValueError("Choose a new label; never replace historical observations")
    out.mkdir()
    protocol = {"cohort": label, "owner": "Khamir Desai", "member": "Daksh Rathod", "prepared_at_utc": now(),
                "scope": "Post-submission authoring experiment; not a coding-model benchmark or a deadline-time result.",
                "authoring_contract": "v2.4 exact source targets, bounded context, four static B attempts",
                "model_a": model_a, "model_b": model_b,
                "key_env": "GEMINI_API_KEY", "plans": 2, "seed": 20261223, "templates": ["T01", "T05"],
                "repair_rounds": 3, "reference_reruns": 5, "coverage_min": 0.8,
                "max_completion_requests": 20, "max_seconds": 2700, "max_estimated_text_cost_usd": 5.0,
                "max_tokens": 24000, "prompt_context_chars": 60000, "provider_attempts_per_request": 2,
                "request_timeout_s": 120, "reasoning_effort": "low", "cache": "New empty model and validation caches",
                "selection": "Earlier seed/templates retained before new outcomes; no cherry-picking accepted tasks.",
                "rates_usd_per_million": RATES, "rates_source": "https://ai.google.dev/gemini-api/docs/pricing/",
                "cost_scope": "Reserve serialized UTF-8 bytes as input tokens plus maximum output for every allowed HTTP attempt; failed requests retain reservation. Not an audited bill.",
                "baseline_proof_sha256": digest(ROOT / "evidence/full-baseline-20261206/summary.json"),
                "driver_sha256": digest(Path(__file__)),
                "retention": "Retain every candidate, draft rejection, gate failure and infrastructure error. Only all-gate passes may ship; Harbor packaging requires separate controls."}
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    (out / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    print(f"Prepared {out / 'protocol.json'}. Commit protocol and driver before --execute.")


def execute(label):
    out, work = ROOT / "evidence" / label, ROOT / "work" / label
    path = out / "protocol.json"
    protocol = json.loads(path.read_text())
    committed = subprocess.check_output(["git", "show", "HEAD:" + path.relative_to(ROOT).as_posix()], cwd=ROOT)
    if committed != path.read_bytes() or digest(Path(__file__)) != protocol["driver_sha256"]:
        raise ValueError("Commit the unchanged protocol and driver before execution")
    if subprocess.check_output(["git", "diff", "HEAD", "--", "gauntlet", "scripts/generation_campaign.py"], cwd=ROOT):
        raise ValueError("Commit the authoring code before execution")
    if work.exists() or (out / "execution.json").exists():
        raise ValueError("Preserve started runs; use a new version for another attempt")
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(protocol["key_env"] + "=") and not os.environ.get(protocol["key_env"]):
            os.environ[protocol["key_env"]] = line.split("=", 1)[1].strip().strip('"\'')
    if not os.environ.get(protocol["key_env"]):
        raise ValueError("Configure the local credential without including it in arguments")
    settings = Settings(seed=protocol["seed"], run_label=label, generator_contract_version=2,
        cache_dir=work / "cache/llm", work_dir=work, tasks_out=ROOT / "tasks_out" / label,
        evidence_dir=out, llm_provider="openai", llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        llm_api_key_env=protocol["key_env"], drafter_model=protocol["model_a"], second_drafter_model=protocol["model_b"],
        llm_max_tokens=protocol["max_tokens"], llm_reasoning_effort=protocol["reasoning_effort"], llm_send_seed=False,
        llm_timeout_s=protocol["request_timeout_s"], llm_max_attempts=protocol["provider_attempts_per_request"],
        prompt_context_chars=protocol["prompt_context_chars"], repair_rounds=protocol["repair_rounds"],
        reference_reruns=protocol["reference_reruns"], coverage_min=protocol["coverage_min"])
    proof_path = ROOT / "evidence/full-baseline-20261206/summary.json"
    if digest(proof_path) != protocol["baseline_proof_sha256"]:
        raise ValueError("Baseline proof changed after preparation")
    proof = json.loads(proof_path.read_text())
    if proof["status"] != "pass" or proof["p2p"] != 2434:
        raise ValueError("Full baseline unavailable")
    baseline = json.loads((ROOT / "evidence/full-baseline-20261206/baseline.json").read_text())
    profile = json.loads((ROOT / "evidence/click/profile.json").read_text())
    profile.update(env_image=proof["image_id"], p2p_tests=baseline["p2p"],
                   flaky_tests=baseline["flaky"], failing_tests=baseline["failing"])
    (out / "click").mkdir()
    (out / "click/profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    client = CampaignClient(settings, out, protocol)
    summary = {"started_at_utc": now(), "protocol_sha256": digest(path), "status": "running",
               "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    (out / "execution.json").write_text(json.dumps(summary, indent=2) + "\n")
    try:
        result = generate(ROOT / "repos/click", profile["sha"], protocol["plans"], settings.seed,
            settings=settings, client=client, workers=2, templates=protocol["templates"],
            say=lambda m: print(m, flush=True))
        summary.update(status="completed_attempt", shipped=len(result.shipped), plans=len(result.outcomes),
            tasks=[{"task_id": t.task_id, "status": t.status, "history": t.history, "counts": t.counts}
                   for t in result.outcomes])
    except Exception as exc:
        summary.update(status="infrastructure_error", error_type=type(exc).__name__)
        raise
    finally:
        summary.update(finished_at_utc=now(), llm_calls=client.calls,
                       elapsed_seconds=round(time.monotonic() - client.started, 3),
                       reserved_cost_usd=client.spent)
        (out / "operation-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        responses = out / "responses"
        responses.mkdir(exist_ok=True)
        for response in settings.cache_dir.glob("*.json"):
            shutil.copy2(response, responses / response.name)
        hashes = {f.relative_to(out).as_posix(): digest(f) for f in sorted(out.rglob("*"))
                  if f.is_file() and f.name != "SHA256.json"}
        (out / "SHA256.json").write_text(json.dumps(hashes, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--label", default=LABEL)
    parser.add_argument("--model-a", choices=sorted(RATES), default="gemini-3.5-flash-lite")
    parser.add_argument("--model-b", choices=sorted(RATES), default="gemini-3.1-flash-lite")
    args = parser.parse_args()
    if not args.label.replace("-", "").isalnum():
        parser.error("Use a simple version label")
    execute(args.label) if args.execute else prepare(args.label, args.model_a, args.model_b)
