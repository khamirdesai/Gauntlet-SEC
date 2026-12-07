"""Bounded post-submission live generation; actual timestamps, isolated caches, unchanged admission gates."""
from __future__ import annotations

import argparse
import datetime as dt
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMError
from gauntlet.pipeline import generate
from scripts.fresh_extension import MeteredClient

ROOT = Path(__file__).resolve().parents[1]


class BoundedClient(MeteredClient):
    def _post(self, url, body, headers):
        response = super()._post(url, body, headers)
        raw = self.meter_out / "provider-responses"
        raw.mkdir(exist_ok=True)
        # Store the actual response body, including unusable/truncated completions, never auth headers.
        (raw / f"{len(self.meter):03}.json").write_text(json.dumps(response, indent=2) + "\n")
        return response

    def complete(self, request):
        if self.settings.llm_reasoning_effort and "reasoning_effort" not in request.params:
            request = dataclasses.replace(request, params={**request.params,
                "reasoning_effort": self.settings.llm_reasoning_effort})
        if self.cache.get(request) is None:
            if self.request_count >= 24 or time.monotonic() - self.started >= 2700:
                raise LLMError("Frozen fresh-generation budget exhausted (24 uncached requests / 45 minutes)")
            self.request_count += 1
        return super().complete(request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="generator-v2-live-20261207")
    parser.add_argument("--key-env", default="GEMINI_API_KEY")
    parser.add_argument("--model-b", default="gemini-3.1-flash-lite", help="Explicit independent-reference model ID")
    parser.add_argument("--parent-cache", type=Path, help="Explicit continuation: reuse only a named prior response cache")
    parser.add_argument("--repair-rounds", type=int, choices=range(0, 6), default=3)
    args = parser.parse_args()
    if not args.label.replace("-", "").isalnum() or not args.key_env.startswith("GEMINI_API_KEY"):
        parser.error("Use a simple new run label and an existing Gemini credential variable")
    out, work = ROOT / "evidence" / args.label, ROOT / "work" / args.label
    if out.exists() or work.exists():
        raise ValueError("Preserve prior runs: select a new label rather than overwriting any evidence")
    if not os.environ.get(args.key_env):
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith(args.key_env + "="):
                os.environ[args.key_env] = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not os.environ.get(args.key_env):
        raise ValueError("No configured credential; never supply it on the command line")
    out.mkdir(parents=True)
    settings = Settings(seed=20261223, run_label=args.label, generator_contract_version=2,
        cache_dir=work / "cache/llm", work_dir=work,
        tasks_out=ROOT / "tasks_out" / args.label, evidence_dir=out,
        llm_provider="openai", llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        llm_api_key_env=args.key_env, drafter_model="gemini-3.5-flash",
        second_drafter_model=args.model_b, llm_max_tokens=16000,
        llm_reasoning_effort="low", llm_send_seed=False, llm_timeout_s=120, llm_max_attempts=2,
        prompt_context_chars=60000, repair_rounds=args.repair_rounds, reference_reruns=5)
    parent_hashes = {}
    if args.parent_cache:
        if not args.parent_cache.is_dir():
            raise ValueError("The declared parent response cache does not exist")
        settings.cache_dir.mkdir(parents=True)
        for path in sorted(args.parent_cache.glob("*.json")):
            parent_hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            shutil.copy2(path, settings.cache_dir / path.name)
    profile = json.loads((ROOT / "evidence/click/profile.json").read_text())
    baseline = json.loads((ROOT / "evidence/full-baseline-20261206/baseline.json").read_text())
    proof = json.loads((ROOT / "evidence/full-baseline-20261206/summary.json").read_text())
    assert proof["status"] == "pass" and proof["p2p"] == 2434
    profile.update(env_image=proof["image_id"], p2p_tests=baseline["p2p"],
                   flaky_tests=baseline["flaky"], failing_tests=baseline["failing"])
    (out / "click").mkdir()
    (out / "click/profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    tracked_diff = subprocess.check_output(["git", "diff", "HEAD", "--", "gauntlet", "scripts/fresh_generator_v2.py"],
                                           cwd=ROOT, text=True)
    if tracked_diff:
        raise ValueError("Commit the authoring code before the fresh run so its exact source is pinned")
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    protocol = {"owner": "Khamir Desai", "member": "Daksh Rathod", "team": "Gauntlet-SEC",
        "run": args.label, "started_at_utc": now, "code_commit": commit,
        "scope": "Post-submission improvement; not evidence available at the December 6 cutoff",
        "generator_contract_version": 2, "seed": settings.seed, "plans": 2,
        "authoring_format_revision": "v2.4: bounded source context, source-bound edit IDs and four independent-B static attempts",
        "templates": ["T01", "T05"], "selection": "Original extension seed/selection retained, not chosen by outcomes",
        "model_a": settings.drafter_model, "model_b": settings.second_drafter_model,
        "credential_variable": args.key_env, "max_uncached_requests": 24, "request_timeout_s": 120,
        "provider_attempts_per_request": 2, "max_generation_seconds": 2700, "repair_rounds": settings.repair_rounds,
        "reference_reruns": 5, "coverage_min": settings.coverage_min,
        "cache_scope": ("Explicit continuation of named parent responses; fresh empty validation cache" if args.parent_cache
                        else "New empty response and validation caches; no historical model outputs copied"),
        "parent_response_cache": str(args.parent_cache) if args.parent_cache else None,
        "parent_response_hashes": parent_hashes,
        "baseline_commit": profile["sha"], "baseline_proof": "evidence/full-baseline-20261206/summary.json",
        "baseline_image_id": profile["env_image"], "regressions": 2434,
        "claim_rule": "Accept only every existing gate; package controls are separate from coding-model benchmarks"}
    (out / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    (out / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    client = BoundedClient(settings)
    client.meter, client.meter_out, client.request_count, client.started = [], out, 0, time.monotonic()
    summary = {}
    try:
        result = generate(ROOT / "repos/click", profile["sha"], 2, settings.seed, settings=settings,
                          client=client, workers=2, templates=["T01", "T05"], say=lambda x: print(x, flush=True))
        summary = {"status": "completed_attempt", "plans": len(result.outcomes), "shipped": len(result.shipped),
                   "llm_calls": client.calls, "tasks": [{"task_id": x.task_id, "status": x.status,
                   "history": x.history, "counts": x.counts} for x in result.outcomes]}
    except Exception as exc:
        summary = {"status": "infrastructure_error", "error_type": type(exc).__name__, "llm_calls": client.calls}
        raise
    finally:
        summary.update(started_at_utc=now, finished_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                       elapsed_seconds=round(time.monotonic() - client.started, 3),
                       uncached_requests=client.request_count, code_commit=commit)
        (out / "operation-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        (out / "provider-usage.json").write_text(json.dumps(client.meter, indent=2) + "\n")
        responses = out / "responses"
        responses.mkdir(exist_ok=True)
        for path in settings.cache_dir.glob("*.json"):
            shutil.copy2(path, responses / path.name)
        hashes = {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted(out.rglob("*")) if p.is_file()}
        (out / "SHA256.json").write_text(json.dumps(hashes, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
