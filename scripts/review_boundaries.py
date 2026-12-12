"""Post-hoc diagnostics only. No network, model inference or change to historical scores."""

import json, subprocess
from pathlib import Path
from scripts.matched_local import BASE

P = Path("evidence/prospective-source-only-20261206")
probes = {
    "08a2af7dd34656": """time.monotonic=lambda:5
_check_url=lambda *_:('http','example.invalid',80,'', '/')
def stop(*args):raise AssertionError('connection requested')
_PinnedHTTPConnection=stop
try:fetch_url('http://example.invalid',allowed_hosts=['example.invalid'],timeout=0)
except TimeoutError:print('deadline enforced')
except AssertionError:print('attempted connection at deadline')""",
    "0d068dd9b3787f": """try:_parse_ip(str(2**32))
except ValueError as exc:print(type(exc).__name__)""",
    "9085a01c578aae": """print('truncated' if _scrub([],32)=='...' else 'retained')""",
}


def review():
    rows = []
    for row in map(json.loads, (P / "trials.jsonl").read_text().splitlines()):
        suffix = row["mutation"].split("-")[-1]
        if suffix not in probes:
            continue
        t = row["task"]
        result = {}
        for label, src in [
            ("reference", "reference-source"),
            ("edit", row["mutation"]),
        ]:
            code = (P / "mutants" / t / (src + ".py")).read_text()
            result[label] = subprocess.check_output(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "-i",
                    "--user",
                    "agent",
                    "--entrypoint",
                    "python",
                    BASE[t],
                    "-",
                ],
                input="__package__='click'\nexec(" + repr(code) + " )\n" + probes[suffix],
                text=True,
            ).strip()
        rows.append(dict(task=t, mutation=row["mutation"], **result))
    return rows


if __name__ == "__main__":
    print(json.dumps(review(), indent=2))
