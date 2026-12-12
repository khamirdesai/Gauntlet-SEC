"""Public fixed-control service. No remote programs or free-form code."""

import json, shutil, sys, tempfile, threading, subprocess, xml.etree.ElementTree as ET
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from fixed import (
    policy,
    tests,
    reference_a,
    reference_b,
    reference_fault,
    SHA,
    BASELINE,
)

lock = threading.BoundedSemaphore(2)


def run(seed, mode):
    p = policy(seed, mode)
    sources, f, s = tests(p)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(Path(__file__).parent / "click", root / "click")
        for name, source in sources.items():
            (root / Path(name).name).write_text(source)
        rows = {}
        for label, impl in [
            ("A", reference_a),
            ("B", reference_b),
            ("fault", reference_fault),
        ]:
            (root / "click/generated_int_list.py").write_text(impl(p))
            result = subprocess.run(
                [sys.executable, "-B", "-m", "pytest", "-q", "--junitxml=proof.xml"],
                cwd=root,
                timeout=15,
                capture_output=True,
                env={
                    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            )
            if result.returncode not in (0, 1):
                raise RuntimeError("pytest unavailable")
            cases = ET.parse(root / "proof.xml").findall(".//testcase")
            if sorted(c.get("name") for c in cases) != sorted(f + s) or any(
                c.find("error") is not None or c.find("skipped") is not None
                for c in cases
            ):
                raise RuntimeError("Missing checks")
            failed = [c.get("name") for c in cases if c.find("failure") is not None]
            rows[label] = dict(
                feature=len(set(f) - set(failed)),
                security=len(set(s) - set(failed)),
                failed=failed,
            )
        return dict(
            service="gauntlet-cpu-v1",
            baseline=BASELINE,
            generator=SHA,
            policy=p,
            feature=len(f),
            security=len(s),
            rows=rows,
            passed=not rows["A"]["failed"]
            and not rows["B"]["failed"]
            and rows["fault"]["feature"] == len(f)
            and rows["fault"]["security"] < len(s),
        )


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data):
        data = json.dumps(data).encode()
        self.send_response(status)
        for k, v in [
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(data))),
            ("Cache-Control", "no-store"),
            ("Access-Control-Allow-Origin", "*"),
        ]:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ("/", "/health"):
            return self.send(
                200, dict(service="gauntlet-cpu-v1", generator=SHA, baseline=BASELINE)
            )
        if url.path != "/check":
            return self.send(404, {})
        try:
            q = parse_qs(url.query, strict_parsing=True, max_num_fields=2)
            seed = int(q["seed"][0])
            mode = q["mode"][0]
            policy(seed, mode)
        except (KeyError, ValueError):
            return self.send(400, {"error": "Invalid seed or mode"})
        if not lock.acquire(False):
            return self.send(429, {"error": "Busy"})
        try:
            result = run(seed, mode)
        except Exception:
            return self.send(503, {"error": "Checks unavailable"})
        finally:
            lock.release()
        self.send(200, result)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 7860), Handler).serve_forever()
