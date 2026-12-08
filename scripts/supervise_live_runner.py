"""Supervise the fixed CPU API in an owner-hosted session; does not manage Docker or the HTTPS tunnel."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work/live-runner-v1"
STATE = WORK / "supervisor.json"


def now():
    return datetime.now(timezone.utc).isoformat()


def read_state():
    if not STATE.exists():
        return None
    state = json.loads(STATE.read_text())
    command = subprocess.run(["ps", "-p", str(state["supervisor_pid"]), "-o", "command="],
                             capture_output=True, text=True).stdout
    return state if "scripts/supervise_live_runner.py run" in command else None


def active_jobs():
    with urllib.request.urlopen("http://127.0.0.1:8781/v1/jobs", timeout=8) as response:
        return [job for job in json.load(response)["jobs"] if job["status"] in ("queued", "running")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "status", "stop"))
    args = parser.parse_args()
    state = read_state()
    if args.action == "status":
        print(json.dumps(state or {"status": "not_running"}, indent=2))
        return
    if args.action == "stop":
        if state:
            try:
                if active_jobs():
                    raise SystemExit("A job is active; finish it before stopping the runner.")
            except OSError:
                pass
            os.kill(state["supervisor_pid"], signal.SIGTERM)
        print("Stop requested. The separate HTTPS tunnel was not changed.")
        return
    if state:
        raise SystemExit("This checkout already has a live supervisor.")
    listener = subprocess.run(["lsof", "-t", "-iTCP:8781", "-sTCP:LISTEN"], capture_output=True)
    if listener.stdout:
        raise SystemExit("Port 8781 is already occupied. Stop the verified idle API before supervising it.")
    WORK.mkdir(exist_ok=True)
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    state = {"supervisor_pid": os.getpid(), "api_pid": None, "started_at_utc": now(),
             "restart_count": 0, "scope": "Owner-hosted session supervision only; not login or cloud hosting."}

    def save():
        temp = STATE.with_suffix(".tmp")
        temp.write_text(json.dumps(state, indent=2) + "\n")
        temp.replace(STATE)

    with (WORK / "supervised-api.log").open("ab") as log:
        try:
            while not stopping:
                # Refuse a competing listener on recovery, not just on initial startup.
                listener = subprocess.run(["lsof", "-t", "-iTCP:8781", "-sTCP:LISTEN"], capture_output=True)
                if listener.stdout:
                    raise SystemExit("Another listener appeared; refusing to replace it.")
                child = subprocess.Popen([str(ROOT / ".venv/bin/python"), "-m", "live_runner.server",
                                          "--port", "8781", "--max-hourly", "6", "--max-daily", "12"],
                                         cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                state.update(api_pid=child.pid, api_started_at_utc=now(), status="running")
                save()
                while child.poll() is None and not stopping:
                    time.sleep(.5)
                if stopping:
                    child.terminate()
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait()
                    break
                state.update(restart_count=state["restart_count"] + 1, status="recovering",
                             last_exit_code=child.returncode, last_exit_at_utc=now())
                save()
                for _ in range(min(60, 2 * state["restart_count"])):
                    if stopping:
                        break
                    time.sleep(.5)
        finally:
            state.update(status="stopped", stopped_at_utc=now())
            save()


if __name__ == "__main__":
    main()
