"""Compare actual browser exports with fresh Python builds, including executable bits."""
import hashlib
import json
import sys
import tarfile
import tempfile
from pathlib import Path

from live_runner.generator import build
from scripts.verify_submission import fingerprint


def check(folder):
    rows = []
    for seed, mode in [(17, "strict"), (0, "stable-set"), (999, "canonical"), (88, "canonical")]:
        name = f"gs-{mode}-{seed}"
        bundle = folder / f"{name}.tar.gz"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with tarfile.open(bundle, "r:gz") as tar:
                names = tar.getnames()
                if len(names) != len(set(names)) or not all(
                    item.isfile() and item.name.startswith(name + "/") and ".." not in Path(item.name).parts
                    for item in tar
                ):
                    raise ValueError("Unexpected archive layout")
                tar.extractall(root, filter="data")
            expected = build(root / "python", seed, mode, name)
            actual = fingerprint(root / name)
            if actual["sha256"] != expected["canonical_package_sha256"]:
                raise ValueError(f"Generator mismatch for {name}")
            rows.append({"id": name, "files": actual["file_count"], "fingerprint": actual["sha256"],
                         "archive_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest()})
    return {"scope": "Sampled browser/Python file and executable-bit parity only. No Harbor or model run.",
            "status": "pass", "packages": rows}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
