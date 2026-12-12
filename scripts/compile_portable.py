"""Compile reusable parts of the bounded Python generator for the static workbench."""
import base64
import gzip
import hashlib
import json
import tempfile
from pathlib import Path

from live_runner.generator import ROOT, MODES, build, policy

OUT = ROOT / "docs/prototype/data"
VERSION = "portable-v1"
DYNAMIC = {"task.toml", "tests/test.sh", "tests/gauntlet/manifest.json",
           "environment/Dockerfile", "solution/reference.patch", "instruction.md"}


def write(name, data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    packed = gzip.compress(raw, compresslevel=7, mtime=0)
    digest = hashlib.sha256(packed).hexdigest()
    filename = f"{VERSION}-{name}-{digest[:12]}.bin"
    (OUT / filename).write_bytes(packed)
    return {"file": filename, "sha256": digest}


def main():
    # Only bounds depend on the RNG seed. Keep seed identity in the assembled package.
    lookup = {}
    for seed in range(1000):
        p = policy(seed, "strict")
        key = tuple(p[k] for k in ("min_items", "max_items", "min_value", "max_value"))
        lookup.setdefault(key, []).append(seed)
    seeds = [None] * 1000
    common, variants, pool, modes = {}, {}, {}, {}
    for i, (bounds, group) in enumerate(lookup.items()):
        for seed in group:
            seeds[seed] = [i, *bounds]
        for mode in MODES:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "candidate"
                rep = group[0]
                task = f"gs-{mode}-{rep}"
                result = build(path, rep, mode, task)
                files = result["canonical_package_sha256"]
                assert files and result["counts"]["p2p"] == 2434
                changed = {}
                names = set()
                for f in sorted(path.rglob("*")):
                    if not f.is_file():
                        continue
                    name = f.relative_to(path).as_posix()
                    names.add(name)
                    executable = bool(f.stat().st_mode & 0o111)
                    if modes.setdefault(name, executable) != executable:
                        raise ValueError(name)
                    raw = f.read_bytes()
                    if name in DYNAMIC or name.startswith("tests/hidden/") or name == "tests/fail_to_pass.json":
                        text = raw.decode().replace(task, "@@TASK@@")
                        if name == "task.toml":
                            for rel in ("test.sh", "gauntlet/manifest.json"):
                                sha = hashlib.sha256((path / "tests" / rel).read_bytes()).hexdigest()
                                text = text.replace(sha, "@@" + rel + "@@")
                            text = text.replace(f"seed = {rep}\n", "seed = @@SEED@@\n")
                            assert text.count("@@SEED@@") == 2
                        elif name == "instruction.md":
                            text = text.replace(f"(seed {rep})", "(seed @@SEED@@)")
                        elif name == "solution/reference.patch":
                            text = text.replace(f"'seed': {rep},", "'seed': @@SEED@@,")
                        digest = hashlib.sha256(text.encode()).hexdigest()
                        pool[digest] = text
                        changed[name] = digest
                    elif common.setdefault(name, raw) != raw:
                        raise ValueError("Unexpected varying component " + name)
                assert names == set(modes)
                variants[f"{mode}/{i}"] = changed
    spec = {"version": VERSION, "seeds": seeds, "baseline": result["baseline_commit"],
            "parts": write("parts", {"variants": variants, "pool": pool}),
            "base": write("base", {"modes": modes, "common": {
                k: base64.b64encode(v).decode() for k, v in common.items()}})}
    (OUT / (VERSION + ".json")).write_text(json.dumps(spec, separators=(",", ":")) + "\n")
    print(len(variants), "policy combinations,", len(modes), "files per package")


if __name__ == "__main__":
    main()
