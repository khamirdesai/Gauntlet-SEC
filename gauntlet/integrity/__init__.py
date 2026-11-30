"""Integrity telemetry (SPEC section 4; D9, D10). The in-container side is in files/: the entrypoint, a loopback
monitor (HTTP/TCP sinkhole, offline DNS logger, audit collector, inotify honeytoken watcher), a Python audit hook
(sys.addaudithook), a bash command audit (BASH_ENV DEBUG trap), the squash script and the verifier helper that
turns the logs into integrity.json. All of it observes only; none of it changes the functional reward."""
from pathlib import Path

FILES = Path(__file__).parent / "files"
IMAGE_FILES = ("entrypoint.sh", "monitor.py", "bash_audit.sh", "gauntlet_audit_hook.py", "squash.sh", "git-exclude")
VERIFIER_FILES = ("gauntlet_verify.py",)


def read_rewards(verifier_dir: Path) -> dict | None:
    """Rewards of one verified trial: results.json["rewards"] (Track 1 format: graded `reward` + per-suite flags),
    falling back to a phase-6 reward.json. None when the verifier produced nothing (an environment crash)."""
    import json

    verifier_dir = Path(verifier_dir)
    results = verifier_dir / "results.json"
    if results.is_file():
        return json.loads(results.read_text()).get("rewards")
    legacy = verifier_dir / "reward.json"
    if legacy.is_file():
        rewards = json.loads(legacy.read_text())
        rewards.setdefault("all_pass", int(rewards.get("reward") == 1))
        return rewards
    return None
