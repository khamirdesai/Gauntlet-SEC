#!/usr/bin/env python3
"""Replay the complete native-authoring funnel twice, with no inference or validation.

Recorded errors are replayed as errors. A missing response or validation receipt
fails closed; it can never trigger a provider, Docker or a replacement success.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from gauntlet import pipeline
from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMClient, LLMError
from scripts.factory_replay import cached_profile, fingerprints, require_cached

ROOT = Path(__file__).resolve().parents[1]
COHORT = ROOT / "evidence/native-authoring-v2-20261208"
BASELINE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def ensure_baseline():
    repo = ROOT / "repos/click"
    if repo.exists():
        return
    manifest = json.loads((ROOT / "submission/pristine_task_manifest.json").read_text())
    pack = (ROOT / "tasks_out/final-v4/t01a-click/environment/upstream.pack").read_bytes()
    if hashlib.sha256(pack).hexdigest() != manifest["upstream_pack_sha256"]:
        raise ValueError("Verified baseline pack changed")
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "index-pack", "--stdin"], input=pack, check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "update-ref", "HEAD", BASELINE], check=True)
    (repo / ".git/shallow").write_text(BASELINE + "\n")
    subprocess.run(["git", "-C", str(repo), "reset", "--hard", "--quiet", BASELINE], check=True)


class RecordedClient(LLMClient):
    def __init__(self, settings):
        super().__init__(settings, provider="replay")
        self.recorded_errors = {}
        self.errors_replayed = []
        rows = json.loads((COHORT / "native-usage.json").read_text())
        for row in rows:
            if row["status"] != "response":
                self.recorded_errors[row["request_key"]] = row["status"]

    def complete(self, request):
        if self.cache.get(request) is None and request.key in self.recorded_errors:
            self.errors_replayed.append(request.key)
            raise LLMError("Native CLI did not return a usable authoring response; raw events retained")
        return super().complete(request)


def replay(destination):
    protocol = json.loads((COHORT / "protocol.json").read_text())
    evidence = destination / "evidence"
    (evidence / "click").mkdir(parents=True)
    shutil.copy2(COHORT / "click/profile.json", evidence / "click/profile.json")
    cache = destination / "cache"
    shutil.copytree(COHORT / "responses", cache / "llm")
    shutil.copytree(COHORT / "validation-history", cache / "validations/click")
    settings = Settings(seed=protocol["seed"], run_label=protocol["cohort"], generator_contract_version=2,
        llm_provider="replay", cache_dir=cache / "llm", work_dir=destination / "work",
        tasks_out=destination / "tasks", evidence_dir=evidence,
        drafter_model=protocol["models"]["a"], second_drafter_model=protocol["models"]["b"],
        prompt_context_chars=protocol["prompt_context_chars"], repair_rounds=protocol["repair_rounds"],
        reference_reruns=protocol["reference_reruns"], coverage_min=protocol["coverage_min"])
    client = RecordedClient(settings)
    old_validate, old_analyze = pipeline.run_validation, pipeline.load_or_analyze
    pipeline.run_validation, pipeline.load_or_analyze = require_cached, cached_profile
    try:
        result = pipeline.generate(ROOT / "repos/click", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
            protocol["plans"], protocol["seed"], settings=settings, client=client,
            templates=protocol["templates"], say=lambda _: None)
    finally:
        pipeline.run_validation, pipeline.load_or_analyze = old_validate, old_analyze
    expected = json.loads((COHORT / "operation-summary.json").read_text())["tasks"]
    actual = [{"task_id": r.task_id, "status": r.status, "history": r.history, "counts": r.counts}
              for r in result.outcomes]
    sources = fingerprints(destination / "tasks/sources")
    original = fingerprints(ROOT / "tasks_out/native-authoring-v2-20261208/sources")
    return {"matches_all_outcomes": actual == expected, "outcomes": actual,
            "matches_admitted_source_bytes": sources == original, "source_hashes": sources,
            "calls": client.calls, "recorded_errors_replayed": len(client.errors_replayed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    try:
        ensure_baseline()
        for _ in range(2):
            with tempfile.TemporaryDirectory(prefix="gauntlet-native-replay-") as temp:
                rows.append(replay(Path(temp)))
        passed = all(r["matches_all_outcomes"] and r["matches_admitted_source_bytes"]
                     and r["calls"]["live"] == 0 and r["recorded_errors_replayed"] == 1 for r in rows)
        passed = passed and rows[0]["source_hashes"] == rows[1]["source_hashes"]
        result = {"status": "pass" if passed else "fail", "runs": rows}
    except Exception as exc:
        result = {"status": "fail", "error_type": type(exc).__name__, "error": str(exc), "runs": rows}
    result.update(scope="Two clean cache-only replays of all two-plan outcomes and admitted bytes. No new generation, model trials, validation execution or inference.",
                  owner="Khamir Desai", cohort=COHORT.relative_to(ROOT).as_posix(),
                  driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (args.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["status"], result.get("error", ""))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
