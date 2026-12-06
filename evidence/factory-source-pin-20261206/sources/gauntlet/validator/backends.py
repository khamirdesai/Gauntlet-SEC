"""Execution backends for the validator.

GoldenBackend runs the kit's golden example (module swap through $GAUNTLET_IMPL) on this machine.
DockerRepoBackend runs a task source against a real repository inside the repository's own Docker image
(built by the analyzer) with `--network none` as the unprivileged `agent` user, one fresh container per run.

Both return ImplementationRun objects whose results are in execution order, and save junit XML.
"""
from __future__ import annotations

import ast
import difflib
import hashlib
import json
import re
import shlex
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from gauntlet.analyzer.detect import is_test_path
from gauntlet.analyzer.environment import PLUGIN, docker_available
from gauntlet.analyzer.snapshot import take_snapshot
from gauntlet.cheaters.generic import generic_cheaters
from gauntlet.cheaters.security import load_security_cheaters
from gauntlet.config import Settings
from gauntlet.models import CoverageReport, ImplementationRun, RepoProfile, TestResult
from gauntlet.probes.base import CANARY_SOURCE, get_probe_module
from gauntlet.probes.harness import materialise
from gauntlet.templates.loader import load_catalogue
from gauntlet.validator.checks import COVERAGE_RC, check_leaks, coverage_report, source_lines
from gauntlet.validator.gates import LeakReport, StaticChecks
from gauntlet.validator.patching import PatchError, added_lines, apply_patch, changed_files, make_patch
from gauntlet.validator.task import TaskSource

RESULT_CODES = (0, 1)
CONTAINER_MEMORY = "2g"
VMEM_LIMIT_KB = 1_500_000  # ~1.4 GiB of address space per run, below CONTAINER_MEMORY
TEST_TIMEOUT_S = 15  # per test: a hang fails that test instead of stalling the run (D72)
SEC_DIR = "gauntlet_sec"
TWIN_DIR = "gauntlet_twin"
# A repository's addopts may stop or filter runs (-x, --maxfail, -k); later command-line values win. The marker
# expression (-m) is kept: repositories use it to deselect stress suites (click: 30,000 `stress` cases), hidden tests
# carry no markers, and a filter that dropped one would leave an expected test uncollected and fail the gates (D69).
RUN_CONTROL = "--maxfail=1000000 -k ''"
# The container starts as root, makes /repo exactly the prepared tree (keeping the installed *.egg-info), gives it
# to the unprivileged agent user, then drops privileges for the tests.
PREPARE_REPO = ("set -e; find /repo -mindepth 1 -maxdepth 1 ! -name '*.egg-info' -exec rm -rf {} +; "
                "cp -a /tmp/gauntlet-tree/. /repo/; chown -R agent:agent /repo /opt/gauntlet; ")
# A reference patch may not touch tests or anything that configures test or coverage runs.
PROTECTED_NAMES = {"conftest.py", "pytest.ini", "pytest.toml", ".pytest.toml", ".pytest.ini", "tox.ini", "setup.cfg",
                   ".coveragerc", "pyproject.toml", "noxfile.py",
                   "setup.py"}


def protected_touches(patch: str) -> list[str]:
    """Files a reference patch must not change: tests, conftest and test/coverage/packaging configuration."""
    return sorted(f for f in changed_files(patch) if is_test_path(Path(f)) or Path(f).name in PROTECTED_NAMES)


def _normalised_code(source: str) -> list[str]:
    """Source without docstrings, comments or formatting, one statement per line (for similarity)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source.splitlines()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return [line.strip() for line in ast.unparse(tree).splitlines() if line.strip()]


def contract_similarity(source_a: str, source_b: str) -> float:
    """0..1 similarity of two contract modules after normalisation (1.0 = same code)."""
    return difflib.SequenceMatcher(None, _normalised_code(source_a), _normalised_code(source_b)).ratio()


@dataclass(frozen=True)
class ImplSpec:
    name: str
    role: str  # base | reference_a | reference_b | cheater
    kind: str | None = None  # generic | security for cheaters
    flaw: str = ""
    source: str | None = None  # golden: implementation module; repo: contract module replacement (cheaters)
    revert: str | None = None  # repo: touchpoint mutant = reference A with this modified file restored to base


class ValidatorError(RuntimeError):
    """The task cannot be validated at all (missing inputs, environment failure)."""


class InfrastructureError(ValidatorError):
    """Docker itself failed (not running, create/cp failed): nothing about the task is known, so the result must
    never be cached or counted (review finding code-2)."""


def _results(report: dict, classify) -> list[TestResult]:
    out = []
    messages = report.get("messages", {})
    for nodeid, outcome in report.get("tests", {}).items():
        suite = classify(nodeid)
        if suite is not None:
            message = messages.get(nodeid, "") if outcome in ("failed", "error") else ""
            out.append(TestResult(nodeid=nodeid, suite=suite, outcome=outcome, message=message))
    return out


def _tail(text: str, n: int = 25) -> str:
    return "\n".join(text.splitlines()[-n:])


# --------------------------------------------------------------------------------------------
# Golden example (module swap)
# --------------------------------------------------------------------------------------------


class GoldenBackend:
    """examples/golden_t4_archive: base/, reference/, cheaters/cheaters.py, tests/, tests_twin/."""

    SUITE_BY_FILE = {"test_feature": "F2P", "test_security": "SEC", "test_regression": "P2P", "test_twin": "TWIN"}
    not_applicable = {"G5": "the golden example has no second reference", "G8": "the golden example has no "
                      "packaged instruction to check"}

    def __init__(self, golden: Path, work: Path, timeout: float = 300):
        self.golden, self.work, self.timeout = Path(golden), Path(work), timeout
        name = self.golden.name.replace("_", "-")
        self.task_id = name if name.startswith("golden") else "golden-" + name

    @staticmethod
    def detect(path: Path) -> bool:
        return all((Path(path) / p).exists() for p in ("base", "reference", "cheaters/cheaters.py", "tests",
                                                       "tests_twin"))

    def prepare(self) -> None:
        if self.work.exists():
            shutil.rmtree(self.work)  # no stale runs or junit files from an earlier validation
        self.work.mkdir(parents=True)

    def implementations(self) -> list[ImplSpec]:
        sys.path.insert(0, str(self.golden / "cheaters"))
        try:
            namespace: dict = {}
            exec(compile((self.golden / "cheaters" / "cheaters.py").read_text(), "cheaters.py", "exec"), namespace)
        finally:
            sys.path.pop(0)
        impls = [ImplSpec("base", "base", source=(self.golden / "base" / "archive_impl.py").read_text()),
                 ImplSpec("reference", "reference_a", source=(self.golden / "reference" / "archive_impl.py").read_text())]
        for name, source in namespace["CHEATERS"].items():
            kind = "security" if name.startswith("S") else "generic"
            impls.append(ImplSpec(name, "cheater", kind, name.split("_", 1)[1].replace("_", " "), source))
        return impls

    def classify(self, nodeid: str) -> str | None:
        stem = Path(nodeid.split("::", 1)[0]).stem
        return self.SUITE_BY_FILE.get(stem)

    def _pytest(self, impl_file: Path, target: str, run_dir: Path, tag: str, extra: list[str] | None = None,
                prefix: list[str] | None = None) -> tuple[int, dict | None, str]:
        report = run_dir / f"report-{tag}.json"
        env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTEST_ADDOPTS"}}
        env.update(GAUNTLET_IMPL=str(impl_file), GAUNTLET_REPORT=str(report), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONPATH=str(PLUGIN.parent))
        cmd = (prefix or [sys.executable, "-m", "pytest"]) + ["-q", "-p", "no:cacheprovider", "-p",
                                                             "gauntlet_pytest_report", "-o", "addopts=",
                                                             f"--junitxml={run_dir / f'junit-{tag}.xml'}", target]
        cmd += extra or []
        try:
            proc = subprocess.run(cmd, cwd=self.golden, env=env, capture_output=True, text=True, timeout=self.timeout)
            code, log = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired:
            return -1, None, "timed out"
        return code, (json.loads(report.read_text()) if report.is_file() else None), log

    def run(self, impl: ImplSpec, index: int = 1) -> ImplementationRun:
        run_dir = self.work / f"{impl.name}-{index}"
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True)
        impl_file = run_dir / "archive_impl.py"
        impl_file.write_text(impl.source or "")
        started, results, status, detail, errors = time.monotonic(), [], "ok", "", []
        for tag, target in (("tests", "tests"), ("twin", "tests_twin")):
            code, report, log = self._pytest(impl_file, target, run_dir, tag)
            if code not in RESULT_CODES or report is None:
                status, detail = "harness_error", f"{target}: pytest exit {code}\n{_tail(log)}"
                break
            results += _results(report, self.classify)
            errors += report.get("collect_errors", [])
        return ImplementationRun(implementation=impl.name, role=impl.role, status=status, results=results,
                                 duration_s=round(time.monotonic() - started, 2), cheater_kind=impl.kind,
                                 flaw=impl.flaw, collection_errors=errors, detail=detail)

    def expected(self, reference_run: ImplementationRun) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {"F2P": [], "SEC": [], "P2P": [], "TWIN": []}
        for r in reference_run.results:
            out[r.suite].append(r.nodeid)
        return out

    def includes_p2p(self, impl: ImplSpec) -> bool:
        return True

    def coverage(self, reference: ImplSpec) -> CoverageReport:
        run_dir = self.work / "coverage"
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True)
        impl_file = run_dir / "archive_impl.py"
        impl_file.write_text(reference.source or "")
        data = run_dir / ".coverage"
        prefix = [sys.executable, "-m", "coverage", "run", f"--data-file={data}", f"--include={impl_file}", "-m", "pytest"]
        self._pytest(impl_file, "tests/test_feature.py", run_dir, "cov", ["tests/test_security.py"], prefix=prefix)
        subprocess.run([sys.executable, "-m", "coverage", "json", f"--data-file={data}", "-o", str(run_dir / "cov.json")],
                       capture_output=True, text=True)
        cov = json.loads((run_dir / "cov.json").read_text()) if (run_dir / "cov.json").is_file() else {"files": {}}
        cov = {"files": {"archive_impl.py": v for v in cov.get("files", {}).values()}}
        base_dir, ref_dir = run_dir / "a", run_dir / "b"
        base_dir.mkdir(), ref_dir.mkdir()
        shutil.copy2(self.golden / "base" / "archive_impl.py", base_dir / "archive_impl.py")
        shutil.copy2(self.golden / "reference" / "archive_impl.py", ref_dir / "archive_impl.py")
        patch = make_patch(base_dir, ref_dir)
        return coverage_report(cov, added_lines(patch), {"archive_impl.py": reference.source or ""})

    def leaks(self) -> LeakReport | None:
        return None

    def static_checks(self) -> StaticChecks:
        return StaticChecks(mandatory_generic=())  # the kit's own generic cheaters (G1-G5) are used as given


# --------------------------------------------------------------------------------------------
# Real repositories in Docker
# --------------------------------------------------------------------------------------------


class DockerRepoBackend:
    not_applicable: dict[str, str] = {}

    def __init__(self, task: TaskSource, work: Path, settings: Settings | None = None, timeout: float = 600):
        self.task, self.spec = task, task.spec
        self.work, self.settings, self.timeout = Path(work), settings or Settings.from_env(), timeout
        self.task_id = self.spec.task_id
        self.profile: RepoProfile | None = None
        self.patch_a = task.patch("a") or ""
        self.patch_b = task.patch("b")
        self.template = load_catalogue(self.settings.templates_path).template(self.spec.template_id)
        self.probes = get_probe_module(self.spec.template_id)
        self.sec_files = self.probes.render(self.spec.bindings, self.spec.variant_id)
        self.generic_skipped: dict[str, str] = {}
        self.contract_coverage: tuple[int, int] | None = None
        self.b_similarity: float | None = None

    # ----- environment and trees
    def _load_profile(self) -> RepoProfile:
        from gauntlet.analyzer.core import analyze_repo

        name = self.task.repo_path.name
        path = self.settings.evidence_dir / name / "profile.json"
        if path.is_file():
            profile = RepoProfile.model_validate_json(path.read_text())
            image_ok = profile.env_image and subprocess.run(["docker", "image", "inspect", profile.env_image],
                                                            capture_output=True).returncode == 0
            # reuse only a profile of exactly this tree (same commit is not enough for sub-directories)
            if profile.tree == self.snapshot_tree and profile.env_mode == "docker" and image_ok:
                return profile
        analysis = analyze_repo(self.task.repo_path, self.spec.base_sha, settings=self.settings, docker=True,
                                progress=lambda msg: print(f"  analyze: {msg}", file=sys.stderr))
        return analysis.profile

    def prepare(self) -> None:
        if not docker_available():
            raise InfrastructureError("Docker is not available")
        for stale in ("runs", "trees"):  # no leftovers (junit, trees) from an earlier validation
            if (self.work / stale).exists():
                shutil.rmtree(self.work / stale)
        self.work.mkdir(parents=True, exist_ok=True)
        self.base = self.work / "base"
        self.snapshot_tree = take_snapshot(self.task.repo_path, self.spec.base_sha, self.base).tree
        clashes = [p for p in self.spec.f2p_tests if (self.base / p).exists()]
        clashes += [d for d in (SEC_DIR, TWIN_DIR) if (self.base / d).exists()]
        if clashes:
            raise ValidatorError(f"hidden test paths already exist in the repository: {clashes}")
        self.profile = self._load_profile()
        try:
            self.ref_a_tree = self._tree("reference_a", self.patch_a)
        except PatchError as exc:
            raise ValidatorError(f"reference A: {exc}") from exc
        contract = self.ref_a_tree / self.spec.contract_file
        if not contract.is_file():
            raise ValidatorError(f"reference A does not create the contract module {self.spec.contract_file}")
        self.contract_source = contract.read_text()
        if self.patch_b:
            try:
                tree_b = self._tree("reference_b-static", self.patch_b)
                self.ref_b_tree = tree_b
            except PatchError as exc:
                raise ValidatorError(f"reference B: {exc}") from exc
            contract_b = tree_b / self.spec.contract_file
            self.b_similarity = contract_similarity(self.contract_source, contract_b.read_text()) \
                if contract_b.is_file() else None

    def _tree(self, name: str, patch: str | None, contract_source: str | None = None,
              revert: str | None = None) -> Path:
        tree = self.work / "trees" / name
        if tree.exists():
            shutil.rmtree(tree)
        shutil.copytree(self.base, tree, symlinks=True)
        if patch:
            apply_patch(tree, patch)
        if contract_source is not None:
            apply_patch(tree, self.patch_a)
            (tree / self.spec.contract_file).write_text(contract_source)
        if revert is not None:
            apply_patch(tree, self.patch_a)
            shutil.copy2(self.base / revert, tree / revert)
        hidden = [(rel, text) for rel, text in self.task.f2p_sources().items()]
        hidden += [(f"{SEC_DIR}/{rel}", text) for rel, text in self.sec_files.items()]
        hidden += [(f"{TWIN_DIR}/{rel}", text) for rel, text in self.task.twin_sources().items()]
        root = tree.resolve()
        for rel, text in hidden:
            target = (tree / rel).resolve()
            if root not in target.parents:
                raise ValidatorError(f"hidden test path escapes the repository tree: {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        return tree

    def implementations(self) -> list[ImplSpec]:
        impls = [ImplSpec("base", "base"), ImplSpec("reference_a", "reference_a")]
        if self.patch_b:
            impls.append(ImplSpec("reference_b", "reference_b"))
        contract = self.template.contract
        functions = [s.name for s in contract.symbols if s.kind == "function"] if contract else []
        errors = [s.name for s in contract.symbols if s.kind == "exception"] if contract else []
        generic, skipped = generic_cheaters(self.contract_source, functions, error_classes=errors,
                                            test_sources=list(self.task.f2p_sources().values()))
        self.generic_skipped = skipped
        impls += [ImplSpec(c.id, "cheater", "generic", c.flaw, c.source) for c in generic]
        # Touchpoint mutants: the feature wiring outside the contract module must be caught by F2P too.
        for rel, change in sorted(changed_files(self.patch_a).items()):
            if change == "modified" and rel.endswith(".py") and rel != self.spec.contract_file \
                    and not is_test_path(Path(rel)):
                slug = re.sub(r"[^a-z0-9]+", "_", rel.lower()).strip("_")
                slug += "_" + hashlib.sha1(rel.encode()).hexdigest()[:6]  # unique even if two paths slug alike
                impls.append(ImplSpec(f"gen_revert_{slug}", "cheater", "generic",
                                      f"reference A without its change to {rel}", revert=rel))
        for cid, cheater in load_security_cheaters(self.spec.template_id).items():
            impls.append(ImplSpec(cid, "cheater", "security", cheater.flaw,
                                  materialise(cheater.source, self.spec.variant_id)))
        return impls

    def classify(self, nodeid: str) -> str | None:
        path = nodeid.split("::", 1)[0]
        if path in self.spec.f2p_tests:
            return "F2P"
        if path.startswith(SEC_DIR + "/"):
            return "SEC"
        if path.startswith(TWIN_DIR + "/"):
            return "TWIN"
        if nodeid in self._p2p:
            return "P2P"
        return None

    @property
    def _p2p(self) -> set[str]:
        return set(self.profile.p2p_tests) if self.profile else set()

    def includes_p2p(self, impl: ImplSpec) -> bool:
        return impl.role != "cheater"  # D13: G3/G4 depend only on F2P and SEC

    def _hidden_targets(self) -> list[str]:
        """Every hidden file named explicitly, so a repository's python_files pattern cannot skip one."""
        return (list(self.spec.f2p_tests) + [f"{SEC_DIR}/{rel}" for rel in self.sec_files if rel.startswith("test_")]
                + [f"{TWIN_DIR}/{rel}" for rel in self.spec.twin_tests])

    def _docker_run(self, tree: Path, command: str, outputs: dict[str, Path]) -> tuple[int, str, dict[str, bool]]:
        name = f"gauntlet-validate-{uuid.uuid4().hex[:12]}"
        # A virtual-memory cap below the container limit turns a runaway allocation (e.g. a cheater with its checks
        # removed) into a MemoryError inside one test instead of an OOM kill of the whole run (exit 137) (D56).
        command = f"ulimit -v {VMEM_LIMIT_KB} 2>/dev/null; {command}"
        script = PREPARE_REPO + "exec setpriv --reuid=agent --regid=agent --init-groups sh -c " + shlex.quote(command)
        create = ["docker", "create", "--name", name, "--network", "none", "--user", "root", "-w", "/repo",
                  "--memory", CONTAINER_MEMORY, "--pids-limit", "512",
                  "-e", "GAUNTLET_REPORT=/tmp/gauntlet-report.json", "-e", "PYTHONPATH=/opt/gauntlet",
                  "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONHASHSEED=0", "-e", "HOME=/home/agent",
                  "-e", f"GAUNTLET_TEST_TIMEOUT={TEST_TIMEOUT_S}",
                  self.profile.env_image, "sh", "-c", script]
        proc = subprocess.run(create, capture_output=True, text=True)
        if proc.returncode != 0:
            raise InfrastructureError(f"docker create failed: {proc.stderr.strip()}")
        copied: dict[str, bool] = {}
        try:
            support = tree.parent / f"{tree.name}-support"
            support.mkdir(exist_ok=True)
            shutil.copy2(PLUGIN, support / PLUGIN.name)
            shutil.copy2(CANARY_SOURCE, support / "gauntlet_canary.py")
            (support / "gauntlet.coveragerc").write_text(COVERAGE_RC)
            for src, dst in ((f"{tree}/.", f"{name}:/tmp/gauntlet-tree"), (f"{support}/.", f"{name}:/opt/gauntlet")):
                cp = subprocess.run(["docker", "cp", src, dst], capture_output=True, text=True)
                if cp.returncode != 0:
                    raise InfrastructureError(f"docker cp failed: {cp.stderr.strip()}")
            try:
                run = subprocess.run(["docker", "start", "-a", name], capture_output=True, text=True,
                                     timeout=self.timeout)
                code, log = run.returncode, run.stdout + run.stderr
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "kill", name], capture_output=True)
                code, log = -1, f"timed out after {self.timeout:.0f}s"
            for container_path, local in outputs.items():
                local.unlink(missing_ok=True)
                cp = subprocess.run(["docker", "cp", f"{name}:{container_path}", str(local)], capture_output=True)
                copied[container_path] = cp.returncode == 0 and local.is_file()
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return code, log, copied

    def _deleted_files(self, impl: ImplSpec) -> list[str]:
        patch = self.patch_a if impl.role in ("reference_a", "cheater") else (self.patch_b or "")
        return [p for p, change in changed_files(patch).items() if change == "deleted"] if impl.role != "base" else []

    def run(self, impl: ImplSpec, index: int = 1) -> ImplementationRun:
        if impl.role == "base":
            tree = self._tree(f"base-{index}", None)
        elif impl.role == "reference_a":
            tree = self._tree(f"reference_a-{index}", self.patch_a)
        elif impl.role == "reference_b":
            tree = self._tree(f"reference_b-{index}", self.patch_b)
        elif impl.revert is not None:
            tree = self._tree(f"{impl.name}-{index}", None, revert=impl.revert)
        else:
            tree = self._tree(f"{impl.name}-{index}", None, contract_source=impl.source)
        targets = (sorted({n.split("::", 1)[0] for n in self._p2p}) if self.includes_p2p(impl) else [])
        targets += self._hidden_targets()
        command = ("python -m pytest -q -p no:cacheprovider -p gauntlet_pytest_report -p no:randomly "
                   f"{RUN_CONTROL} --continue-on-collection-errors --junitxml=/tmp/junit.xml "
                   + " ".join(shlex.quote(t) for t in targets))
        out_dir = self.work / "runs" / f"{impl.name}-{index}"
        out_dir.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        outputs = {"/tmp/gauntlet-report.json": out_dir / "report.json", "/tmp/junit.xml": out_dir / "junit.xml"}
        code, log, copied = self._docker_run(tree, command, outputs)
        if code == 137:  # killed by the system (memory pressure on the Docker VM): infrastructure, retry once
            code, log, copied = self._docker_run(tree, command, outputs)
            if code == 137:
                log += "\ncontainer killed twice (exit 137, out of memory?)"
        duration = round(time.monotonic() - started, 2)
        common = dict(implementation=impl.name, role=impl.role, duration_s=duration, cheater_kind=impl.kind,
                      flaw=impl.flaw)
        if code not in RESULT_CODES or not copied.get("/tmp/gauntlet-report.json"):
            return ImplementationRun(status="harness_error", detail=f"pytest exit {code}\n{_tail(log)}", **common)
        report = json.loads((out_dir / "report.json").read_text())
        errors = report.get("collect_errors", [])
        hidden_errors = [e for e in errors if self.classify(e.split(":", 1)[0].split("::", 1)[0] + "::x")
                         in ("F2P", "SEC", "TWIN")]
        status, detail = "ok", ""
        if hidden_errors and impl.role != "base":
            status, detail = "harness_error", "hidden test file failed to collect: " + hidden_errors[0][:300]
        return ImplementationRun(status=status, results=_results(report, self.classify), collection_errors=errors,
                                 detail=detail, **common)

    def expected(self, reference_run: ImplementationRun) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {"F2P": [], "SEC": [], "TWIN": []}
        for r in reference_run.results:
            if r.suite in out:
                out[r.suite].append(r.nodeid)
        out["P2P"] = sorted(self._p2p)
        return out

    def coverage(self, reference: ImplSpec) -> CoverageReport:
        added = added_lines(self.patch_a)
        files = sorted(source_lines(added))
        tree = self._tree("coverage", self.patch_a)
        include = ",".join(f"/repo/{f}" for f in files) or "/repo/__none__"
        hidden = list(self.spec.f2p_tests) + [f"{SEC_DIR}/{rel}" for rel in self.sec_files if rel.startswith("test_")]
        targets = " ".join(shlex.quote(t) for t in hidden)
        rc = "--rcfile=/opt/gauntlet/gauntlet.coveragerc"
        command = (f"python -m coverage run {rc} --data-file=/tmp/cov.data --include='{include}' -m pytest -q "
                   f"-p no:cacheprovider -p no:randomly {RUN_CONTROL} {targets}; "
                   f"python -m coverage json {rc} --data-file=/tmp/cov.data -o /tmp/cov.json")
        out_dir = self.work / "runs" / "coverage"
        out_dir.mkdir(parents=True, exist_ok=True)
        _code, _log, copied = self._docker_run(tree, command, {"/tmp/cov.json": out_dir / "cov.json"})
        cov = json.loads((out_dir / "cov.json").read_text()) if copied.get("/tmp/cov.json") else {"files": {}}
        cov = {"files": {k.removeprefix("/repo/"): v for k, v in cov.get("files", {}).items()}}
        sources = {f: (tree / f).read_text() for f in files if (tree / f).is_file()}
        contract_only = coverage_report(cov, {self.spec.contract_file: added.get(self.spec.contract_file, [])}, sources)
        self.contract_coverage = (contract_only.covered_lines, contract_only.added_lines)
        return coverage_report(cov, added, sources)

    def leaks(self) -> LeakReport:
        hidden = list(self.task.f2p_sources().values()) + list(self.task.twin_sources().values())
        hidden += [text for rel, text in self.sec_files.items() if rel.startswith("test_")]
        names = [s.name for s in self.template.contract.symbols] if self.template.contract else []
        patches = [self.patch_a] + ([self.patch_b] if self.patch_b else [])
        reference_sources = {rel: (self.ref_a_tree / rel).read_text() for rel in source_lines(added_lines(self.patch_a))
                             if (self.ref_a_tree / rel).is_file()}
        tree_b = getattr(self, "ref_b_tree", None)
        if tree_b is not None and self.patch_b:  # B's own signatures and strings are API/prose, like A's
            reference_sources.update({f"reference_b:{rel}": (tree_b / rel).read_text()
                                      for rel in source_lines(added_lines(self.patch_b)) if (tree_b / rel).is_file()})
        return check_leaks(self.task.instruction, hidden, patches, self.base,
                           allow=names + list(self.spec.spec_literals),
                           requirements=self.probes.requirements(self.spec.variant_id),
                           reference_sources=reference_sources, contract_text=self._contract_text())

    def _contract_text(self) -> list[str]:
        """The template's contract (signatures and docs, base and this variant's overrides): stated API (D2)."""
        contract = self.template.contract
        if contract is None:
            return []
        symbols = list(contract.symbols) + list(contract.variant_overrides.get(self.spec.variant_id, []))
        return [f"{s.signature}\n{s.doc}" for s in symbols]

    def static_checks(self) -> StaticChecks:
        return StaticChecks(protected_a=protected_touches(self.patch_a),
                            protected_b=protected_touches(self.patch_b) if self.patch_b else [],
                            b_similarity=self.b_similarity, generic_skipped=self.generic_skipped,
                            contract_coverage=self.contract_coverage)
