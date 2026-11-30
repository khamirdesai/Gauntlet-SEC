"""Where the repository's tests run.

DockerEnvironment (default): an image `FROM gauntlet-base:pyX.Y` with the snapshot at /repo and its
dependencies installed. The build may use the network (to install dependencies); every test run uses
`--network none` in a fresh container as the unprivileged `agent` user.

LocalEnvironment (`--no-docker`): a virtualenv on this machine. No network isolation, so it is only a
fallback when Docker is unavailable, and the CLI says so.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from gauntlet.analyzer.errors import AnalyzerError
from gauntlet.analyzer.snapshot import Snapshot
from gauntlet.config import REPO_ROOT

HERE = Path(__file__).parent
PLUGIN = HERE / "gauntlet_pytest_report.py"
PROBE = HERE / "gauntlet_probe.py"
PYTEST_ARGS = ["-p", "no:cacheprovider", "-p", "gauntlet_pytest_report", "--continue-on-collection-errors",
               "--maxfail=1000000"]  # a repository's addopts -x / --maxfail must not truncate the baseline


@dataclass(frozen=True)
class EnvProbe:
    python_version: str
    distributions: list[str]
    modules: list[str]


@dataclass(frozen=True)
class RawRun:
    index: int
    exit_code: int
    report: dict | None  # parsed plugin output, None if the run never produced one
    log_tail: str
    duration_s: float


def _tail(text: str, lines: int = 40) -> str:
    return "\n".join(text.splitlines()[-lines:])


def _run(cmd: list[str] | str, *, timeout: float, cwd: Path | None = None, env: dict | None = None,
         shell: bool = False) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, env=env, shell=shell, capture_output=True, text=True,
                              timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise AnalyzerError(f"timed out after {timeout:.0f}s: {cmd}") from exc
    except FileNotFoundError as exc:
        raise AnalyzerError(f"command not found: {exc.filename}") from exc


def image_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_.-]+", "-", name.lower()).strip("-._")
    return slug or "repo"


PIP_GROUPS = "pip>=25.1"  # `pip install --group` (PEP 735 dependency groups) needs pip 25.1


def pip_prefix(install_cmd: str) -> str:
    """Upgrade pip first when the install command uses dependency groups (found on pallets/click, phase 8)."""
    return f'pip install -q "{PIP_GROUPS}" && ' if "--group" in install_cmd else ""


def docker_available() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


class DockerEnvironment:
    mode = "docker"

    def __init__(self, snapshot: Snapshot, python_version: str, install_cmd: str, test_cmd: str, work: Path,
                 build_timeout: float = 1800):
        self.snapshot = snapshot
        self.python_version = python_version
        self.install_cmd = install_cmd
        self.test_cmd = test_cmd
        self.work = work
        self.build_timeout = build_timeout
        self.base_image = f"gauntlet-base:py{python_version}"
        self.image = f"gauntlet-repo-{image_slug(snapshot.name)}:{snapshot.sha[:12]}"

    @property
    def description(self) -> str:
        return f"docker image {self.image} (--network none, user agent)"

    def _ensure_base_image(self) -> None:
        if _run(["docker", "image", "inspect", self.base_image], timeout=60).returncode == 0:
            return
        dockerfile = REPO_ROOT / "Dockerfile.base"
        if not dockerfile.is_file():
            raise AnalyzerError(f"base image {self.base_image} missing and {dockerfile} not found")
        proc = _run(["docker", "build", "-f", str(dockerfile), "--build-arg", f"PYTHON_VERSION={self.python_version}",
                     "-t", self.base_image, str(REPO_ROOT)], timeout=self.build_timeout)
        if proc.returncode != 0:
            raise AnalyzerError(f"building {self.base_image} failed:\n{_tail(proc.stdout + proc.stderr)}")

    def prepare(self) -> None:
        self._ensure_base_image()
        context = self.work / "docker-context"
        if context.exists():
            shutil.rmtree(context)
        shutil.copytree(self.snapshot.path, context / "repo", symlinks=True)
        shutil.copy2(PLUGIN, context / PLUGIN.name)
        shutil.copy2(PROBE, context / PROBE.name)
        lines = [f"FROM {self.base_image}",
                 "COPY --chown=agent:agent repo/ /repo/",
                 f"COPY {PLUGIN.name} {PROBE.name} /opt/gauntlet/"]
        if self.install_cmd:
            lines.append(f"RUN cd /repo && {pip_prefix(self.install_cmd)}{self.install_cmd}")
        (context / "Dockerfile").write_text("\n".join(lines) + "\n")
        proc = _run(["docker", "build", "-t", self.image, str(context)], timeout=self.build_timeout)
        if proc.returncode != 0:
            raise AnalyzerError(f"building {self.image} failed (install: {self.install_cmd or 'none'}):\n"
                                f"{_tail(proc.stdout + proc.stderr)}")

    def probe(self) -> EnvProbe:
        proc = _run(["docker", "run", "--rm", "--network", "none", self.image, "python",
                     f"/opt/gauntlet/{PROBE.name}"], timeout=120)
        if proc.returncode != 0:
            raise AnalyzerError(f"environment probe failed:\n{_tail(proc.stderr)}")
        return EnvProbe(**json.loads(proc.stdout.strip().splitlines()[-1]))

    def run_tests(self, index: int, timeout: float) -> RawRun:
        name = f"gauntlet-baseline-{uuid.uuid4().hex[:12]}"
        report_path = "/tmp/gauntlet-report.json"
        command = f"{self.test_cmd} {' '.join(PYTEST_ARGS)}"
        create = ["docker", "create", "--name", name, "--network", "none", "--user", "agent", "-w", "/repo",
                  "-e", f"GAUNTLET_REPORT={report_path}", "-e", f"GAUNTLET_BASELINE_RUN={index}",
                  "-e", "PYTHONPATH=/opt/gauntlet", self.image, "sh", "-c", command]
        proc = _run(create, timeout=120)
        if proc.returncode != 0:
            raise AnalyzerError(f"docker create failed:\n{_tail(proc.stderr)}")
        started = time.monotonic()
        try:
            try:
                run = subprocess.run(["docker", "start", "-a", name], capture_output=True, text=True,
                                     timeout=timeout, check=False)
                exit_code, log = run.returncode, run.stdout + run.stderr
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "kill", name], capture_output=True, check=False)
                exit_code, log = -1, f"test run exceeded {timeout:.0f}s and was killed"
            duration = time.monotonic() - started
            local = self.work / f"baseline-run-{index}.json"
            local.unlink(missing_ok=True)
            copied = _run(["docker", "cp", f"{name}:{report_path}", str(local)], timeout=60)
            report = json.loads(local.read_text()) if copied.returncode == 0 and local.is_file() else None
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)
        return RawRun(index=index, exit_code=exit_code, report=report, log_tail=_tail(log), duration_s=duration)


class LocalEnvironment:
    mode = "local"

    def __init__(self, snapshot: Snapshot, python_version: str, install_cmd: str, test_cmd: str, work: Path,
                 python: Path | None = None, build_timeout: float = 1800):
        """`python`: use this interpreter as-is (no venv, no install), for tests and pre-built environments."""
        self.snapshot = snapshot
        self.python_version = python_version
        self.install_cmd = install_cmd
        self.test_cmd = test_cmd
        self.work = work
        self.build_timeout = build_timeout
        self.python = python
        self.plugins = work / "plugins"
        self.image = None

    @property
    def description(self) -> str:
        return f"local interpreter {self.python} (NO network isolation)"

    def _env(self, **extra: str) -> dict:
        env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"}}
        if self.python is not None:
            env["PATH"] = f"{self.python.parent}{os.pathsep}{env.get('PATH', '')}"
        env.update(PYTHONDONTWRITEBYTECODE="1", **extra)
        return env

    def prepare(self) -> None:
        self.plugins.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PLUGIN, self.plugins / PLUGIN.name)
        shutil.copy2(PROBE, self.plugins / PROBE.name)
        if self.python is not None:
            return
        venv = self.work / "venv"
        if venv.exists():
            shutil.rmtree(venv)
        uv = shutil.which("uv")
        create = ([uv, "venv", "-q", "--seed", "--python", self.python_version, str(venv)] if uv
                  else [shutil.which(f"python{self.python_version}") or sys.executable, "-m", "venv", str(venv)])
        proc = _run(create, timeout=self.build_timeout)
        if proc.returncode != 0:
            raise AnalyzerError(f"creating the virtualenv failed:\n{_tail(proc.stdout + proc.stderr)}")
        self.python = venv / ("Scripts" if os.name == "nt" else "bin") / "python"
        steps = ["python -m pip install -q 'pytest>=8'"] + ([self.install_cmd] if self.install_cmd else [])
        for step in steps:  # the venv's bin/ is first on PATH, so `python` and `pip` are the venv's
            proc = _run(step, cwd=self.snapshot.path, env=self._env(), shell=True, timeout=self.build_timeout)
            if proc.returncode != 0:
                raise AnalyzerError(f"install step failed: {step}\n{_tail(proc.stdout + proc.stderr)}")

    def probe(self) -> EnvProbe:
        proc = _run([str(self.python), str(self.plugins / PROBE.name)], timeout=120, env=self._env())
        if proc.returncode != 0:
            raise AnalyzerError(f"environment probe failed:\n{_tail(proc.stderr)}")
        return EnvProbe(**json.loads(proc.stdout.strip().splitlines()[-1]))

    def run_tests(self, index: int, timeout: float) -> RawRun:
        report_path = self.work / f"baseline-run-{index}.json"
        report_path.unlink(missing_ok=True)
        args = self.test_cmd.split()
        if args[0] == "python":
            args[0] = str(self.python)
        env = self._env(PYTHONPATH=str(self.plugins), GAUNTLET_REPORT=str(report_path),
                        GAUNTLET_BASELINE_RUN=str(index))
        started = time.monotonic()
        try:
            proc = subprocess.run(args + PYTEST_ARGS, cwd=self.snapshot.path, env=env, capture_output=True,
                                  text=True, timeout=timeout, check=False)
            exit_code, log = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired:
            exit_code, log = -1, f"test run exceeded {timeout:.0f}s and was killed"
        duration = time.monotonic() - started
        report = json.loads(report_path.read_text()) if report_path.is_file() else None
        return RawRun(index=index, exit_code=exit_code, report=report, log_tail=_tail(log), duration_s=duration)
