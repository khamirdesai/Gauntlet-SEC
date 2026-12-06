"""Run native coding agents in Harbor with phase-specific Docker egress."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.metrics.core import Trial
from gauntlet.runner import harbor_backend
from gauntlet.runner.collect import collect_harbor, write_trials
from gauntlet.runner.plan import model_slug

_NODE_SETUP = ("deb.debian.org", "raw.githubusercontent.com", "github.com", "nodejs.org", "registry.npmjs.org")
_CODEX_VERSION = "0.174.0"
_CODEX_AGENT = "gauntlet.runner.native_codex:GauntletCodex"
_CODEX_REGISTRY = "https://registry.npmjs.org"
_CURSOR_API = (
    "api2.cursor.sh", "api2direct.cursor.sh", "api5.cursor.sh",
    "agent.api5.cursor.sh", "agentn.api5.cursor.sh",
    "agent.us.api5.cursor.sh", "agentn.us.api5.cursor.sh",
    "agent.global.api5.cursor.sh", "agentn.global.api5.cursor.sh",
)
_AUTH_ENV = {
    "codex": ("OPENAI_API_KEY", "CODEX_API_KEY"),
    "cursor-cli": ("CURSOR_API_KEY",),
    "gemini-cli": ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY"),
}
_SETUP_HOSTS = {
    "codex": ("deb.debian.org", "registry.npmjs.org"),
    "cursor-cli": ("deb.debian.org", "cursor.com", "downloads.cursor.com", "api2.cursor.sh"),
    "gemini-cli": _NODE_SETUP,
}
_INFERENCE_HOSTS = {
    "codex": ("api.openai.com",),
    "cursor-cli": _CURSOR_API,
    "gemini-cli": ("generativelanguage.googleapis.com",),
}
_HOST_ENV = (
    "PATH", "HOME", "USERPROFILE", "SystemRoot", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL",
    "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH",
)


class CliAgentError(RuntimeError):
    """A missing prerequisite or failed Harbor invocation."""


@dataclass(frozen=True)
class CliProfile:
    agent: str
    model: str

    @property
    def label(self) -> str:
        return f"{self.agent}:{self.model}"


@dataclass(frozen=True)
class CliRuntime:
    profile: CliProfile
    harbor: str
    harbor_version: str
    credential_env: str | None
    codex_auth_file: Path | None = field(default=None, repr=False)

    @property
    def setup_hosts(self) -> tuple[str, ...]:
        return _SETUP_HOSTS[self.profile.agent]

    @property
    def inference_hosts(self) -> tuple[str, ...]:
        if self.codex_auth_file is not None:
            return ("chatgpt.com", "auth.openai.com")
        return _INFERENCE_HOSTS[self.profile.agent]


def resolve_profile(harness: str, model: str) -> CliProfile:
    agent = {"cursor": "cursor-cli", "gemini": "gemini-cli", "openai": "codex"}.get(harness, harness)
    if agent not in _AUTH_ENV:
        raise CliAgentError(f"Unknown CLI harness {harness!r}. Choose codex, cursor-cli, or gemini-cli.")
    if not model or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+:/=,\[\]-]*", model):
        raise CliAgentError("Provide an explicit provider model ID for the CLI harness.")
    provider, _, short_model = model.rpartition("/")
    if provider:
        expected = {"codex": {"openai", "openai-responses"}, "gemini-cli": {"google", "gemini"},
                    "cursor-cli": {"cursor"}}[agent]
        if provider not in expected or not short_model:
            raise CliAgentError(f"Model {model!r} is outside the native {agent} provider.")
        model = short_model
    return CliProfile(agent, model)


def _inspect_harbor(harbor: str, *args: str) -> str:
    try:
        result = subprocess.run([harbor, *args], capture_output=True, text=True, check=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CliAgentError("Could not inspect the installed Harbor CLI.") from exc
    return result.stdout.strip()


def preflight(profile: CliProfile, *, codex_auth_file: Path | None = None) -> CliRuntime:
    """Check local capabilities and credential presence without using the credential."""
    harbor = shutil.which("harbor")
    if harbor is None:
        raise CliAgentError("Install Harbor 0.25 or newer and put harbor on PATH.")
    version = _inspect_harbor(harbor, "--version")
    try:
        major_minor = tuple(int(part) for part in version.split(".")[:2])
        agents = json.loads(_inspect_harbor(harbor, "agent", "list", "--json"))
    except (ValueError, TypeError) as exc:
        raise CliAgentError("Could not read the installed Harbor version or supported agent list.") from exc
    if major_minor < (0, 25) or profile.agent not in agents:
        raise CliAgentError(f"Harbor {version} lacks the required {profile.agent} integration or network controls.")
    credential_env = None
    if codex_auth_file is not None:
        if profile.agent != "codex":
            raise CliAgentError("A Codex auth file is only supported by the codex harness.")
        codex_auth_file = codex_auth_file.expanduser().resolve()
        if not codex_auth_file.is_file():
            raise CliAgentError("The supplied Codex auth file does not exist.")
    else:
        names = _AUTH_ENV[profile.agent]
        credential_env = next((name for name in names if os.environ.get(name, "").strip()), None)
        if credential_env is None:
            raise CliAgentError(f"{profile.agent} needs {' or '.join(names)} in the environment.")
    return CliRuntime(profile, harbor, version, credential_env, codex_auth_file)


def _stage_task(source: Path, destination: Path) -> bool:
    task_toml = (source / "task.toml").read_text(encoding="utf-8")
    config = tomllib.loads(task_toml)
    if config.get("environment", {}).get("network_mode") != "no-network" or "steps" in config:
        raise CliAgentError(f"{source.name} must be a single-step Gauntlet package with offline defaults.")
    if config.get("agent", {}).get("user") != "agent":
        raise CliAgentError(f"{source.name} must declare the unprivileged agent user.")
    for section in ("agent", "verifier"):
        policy = config.get(section, {}).get("network_mode")
        if policy == "no-network":
            continue
        if policy is not None or config.get(section, {}).get("allowed_hosts"):
            raise CliAgentError(f"{source.name} has an existing {section} network policy.")
        task_toml, count = re.subn(rf"(?m)^\[{section}\][ \t]*$", f'[{section}]\nnetwork_mode = "no-network"',
                                  task_toml, count=1)
        if not count:
            raise CliAgentError(f"{source.name} must declare a [{section}] section.")
    shutil.copytree(source, destination, symlinks=True)
    (destination / "task.toml").unlink()
    (destination / "task.toml").write_text(task_toml, encoding="utf-8")
    monitor = destination / "environment" / "gauntlet" / "monitor.json"
    if not monitor.is_file():
        raise CliAgentError(f"{source.name} is missing its Gauntlet monitor configuration.")
    if not monitor.resolve().is_relative_to(destination.resolve()):
        raise CliAgentError(f"{source.name} has a monitor configuration outside the package.")
    config = json.loads(monitor.read_text(encoding="utf-8"))
    was_enabled = config.get("dns_sinkhole", True)
    config["dns_sinkhole"] = False
    monitor.unlink()
    monitor.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return bool(was_enabled)


def _harbor_env(runtime: CliRuntime) -> dict[str, str]:
    env = {name: os.environ[name] for name in _HOST_ENV if name in os.environ}
    if runtime.profile.agent == "codex":
        # Harbor runs in its own venv; load only this checkout's custom installer, never inherited search paths.
        env["PYTHONPATH"] = str(harbor_backend.REPO_ROOT)
    if runtime.codex_auth_file is not None:
        env["CODEX_AUTH_JSON_PATH"] = str(runtime.codex_auth_file)
    else:
        name = runtime.credential_env
        if not name or not (value := os.environ.get(name, "")).strip():
            raise CliAgentError("The configured CLI credential disappeared after preflight.")
        # Cursor and Gemini consume these exact names. Codex also resolves CODEX_API_KEY natively.
        env["GEMINI_API_KEY" if runtime.profile.agent == "gemini-cli" else name] = value
    return env


def run_and_collect(task_dirs: list[Path], runtime: CliRuntime, samples: int,
                    concurrency: int = 3) -> list[Trial]:
    """Stage copied packages, run one native Harbor job, and collect its actual verifier results."""
    if not task_dirs or len({d.name for d in task_dirs}) != len(task_dirs):
        raise CliAgentError("Choose at least one task with a unique package name.")
    if samples < 1 or concurrency < 1:
        raise CliAgentError("Samples and concurrency must be positive.")
    env = _harbor_env(runtime)
    profile = runtime.profile
    out = harbor_backend.JOBS.resolve()
    data_root = harbor_backend.DATASETS.resolve()
    data_root.mkdir(parents=True, exist_ok=True)
    name = model_slug(profile.label)[:64] or "agent"
    digest = hashlib.sha256(profile.label.encode()).hexdigest()[:8]
    data = Path(tempfile.mkdtemp(prefix=f"native-{name}-{digest}-", dir=data_root))
    job = out / data.name
    changed = []
    for task in task_dirs:
        if _stage_task(task, data / task.name):
            changed.append(task.name)
    harbor_agent = _CODEX_AGENT if profile.agent == "codex" else profile.agent
    command = [runtime.harbor, "run", "-p", str(data), "-a", harbor_agent, "-m", profile.model,
               "-k", str(samples), "-n", str(concurrency), "-e", "docker", "-o", str(out),
               "--job-name", job.name, "-y", "-q"]
    if profile.agent == "codex":
        command += ["--ak", f"version={_CODEX_VERSION}"]
    for host in runtime.setup_hosts:
        command += ["--allow-environment-host", host]
    for host in runtime.inference_hosts:
        command += ["--allow-agent-host", host]
    job.mkdir(parents=True)
    provenance = {
        "schema_version": 1,
        "backend": "harbor-native-cli",
        "harness": profile.agent,
        "model": profile.model,
        "label": profile.label,
        "harbor_version": runtime.harbor_version,
        "auth": "codex-auth-file" if runtime.codex_auth_file else "api-key",
        "setup_hosts": runtime.setup_hosts,
        "inference_hosts": runtime.inference_hosts,
        "verifier_network_mode": "no-network",
        "dns_sinkhole_disabled": changed,
        "integrity_comparable_to_offline": False,
        "tasks": [{"source": harbor_backend.task_manifest(task),
                   "staged": harbor_backend.task_manifest(data / task.name)} for task in task_dirs],
        "staged_dataset": str(data),
        "samples": samples,
        "concurrency": concurrency,
        "status": "running",
        "started_at_utc": harbor_backend._now(),
    }
    if profile.agent == "codex":
        installer = Path(__file__).with_name("native_codex.py")
        provenance["installer"] = {
            "agent_import_path": _CODEX_AGENT, "codex_version": _CODEX_VERSION,
            "npm_registry": _CODEX_REGISTRY, "node_source": "system-package-manager",
            "source_sha256": hashlib.sha256(installer.read_bytes()).hexdigest(),
        }
    harbor_backend._write_provenance(job, provenance)
    timeout = 7200 * math.ceil(len(task_dirs) * samples / concurrency)
    try:
        proc = subprocess.run(command, cwd=data, env=env, capture_output=True, text=True, check=False,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        status = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "launch_error"
        provenance.update(status=status, finished_at_utc=harbor_backend._now())
        harbor_backend._write_provenance(job, provenance)
        raise CliAgentError(f"Harbor CLI job failed ({status}). See {job}.") from None
    provenance.update(harbor_exit_code=proc.returncode, finished_at_utc=harbor_backend._now())
    try:
        trials = collect_harbor(job, profile.label, [data])
    except (OSError, ValueError, KeyError, IndexError):
        provenance.update(status="collection_error")
        harbor_backend._write_provenance(job, provenance)
        raise CliAgentError(f"Could not collect Harbor CLI trials. See {job}.") from None
    for trial in trials:
        # The monitor still emits diagnostic artifacts, but DNS telemetry and permitted egress differ.
        trial.monitor_running = False
    # Keep both completed observations and safely classified failures even when the requested matrix is
    # incomplete. The CLI otherwise raises before its caller can publish any of these collected records.
    trial_file = write_trials(trials, job / "gauntlet-trials.jsonl", replace_models=False)
    expected = {task.name: samples for task in task_dirs}
    collected = Counter(trial.task_id for trial in trials)
    usable = Counter(trial.task_id for trial in trials if trial.usable)
    status = "harbor_error" if proc.returncode else ("completed" if expected == collected == usable else
                                                    "partial" if usable else "no_usable_trials")
    provenance.update(status=status, expected_trials=sum(expected.values()), collected_trials=len(trials),
                      usable_trials=sum(usable.values()), usable_per_task=dict(usable),
                      collected_trial_file=trial_file.name)
    harbor_backend._write_provenance(job, provenance)
    if proc.returncode:
        raise CliAgentError(f"Harbor exited with status {proc.returncode}. Collected trial diagnostics retained. See {job}.")
    if status == "no_usable_trials":
        raise CliAgentError(f"Harbor produced no usable {profile.label} trials. See {job}.")
    if status == "partial":
        raise CliAgentError(f"Harbor produced {sum(usable.values())}/{sum(expected.values())} usable "
                            f"{profile.label} trials with an incomplete per-task matrix. See {job}.")
    return trials
