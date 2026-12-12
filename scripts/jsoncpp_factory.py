"""Generate offline Harbor 0.25 projection tasks from a checked JsonCpp 1.9.8 clone."""

from pathlib import Path
import argparse, json, subprocess, shutil, hashlib
from scripts.verify_submission import fingerprint
from live_runner.generator import archive

URL = "https://github.com/open-source-parsers/jsoncpp"
HEAD = "8519b8381f3c741ad1421f88237b1deda0b11412"
TREE = "b2b54358d63493c3ea3d3e3c32719e8172c7035a"
GCC = "gcc:14-bookworm@sha256:5e927c284bf55a7dc796262e311a0703344f62f41f5621eb56843111b1d37e15"
MODES = ("omit", "preserve")


def git(src, *args):
    return subprocess.check_output(["git", "-C", str(src), *args]).decode().strip()


def baseline(src):
    if not src.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", "1.9.8", URL, str(src)],
            check=True,
        )
    if (
        git(src, "rev-parse", "HEAD") != HEAD
        or git(src, "rev-parse", "HEAD^{tree}") != TREE
        or git(src, "status", "--porcelain")
        or git(src, "remote", "get-url", "origin").removesuffix(".git") != URL
    ):
        raise ValueError("Expected clean, pinned upstream clone")


def header(mode, limit, kind):
    if mode not in MODES or not 2 <= limit <= 8 or kind not in ("a", "b", "fault"):
        raise ValueError("Invalid configuration")
    guard = "" if kind == "fault" else f" || keys.size() > {limit}"
    keep = "true" if mode == "preserve" else "false"
    code = f"""#pragma once
#include <json/json.h>
#include <vector>
#include <stdexcept>
namespace Json {{
inline Value projectFields(const Value& input, const std::vector<String>& keys) {{
  if (!input.isObject(){guard}) throw std::invalid_argument("bad projection");
  Value out(arrayValue);
"""
    if kind == "b":
        code += f"""  const auto names = input.getMemberNames();
  for (auto it=keys.begin(); it!=keys.end(); ++it) {{
    bool found=false;
    for (const auto& name:names) {{
      if (*it==name) {{out.append(input[name]); found=true; break;}}
    }}
    if (!found && {keep}) out.append(Value());
  }}
"""
    else:
        code += f"""  for (const auto& key:keys) {{
    if (input.isMember(key)) out.append(input[key]);
    else if ({keep}) out.append(Value());
  }}
"""
    return code + "  return out;\n}\n}\n"


def cases(mode, n):
    # Expected results come from a Python data model, independent of either C++ algorithm.
    obj = {
        "a": 3,
        "b": True,
        "nested": {"rows": [0, 1]},
        "empty": None,
        "": False,
        "a.b": "literal",
        "space key": 4,
    }
    vectors = [
        [],
        ["b", "a"],
        ["a", "a"],
        ["nested"],
        ["empty"],
        ["missing"],
        ["missing", "b"],
        ["b", "missing"],
        [""],
        ["a.b"],
        ["space key"],
        ["b"] * n,
    ]
    rows = []
    for keys in vectors:
        expected = [obj.get(k) for k in keys if mode == "preserve" or k in obj]
        rows.append((obj, keys, expected, False))
    for v in [[], None, 1, False, "a"]:
        rows.append((v, ["a"], None, True))
    for keys in [["a"] * (n + 1), ["missing"] * (n + 1), ["a", "b"] * n]:
        rows.append((obj, keys, None, True))

    def lit(value):
        return json.dumps(json.dumps(value, separators=(",", ":")))

    return "\n".join(
        "  check(read(%s), {%s}, read(%s), %s);"
        % (lit(o), ",".join(map(json.dumps, k)), lit(e), str(err).lower())
        for o, k, e, err in rows
    )


def build(src, dest, mode, n):
    baseline(src)
    name = f"projection-{mode}-{n}"
    dest.mkdir(parents=True)

    def put(path, data):
        p = dest / path
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(data)
        if path.endswith(".sh"):
            p.chmod(0o755)

    put(
        "task.toml",
        f'''schema_version = "1.4"
[task]
name = "gauntlet/{name}"
description = "Ordered field projection for JsonCpp objects"
keywords = ["jsoncpp", "projection", "{mode}"]
[metadata]
base_commit = "{HEAD}"
repo_url = "{URL}"
repo_license = "MIT"
package_release = "jsoncpp-projection-v1"
[verifier]
timeout_sec = 150.0
environment_mode = "shared"
[agent]
user = "agent"
timeout_sec = 900.0
[environment]
network_mode = "no-network"
build_timeout_sec = 900.0
memory_mb = 2048
workdir = "/repo"
''',
    )
    put(
        "instruction.md",
        f"""# Project fields into an ordered array

A reporting client needs a row from a JsonCpp object. Add only `include/json/project.h` with inline C++17
`Json::Value Json::projectFields(const Json::Value& input, const std::vector<Json::String>& keys)`.
Return an array in request order. Preserve repeated keys, present nulls, value types and nested values.
Treat keys literally, including empty names, dots and spaces. {"Skip missing names." if mode == "omit" else "Include a JSON null for each missing name."}
An empty request returns an empty array. Throw std::invalid_argument for non-object input or more than
{n} requested keys, counting duplicates and missing keys before projection. Do not modify input, upstream
files or tests. Existing JsonCpp unit tests must pass.
""",
    )
    put(
        "environment/Dockerfile",
        f"""FROM {GCC}
RUN useradd -m agent
WORKDIR /repo
COPY upstream.pack /tmp/base.pack
RUN git init -q && git index-pack --stdin </tmp/base.pack && git update-ref HEAD {HEAD} && echo {HEAD} >.git/shallow && git reset --hard HEAD && test "$(git rev-parse HEAD)" = {HEAD} && test "$(git rev-parse 'HEAD^{{tree}}')" = {TREE} && test -z "$(git status --porcelain)" && chown -R agent:agent /repo
""",
    )
    with (dest / "environment/upstream.pack").open("wb") as f:
        subprocess.run(
            [
                "git",
                "-C",
                str(src),
                "pack-objects",
                "--stdout",
                "--revs",
                "--threads=1",
            ],
            input=(HEAD + "\n").encode(),
            stdout=f,
            check=True,
        )
    shutil.copy2(src / "LICENSE", dest / "environment/LICENSE")
    put(
        "solution/solve.sh",
        "#!/bin/bash\nset -eu\ncp /solution/project.h /repo/include/json/project.h\n",
    )
    put("solution/project.h", header(mode, n, "a"))
    put(
        "tests/projection.cpp",
        """#include <json/project.h>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
using namespace Json;
static Value read(const std::string& text) {
  Value result; std::istringstream in(text); in >> result; return result;
}
int main(){
  int index=0,feature=0,boundary=0;
  auto check=[&](Value input,std::vector<String> keys,Value want,bool reject){
    const auto before=input;
    bool ok=false;
    try {auto result=projectFields(input,keys); ok=!reject && result==want;}
    catch (const std::invalid_argument&) {ok=reject;}
    catch (...) {}
    if (ok && input==before) {if(index<12)++feature;else ++boundary;}
    ++index;
  };
"""
        + cases(mode, n)
        + """
  std::cout << feature << " " << boundary << std::endl;
}
""",
    )
    put(
        "tests/test.sh",
        """#!/bin/bash
set -euo pipefail
cd /repo
out=/logs/verifier
mkdir -p "$out"
echo 0 > "$out/reward.txt"
test "$(git -c safe.directory=/repo rev-parse HEAD)" = """
        + HEAD
        + """
git -c safe.directory=/repo diff --quiet HEAD --
g++ -std=c++17 -Iinclude -c src/lib_json/*.cpp
g++ -std=c++17 -Iinclude *.o src/test_lib_json/{jsontest,main,fuzz}.cpp -o /tmp/regress
runuser -u agent -- /tmp/regress > "$out/upstream.log" 2>&1
grep -q 'All 127 tests passed' "$out/upstream.log"
feature=0
boundary=0
compiled=false
if test -f include/json/project.h; then
  g++ -std=c++17 -Iinclude *.o /tests/projection.cpp -o /tmp/projection
  compiled=true
  read -r feature boundary < <(timeout 12 runuser -u agent -- /tmp/projection)
fi
reward=0
if [[ $feature == 12 && $boundary == 8 ]];then reward=1;fi
printf '{"compiled":%s,"feature":%s,"boundary":%s,"upstream":127,"reward":%s}\\n' "$compiled" "$feature" "$boundary" "$reward" > "$out/counts.json"
echo "$reward" > "$out/reward.txt"
""",
    )
    return fingerprint(dest)["sha256"]


def matrix(root, src, n=4):
    out = []
    for mode in MODES:
        pkg = root / f"projection-{mode}-{n}"
        digest = build(src, pkg, mode, n)
        bundle = archive(pkg, root / (pkg.name + ".tar.gz"))
        for role, kind, policy in [
            ("nop", "a", mode),
            ("reference-a", "a", mode),
            ("reference-b", "b", mode),
            ("over-limit", "fault", mode),
            ("opposite-policy", "a", MODES[1 - MODES.index(mode)]),
        ]:
            job = mode + "-" + role
            copy = root / job / pkg.name
            shutil.copytree(pkg, copy)
            (copy / "solution/project.h").write_text(header(policy, n, kind))
            path = root / "runs"
            subprocess.run(
                [
                    "harbor",
                    "run",
                    "-p",
                    str(copy),
                    "-a",
                    "nop" if role == "nop" else "oracle",
                    "-k",
                    "1",
                    "-n",
                    "1",
                    "-o",
                    str(path),
                    "--job-name",
                    job,
                    "-y",
                    "-q",
                ],
                check=True,
            )
            (trial,) = list((path / job).glob("*/result.json"))
            r = json.loads(trial.read_text())
            if r.get("exception_info"):
                raise RuntimeError(r["exception_info"]["exception_type"])
            proof = json.loads((trial.parent / "verifier/counts.json").read_text())
            record = dict(
                mode=mode,
                limit=n,
                control=role,
                package_sha256=digest,
                control_sha256=fingerprint(copy)["sha256"],
                bundle=bundle,
                trial_sha256=hashlib.sha256(trial.read_bytes()).hexdigest(),
                **proof,
            )
            print(job, proof, flush=True)
            assert proof["upstream"] == 127 and proof["reward"] == r["verifier_result"][
                "rewards"
            ]["reward"] == int(role.startswith("reference"))
            assert (proof["feature"], proof["boundary"], proof["compiled"]) == {
                "nop": (0, 0, False),
                "reference-a": (12, 8, True),
                "reference-b": (12, 8, True),
                "over-limit": (12, 5, True),
                "opposite-policy": (9, 8, True),
            }[role]
            out.append(record)
    (root / "controls.json").write_text(
        json.dumps(
            dict(
                version="jsoncpp-projection-v1",
                owner="Khamir Desai",
                baseline=HEAD,
                tree=TREE,
                controls=out,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--source", type=Path, default=Path("work/ladder/jsoncpp"))
    p.add_argument("--limit", type=int, choices=range(2, 9), default=4)
    p.add_argument("--mode", choices=MODES)
    a = p.parse_args()
    if a.mode:
        build(a.source, a.destination, a.mode, a.limit)
    else:
        matrix(a.destination, a.source, a.limit)
