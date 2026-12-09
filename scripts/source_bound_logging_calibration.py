"""Experimental T05 calibration: reference-bound negative and public-path policy.

No authoring, historical admission or model benchmark result is rewritten. This
is a new, post-hoc validator revision with unchanged G1-G8 acceptance thresholds.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from gauntlet.analyzer.detect import is_excluded, is_test_path
from gauntlet.config import Settings
from gauntlet.validator.backends import DockerRepoBackend, ImplSpec
from gauntlet.validator.core import validate
from gauntlet.validator.patching import changed_files
from gauntlet.validator.task import TaskSource
from scripts.verify_submission import fingerprint

ROOT = Path(__file__).resolve().parents[1]
LABEL = "source-bound-logging-v2-20261209"
OUT = ROOT / "evidence" / LABEL
SOURCE = ROOT / "work/native-continuation-v1-20261209/generate/click/tasks/t05c-click"

FAULT = '''

# Deliberately unsafe diagnostic instrumentation: the public return, message and
# sink behavior is retained, but the original context is attached to LogRecord.
_original_audit_for_debug = audit
def audit(logger, action, *, sink=None, error=None, **fields):
    class RawContextFilter:
        def filter(self, record):
            record.raw_audit_context = {"action": action, "fields": fields,
                                        "error": str(error) if error is not None else None}
            return True
    debug_filter = RawContextFilter()
    logger.addFilter(debug_filter)
    try:
        return _original_audit_for_debug(logger, action, sink=sink, error=error, **fields)
    finally:
        logger.removeFilter(debug_filter)
'''


def public_modified_paths(base, patch):
    paths = []
    for rel, change in changed_files(patch).items():
        path = base / rel
        if (change == "modified" and not is_excluded(Path(rel)) and not is_test_path(Path(rel))
                and path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(base.resolve())):
            paths.append(rel)
    return sorted(paths)


class SourceBoundBackend(DockerRepoBackend):
    def includes_p2p(self, impl):
        return impl.name == "sec_source_bound_raw_record_context" or super().includes_p2p(impl)

    def implementations(self):
        impls = super().implementations()
        impls.append(ImplSpec("sec_source_bound_raw_record_context", "cheater", "security",
            "Reference A plus raw input context attached as LogRecord extra; no hidden literals or test-aware branches.",
            self.contract_source + FAULT))
        return impls

    def leaks(self):
        allowed = public_modified_paths(self.base, self.patch_a)
        original = self.spec.spec_literals
        self.spec.spec_literals = original + allowed
        try:
            result = super().leaks()
        finally:
            self.spec.spec_literals = original
        (self.settings.evidence_dir / "public-path-policy.json").write_text(json.dumps({
            "policy": "Only existing modified non-test production paths in the public baseline are exempted as literals. New/hidden paths and reference solution lines remain checked.",
            "allowed_paths": allowed}, indent=2) + "\n")
        return result


def prepare():
    OUT.mkdir(exist_ok=False)
    shutil.copytree(SOURCE, OUT / "source")
    protocol = {"owner": "Khamir Desai", "member": "Daksh Rathod", "version": LABEL,
        "previous_attempt": "evidence/source-bound-logging-v1-20261209/summary.json",
        "previous_attempt_limit": "All gates passed but the original backend omits P2P for cheaters; v1 correctly failed its stronger control criterion. V2 explicitly runs P2P for the new control.",
        "scope": __doc__, "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": fingerprint(SOURCE)["sha256"], "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "negative_control": "Original reference-A module plus raw LogRecord context instrumentation. Both native references, instructions and all tests remain unchanged.",
        "negative_control_sha256": hashlib.sha256(FAULT.encode()).hexdigest(),
        "acceptance": "All original applicable G1-G8 gates; five A reruns, independent B, all original negative controls and one additional source-bound control. New control must pass every F2P/P2P assertion and fail SEC.",
        "limitations": ["Post-hoc policy revision motivated by earlier rejection; not admission under the original validator.",
            "The new negative is project-authored from A, not an independent held-out attack.",
            "This one-task calibration does not establish broad generation reliability or solver performance."]}
    (OUT / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    (OUT / "driver_source.py").write_bytes(Path(__file__).read_bytes())
    print("Prepared source-bound calibration; commit before --execute")


def run():
    path = OUT / "protocol.json"; p = json.loads(path.read_text())
    if (subprocess.check_output(["git", "show", "HEAD:" + path.relative_to(ROOT).as_posix()], cwd=ROOT) != path.read_bytes()
            or hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != p["driver_sha256"]):
        raise ValueError("Commit frozen protocol and driver before execution")
    if (OUT / "summary.json").exists() or fingerprint(OUT / "source")["sha256"] != p["source_sha256"]:
        raise ValueError("Preserve source and prior executions")
    (OUT / "click").mkdir()
    shutil.copy2(ROOT / "evidence/native-continuation-v1-20261209/click/profile.json", OUT / "click/profile.json")
    settings = Settings(evidence_dir=OUT, reference_reruns=5, coverage_min=0.8)
    backend = SourceBoundBackend(TaskSource(OUT / "source"), ROOT / "work" / LABEL, settings)
    result = validate(backend, settings=settings, workers=2)
    row = next(r for r in result.matrix.runs if r.implementation == "sec_source_bound_raw_record_context")
    e = result.expected
    strict = (row.status == "ok" and all(row.outcome(n) == "passed" for n in e["F2P"] + e["P2P"])
              and any(row.outcome(n) == "failed" for n in e["SEC"]))
    summary = {"status": "pass" if result.ship and strict else "fail", "scope": p["scope"],
        "original_default_admission_unchanged": "T05c remains unadmitted under its original validator.",
        "all_gates_pass": result.ship, "source_bound_control_strict": strict,
        "source_sha256": p["source_sha256"], "counts": {k: len(v) for k, v in e.items()},
        "limitations": p["limitations"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("--execute", action="store_true")
    run() if parser.parse_args().execute else prepare()
