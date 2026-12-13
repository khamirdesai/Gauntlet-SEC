"""Single-family paired MLX pilot. One compiler-assisted retry, no hidden feedback."""

import hashlib, subprocess, sys, re, json, tarfile, io
from pathlib import Path

OUT = Path("evidence/projection-pilot-20261213")
PINS = {
    7: "019cc73c45c770444708a6dd8690c66243cc5c80",
    14: "29efdbab55a161237ab1e432a3abaf6c7ae2b477",
}


def tool(src, probe):
    script = "cd /tmp; mkdir json; cat >json/project.h; g++ -std=c++17 -I/tmp -I/repo/include -include json/project.h -x c++ -fsyntax-only /dev/null"
    if probe:
        script = (
            "cd /tmp; mkdir json; cat >json/project.h; cat >test.cpp <<'ENDTEST'\n"
            + probe
            + "\nENDTEST\ng++ -std=c++17 -I/tmp -I/repo/include test.cpp /repo/*.o -o check && timeout 5 ./check"
        )
    return subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--cpus",
            "1",
            "--memory",
            "768m",
            "--pids-limit",
            "64",
            "--cap-drop",
            "ALL",
            "--read-only",
            "--security-opt",
            "no-new-privileges",
            "--tmpfs",
            "/tmp:exec,size=64m",
            "-i",
            "gauntlet-projection-check:v1",
            "sh",
            "-ec",
            script,
        ],
        input=src,
        text=True,
        capture_output=True,
        timeout=35,
    )


def run(size):
    import mlx.core as mx
    from mlx_lm import load, generate
    from mlx_lm.sample_utils import make_sampler

    path = (
        Path.home()
        / f".cache/huggingface/hub/models--mlx-community--Qwen2.5-Coder-{size}B-Instruct-4bit/snapshots"
        / PINS[size]
    )
    model, tok = load(str(path))
    for mode in ("omit", "preserve"):
        name = f"projection-{mode}-4"
        with tarfile.open("docs/prototype/" + name + ".tar.gz") as t:
            spec = t.extractfile(name + "/instruction.md").read().decode()
            probe = t.extractfile(name + "/tests/projection.cpp").read().decode()
        for seed in (131, 547, 971):
            dest = OUT / f"{size}-{mode}-{seed}.json"
            if dest.exists():
                continue
            mx.random.seed(seed)
            chat = [
                dict(
                    role="user",
                    content=spec
                    + "\nUse <json/json.h>. Return the entire header only, inside one cpp code block.",
                )
            ]
            attempts = []
            for i in range(2):
                text = generate(
                    model,
                    tok,
                    prompt=tok.apply_chat_template(
                        chat, add_generation_prompt=True, tokenize=False
                    ),
                    max_tokens=900,
                    sampler=make_sampler(temp=0.35),
                    verbose=False,
                )
                match = re.search(r"```[^\n]*\n(.*?)```", text, re.S)
                src = match[1] if match else text
                result = tool(src, None)
                if result.returncode == 125:
                    raise RuntimeError(result.stderr[:300])
                attempts.append(
                    dict(
                        sha256=hashlib.sha256(src.encode()).hexdigest(),
                        compiler=result.returncode,
                    )
                )
                if not result.returncode:
                    break
                chat.extend(
                    [
                        dict(role="assistant", content=text),
                        dict(
                            role="user",
                            content="Fix compilation. Return complete header only.\n"
                            + result.stderr[:1200],
                        ),
                    ]
                )
            verdict = tool(src, probe)
            if verdict.returncode == 125:
                raise RuntimeError(verdict.stderr[:300])
            counts = verdict.stdout.strip()
            row = dict(
                model=size,
                pin=PINS[size],
                mode=mode,
                seed=seed,
                attempts=attempts,
                exit_code=verdict.returncode,
                checks=counts if re.fullmatch(r"\d+ \d+", counts) else None,
                passed=verdict.returncode == 0 and counts == "12 8",
            )
            dest.write_text(json.dumps(row, indent=2) + "\n")
            print(dest, counts, flush=True)


if __name__ == "__main__":
    run(int(sys.argv[1]))
