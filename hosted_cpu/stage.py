"""Stage only the fixed procedural functions and verified upstream Click source."""

import sys, shutil, json, hashlib
from pathlib import Path
from scripts.verify_submission import fingerprint, BASELINE


def stage(dest):
    dest.mkdir(parents=True)
    parent = next(
        t
        for t in json.loads(
            Path("submission/final_enhanced_task_manifest.json").read_text()
        )["tasks"]
        if t["task_id"] == "t02a-click"
    )
    package = Path(parent["source_package"])
    if fingerprint(package)["sha256"] != parent["sha256"]:
        raise ValueError("Wrong Click scaffold")
    src = package / "environment/repo"
    shutil.copytree(src / "src/click", dest / "click")
    shutil.copy2(src / "LICENSE.txt", dest / "LICENSE.txt")
    for name in ("server.py", "Dockerfile", "README.md"):
        shutil.copy2(Path("hosted_cpu") / name, dest / name)
    code = Path("live_runner/generator.py").read_text()
    (dest / "fixed.py").write_text(
        "import random\nBASELINE="
        + repr(BASELINE)
        + "\nSHA="
        + repr(hashlib.sha256(code.encode()).hexdigest())
        + "\n"
        + code[code.index("CONTRACT=") : code.index("def build(")]
    )


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
