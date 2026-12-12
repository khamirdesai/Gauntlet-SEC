"""Matched local, single-turn code generation. Run at repo root with python -m scripts.matched_local."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, sys, subprocess, urllib.request, time, re, uuid
from scripts.verify_submission import fingerprint
from scripts.requirement_ablation import docker

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/matched-local-v1-20261212"
WORK = ROOT / "work/ladder"
MODELS = {
    "1.5": "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    "3": "724fb256bec1ff062b2f65e4569e871ad2e95ab2a3989723d1769c54294730b7",
}
SEEDS = [131, 547, 971]
MANIFEST = json.loads(
    (ROOT / "submission/final_enhanced_task_manifest.json").read_text()
)
TASKS = {r["task_id"]: r for r in MANIFEST["tasks"] if r["task_id"] != "t05b-click"}
BASE = {
    x["task_id"]: x["image_id"]
    for x in json.loads(
        (
            ROOT / "evidence/final-witness-replay-20261206/baseline-identities.json"
        ).read_text()
    )
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def save(p, x):
    with p.open("x") as f:
        json.dump(x, f, indent=2, sort_keys=True)
        f.write("\n")


def prompt(t):
    p = ROOT / TASKS[t]["source_package"]
    assert fingerprint(p)["sha256"] == TASKS[t]["sha256"]
    spec = (p / "instruction.md").read_text()
    main = re.search(r"src/click/\w+\.py", spec)[0]
    extra = re.findall(r"(?:examples/[\w/]+|src/click/types)\.py", spec)
    paths = list(dict.fromkeys([main] + extra))
    msg = f'Implement the following feature for Click. Return only Python code. Start the new file with a line "# FILE {main}" followed by its complete source. No Markdown. '
    for other in paths[1:]:
        msg += f'For integration use a line "# FILE {other}" followed by code to APPEND at the end of that existing file. '
        if other.startswith("examples/"):
            msg += (
                "\nExisting "
                + other
                + ":\n"
                + docker(
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "--entrypoint",
                    "cat",
                    BASE[t],
                    "/repo/" + other,
                ).stdout
                + "\n"
            )
    return msg + "\nTask:\n" + spec, paths


def prepare():
    OUT.mkdir()
    tasks = {}
    for t in TASKS:
        msg, paths = prompt(t)
        tasks[t] = dict(
            prompt_sha256=digest(msg.encode()),
            paths=paths,
            package_sha256=TASKS[t]["sha256"],
            image=BASE[t],
        )
    save(
        OUT / "protocol.json",
        dict(
            owner="Khamir Desai",
            version=OUT.name,
            driver=digest(Path(__file__).read_bytes()),
            models=MODELS,
            seeds=SEEDS,
            tasks=tasks,
            planned=54,
            temperature=0.3,
            max_tokens=2048,
            scope="Qwen2.5-Coder Instruct Q4_K_M. Single-turn generation, same public instructions and limited append-only integration. No tests, solutions, previous attempts, identities or scores in prompts. Mechanical scoring independent of model label. No human blinding or guarantee against pretraining exposure. One task per family, T05b excluded. No resampling. Truncated or malformed answers remain in the scheduled denominator. Missing verifier reports are unscored. No agent tools or repair loops.",
        ),
    )


def verify(t, answer, paths):
    name = "gauntlet-blind-" + uuid.uuid4().hex[:12]
    try:
        docker(
            "run",
            "-d",
            "--name",
            name,
            "--network",
            "none",
            "--memory",
            "2g",
            "--cpus",
            "1",
            "--pids-limit",
            "192",
            "--entrypoint",
            "sleep",
            BASE[t],
            "infinity",
        )
        assert (
            docker(
                "exec", "-u", "agent", name, "git", "rev-parse", "HEAD"
            ).stdout.strip()
            == MANIFEST["baseline_commit"]
        )
        files = {paths[0]: []}
        current = paths[0]
        for line in answer.splitlines():
            if line.strip().startswith("```"):
                continue
            if line.startswith("# FILE "):
                current = line[7:].strip()
                if current in paths:
                    files.setdefault(current, [])
            elif current in paths:
                files[current].append(line)
        for path, lines in files.items():
            subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    "-u",
                    "agent",
                    name,
                    "sh",
                    "-c",
                    'cat >> "$1"',
                    "sh",
                    "/repo/" + path,
                ],
                input=("\n" + "\n".join(lines) + "\n").encode(),
                check=True,
            )
        docker(
            "cp",
            str(ROOT / TASKS[t]["source_package"] / "tests") + "/.",
            name + ":/tests",
        )
        ret = docker("exec", name, "bash", "/tests/test.sh", check=False, timeout=240)
        report = json.loads(
            docker("exec", name, "cat", "/logs/verifier/results.json").stdout
        )
        suites = report["suites"]
        if ret.returncode or not report["report_found"]:
            raise ValueError("unscored")
        for k in ["F2P", "SEC", "P2P"]:
            s = suites[k]
            assert (
                s["expected"]
                == TASKS[t]["counts"][k.lower()]
                == s["passed"] + len(s["not_passed"])
            )
        ok = all(
            suites[k]["expected"] == suites[k]["passed"] for k in ("F2P", "SEC", "P2P")
        )
        assert ok == (report["rewards"]["reward"] == 1)
        return dict(
            status="solved" if ok else "failed",
            suites={k: suites[k]["passed"] for k in ("F2P", "SEC", "P2P")},
            report_sha256=digest(json.dumps(report, sort_keys=True).encode()),
            collection_errors=len(report.get("collect_errors", [])),
        )
    finally:
        docker("rm", "-f", name, check=False)


def run(size):
    protocol = json.loads((OUT / "protocol.json").read_text())
    assert protocol["driver"] == digest(Path(__file__).read_bytes())
    weights = WORK / (size + ".gguf")
    with weights.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == MODELS[size]
    url = "http://127.0.0.1:18794"
    with (WORK / (size + ".log")).open("a") as log:
        proc = subprocess.Popen(
            [
                "llama-server",
                "-m",
                str(weights),
                "--host",
                "127.0.0.1",
                "--port",
                "18794",
                "-np",
                "3",
                "-c",
                "24576",
                "--alias",
                "local",
            ],
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(90):
                if proc.poll() is not None:
                    raise RuntimeError("server stopped")
                try:
                    if urllib.request.urlopen(url + "/health", timeout=2).status == 200:
                        break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError()

            def trial(t, msg, paths, seed):
                key = f"{t}-{size}-{seed}"
                dest = OUT / (key + ".json")
                if dest.exists():
                    return
                row = dict(task=t, size=size, seed=seed)
                raw = WORK / (key + ".txt")
                if not raw.exists():
                    payload = dict(
                        model="local",
                        messages=[dict(role="user", content=msg)],
                        temperature=protocol["temperature"],
                        max_tokens=protocol["max_tokens"],
                        seed=seed,
                    )
                    r = json.load(
                        urllib.request.urlopen(
                            urllib.request.Request(
                                url + "/v1/chat/completions",
                                json.dumps(payload).encode(),
                                {"Content-Type": "application/json"},
                            ),
                            timeout=480,
                        )
                    )
                    with raw.open("x") as f:
                        json.dump(r, f)
                r = json.loads(raw.read_text())
                choice = r["choices"][0]
                answer = choice["message"]["content"]
                row.update(
                    usage=r["usage"],
                    finish=choice["finish_reason"],
                    answer_sha256=digest(answer.encode()),
                )
                try:
                    row.update(verify(t, answer, paths))
                except Exception as exc:
                    row.update(status="unscored", error=type(exc).__name__)
                save(dest, row)
                print(key, row["status"], row.get("suites"), flush=True)

            with ThreadPoolExecutor(3) as pool:
                pending = []
                for t in TASKS:
                    msg, paths = prompt(t)
                    assert digest(msg.encode()) == protocol["tasks"][t]["prompt_sha256"]
                    pending.extend(pool.submit(trial, t, msg, paths, s) for s in SEEDS)
                for job in pending:
                    job.result()
        finally:
            proc.terminate()
            proc.wait(timeout=30)


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    else:
        run(sys.argv[1])
