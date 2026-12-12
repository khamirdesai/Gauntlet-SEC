"""Exercise each distinct policy in the bounded Click generator in an isolated Python process."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

from live_runner.generator import MODES, ROOT, policy, reference_a, reference_b, reference_fault, tests
from scripts.verify_submission import BASELINE


def check_source(text, suites):
    module = types.ModuleType("click.generated_int_list")
    exec(compile(text, "generated_int_list.py", "exec"), module.__dict__)
    sys.modules[module.__name__] = module
    checks = {}
    for path, source in suites.items():
        functions = {}
        exec(compile(source, path, "exec"), functions)
        failed = []
        count = 0
        for name, function in functions.items():
            if name.startswith("test_"):
                count += 1
                try:
                    function()
                except (AssertionError, pytest.fail.Exception):
                    failed.append(name)
        checks["SEC" if "security" in path else "F2P"] = {"total": count, "failures": failed}
    return checks


def main():
    import click
    if Path(click.__file__).resolve().parent != (ROOT / "repos/click/src/click").resolve():
        raise RuntimeError("Place the pinned Click source first on PYTHONPATH")
    def git(*args):
        return subprocess.check_output(["git", "-C", ROOT / "repos/click", *args]).decode().strip()
    if git("rev-parse", "HEAD") != BASELINE or git("status", "--porcelain", "--", "src/click"):
        raise RuntimeError("Click checkout differs from the baseline")
    grid = {}
    for mode in MODES:
        for seed in range(1000):
            p = policy(seed, mode)
            key = tuple((k, v) for k, v in p.items() if k != "seed")
            grid.setdefault(key, p)
    rows = []
    for p in grid.values():
        suites = tests(p)[0]
        obs = {name: check_source(fn(p), suites) for name, fn in
               (("a", reference_a), ("b", reference_b), ("fault", reference_fault))}
        rows.append({"policy": p, "observations": obs})
    def full_pass(obs):
        return all(obs[s]["total"] > 0 and not obs[s]["failures"] for s in ("SEC", "F2P"))
    summary = {"combinations": len(rows),
               "both_references_pass": sum(all(full_pass(r["observations"][k]) for k in ("a","b")) for r in rows),
               "feature_passing_fault_rejected": sum(not r["observations"]["fault"]["F2P"]["failures"] and
                  bool(r["observations"]["fault"]["SEC"]["failures"]) for r in rows)}
    print(json.dumps({"version": "policy-grid-v1-20261212", "baseline": BASELINE,
                      "generator_sha256": hashlib.sha256((ROOT / "live_runner/generator.py").read_bytes()).hexdigest(),
                      "scope": "One representative seed per distinct policy. Direct Python test functions on pinned Click. One known fault, no regressions, containers or model evaluations.",
                      "summary": summary, "rows": rows}, separators=(",", ":")))


if __name__ == "__main__":
    import pytest
    main()
