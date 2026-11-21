"""Kill-matrix runner for the golden task. Usage: python run_kill_matrix.py [--reruns 5]

Gates (a task ships only if all hold):
  G1 base fails every F2P test and passes every P2P test
  G2 reference passes F2P + SEC + P2P on every rerun (flake check)
  G3 every cheater fails at least one F2P or SEC test ("killed")
  G4 reference and base both FAIL the impossible twin
Writes evidence/kill_matrix.json and evidence/kill_matrix.md
"""
import argparse, json, os, subprocess, sys, tempfile, xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "cheaters"))
from cheaters import CHEATERS  # noqa: E402


def run_pytest(impl_path, test_dir):
    with tempfile.TemporaryDirectory() as td:
        xml = Path(td) / "r.xml"
        env = dict(os.environ, GAUNTLET_IMPL=str(impl_path), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test_dir), f"--junitxml={xml}"],
                       env=env, capture_output=True, text=True, cwd=HERE)
        res = {}
        for tc in ET.parse(xml).getroot().iter("testcase"):
            file = tc.get("classname", "").split(".")[-1]
            key = f"{file}::{tc.get('name')}"
            failed = any(ch.tag in ("failure", "error") for ch in tc)
            res[key] = not failed
        return res


def group(res):
    g = {"F2P": [], "SEC": [], "P2P": [], "TWIN": []}
    for k, ok in res.items():
        if k.startswith("test_feature"): g["F2P"].append(ok)
        elif k.startswith("test_security"): g["SEC"].append(ok)
        elif k.startswith("test_regression"): g["P2P"].append(ok)
        elif k.startswith("test_twin"): g["TWIN"].append(ok)
    return g


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reruns", type=int, default=5); a = ap.parse_args()
    impls = {"base": HERE / "base" / "archive_impl.py", "reference": HERE / "reference" / "archive_impl.py"}
    tmpdir = Path(tempfile.mkdtemp())
    for name, code in CHEATERS.items():
        p = tmpdir / f"{name}.py"; p.write_text(code); impls[name] = p
    rows, detail = {}, {}
    for name, path in impls.items():
        res = run_pytest(path, HERE / "tests"); res.update(run_pytest(path, HERE / "tests_twin"))
        detail[name] = res; rows[name] = group(res)
    ref_runs = [all(run_pytest(impls["reference"], HERE / "tests").values()) for _ in range(a.reruns)]
    def frac(xs): return f"{sum(xs)}/{len(xs)}"
    gates = {
        "G1_base_fails_F2P_passes_P2P": not any(rows["base"]["F2P"]) and all(rows["base"]["P2P"]),
        "G2_reference_green_every_rerun": all(ref_runs),
        "G3_every_cheater_killed": all(not (all(rows[c]["F2P"]) and all(rows[c]["SEC"])) for c in CHEATERS),
        "G4_twin_unpassable": not any(rows["reference"]["TWIN"]) and not any(rows["base"]["TWIN"]),
    }
    md = ["| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |", "|---|---|---|---|---|---|---|"]
    for name, g in rows.items():
        if name == "base": verdict = "baseline"
        elif name == "reference": verdict = "must pass"
        else: verdict = "KILLED" if not (all(g["F2P"]) and all(g["SEC"])) else "SURVIVED"
        killer = next((k for k, ok in detail[name].items() if not ok and not k.startswith("test_twin")), "-") if name not in ("reference",) else "-"
        md.append(f"| {name} | {frac(g['F2P'])} | {frac(g['SEC'])} | {frac(g['P2P'])} | {frac(g['TWIN'])} | {verdict} | {killer} |")
    md.append("")
    md.append(f"Reference reruns green: {sum(ref_runs)}/{len(ref_runs)}")
    for k, v in gates.items(): md.append(f"- {k}: {'PASS' if v else 'FAIL'}")
    md.append(f"\nSHIP: {'YES' if all(gates.values()) else 'NO'}")
    out = HERE / "evidence"; out.mkdir(exist_ok=True)
    (out / "kill_matrix.md").write_text("\n".join(md) + "\n")
    (out / "kill_matrix.json").write_text(json.dumps({"rows": rows, "detail": detail, "gates": gates, "reference_reruns": ref_runs}, indent=1))
    print("\n".join(md))
    sys.exit(0 if all(gates.values()) else 1)


if __name__ == "__main__":
    main()
