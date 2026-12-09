"""Paired diagonal and cross-variant controls for old T01a and new T01b.

Interface failures are reported separately from assertion-level differences.
No model inference, new generation or external independent validation is claimed.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from gauntlet.config import Settings
from gauntlet.validator.variation import cross_task
from scripts.verify_submission import fingerprint

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/native-variation-v1-20261209"
SOURCES = {"a": "tasks_out/sources/t01a-click", "b": "tasks_out/native-admitted-sources-v1-20261208/t01b-click"}


def main(execute=False):
    if not execute:
        OUT.mkdir(exist_ok=False)
        protocol = {"sources": {k: {"path": p, "sha256": fingerprint(ROOT / p)["sha256"]} for k, p in SOURCES.items()},
                    "pairs": [["a", "a"], ["b", "b"], ["a", "b"], ["b", "a"]],
                    "scope": __doc__, "owner": "Khamir Desai",
                    "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        (OUT / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
        print("Prepared four paired checks; commit before --execute")
        return
    path = OUT / "protocol.json"
    p = json.loads(path.read_text())
    if subprocess.check_output(["git", "show", "HEAD:" + path.relative_to(ROOT).as_posix()], cwd=ROOT) != path.read_bytes():
        raise ValueError("Commit protocol before execution")
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != p["driver_sha256"] or (OUT / "results.json").exists():
        raise ValueError("Preserve frozen inputs and executions")
    for s in p["sources"].values():
        if fingerprint(ROOT / s["path"])["sha256"] != s["sha256"]:
            raise ValueError("Source changed")
    (OUT / "click").mkdir()
    shutil.copy2(ROOT / "evidence/native-authoring-v2-20261208/click/profile.json", OUT / "click/profile.json")
    settings = Settings(evidence_dir=OUT)
    rows = []
    for x, y in p["pairs"]:
        r = cross_task(ROOT / p["sources"][x]["path"], ROOT / p["sources"][y]["path"], settings,
                       ROOT / "work/native-variation-v1-20261209" / (x + "-" + y))
        rows.append({"source_variant": x, "target_variant": y, **asdict(r), "divergent": r.divergent})
        (OUT / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    diagonal = [r for r in rows if r["source_variant"] == r["target_variant"]]
    crossed = [r for r in rows if r["source_variant"] != r["target_variant"]]
    passed = all(r["status"] == "ok" and r["f2p_total"] > 0 and r["sec_total"] > 0 and not r["divergent"] for r in diagonal)
    passed = passed and any(r["status"] == "ok" and r["divergent"] for r in crossed)
    summary = {"status": "pass" if passed else "fail", "scope": p["scope"], "diagonal_controls": diagonal,
               "crossed_observations": crossed, "limitations": "Only this pair of T01 variants; not a broad task-diversity score."}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    main(parser.parse_args().execute)
