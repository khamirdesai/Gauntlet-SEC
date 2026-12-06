#!/usr/bin/env python3
"""Read-only audit of the selected submission and recorded evidence (no Docker/LLM calls)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tomllib

BASELINE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
REQUIRED = (
    "instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh",
    "solution/reference.patch", "tests/test.sh", "tests/fail_to_pass.json", "tests/pass_to_pass.json",
)
SCOPE = "Structural and hash audit of selected packages and recorded evidence; no fresh execution or model benchmark."


class AuditError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AuditError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative_path(root: Path, value: str, *, exists: bool = True) -> Path:
    """Keep published paths inside the checkout, without disclosing absolute host paths."""
    require(isinstance(value, str) and bool(value), "Expected a repository-relative path")
    part = Path(value)
    require(not part.is_absolute() and ".." not in part.parts, "Paths must be repository-relative without '..'")
    require(not any(p == "work" or p == ".git" or p.startswith(".env") for p in part.parts),
            "Private work, git and environment paths are not audit inputs")
    candidate = root / part
    resolved = candidate.resolve()
    require(resolved.is_relative_to(root), f"Path escapes checkout: {value}")
    require(not any(p == "work" or p == ".git" or p.startswith(".env") for p in resolved.relative_to(root).parts),
            f"Private path target refused: {value}")
    if exists:
        require(candidate.exists(), f"Missing path: {value}")
    return candidate


def load_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise AuditError(f"Missing or invalid JSON: {path.name}") from exc


def fingerprint(package: Path) -> dict:
    files = {}
    for path in sorted(package.rglob("*")):
        name = path.relative_to(package).as_posix()
        require(not any(p == ".git" or p.startswith(".env") for p in path.relative_to(package).parts),
                f"Sensitive/unexpected package path refused: {name}")
        require(not path.is_symlink(), f"Nested package symlink refused: {name}")
        if path.is_file():
            files[name] = {"sha256": digest(path), "executable": bool(path.stat().st_mode & 0o111)}
    encoded = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": hashlib.sha256(encoded).hexdigest(), "file_count": len(files), "files": files}


def check_rewards(proof: dict, expected: int, counts: dict, context: str) -> None:
    require(proof.get("report_found") is True, f"{context}: verifier report missing")
    rewards = proof.get("rewards", {})
    require(rewards.get("reward") == expected, f"{context}: expected reward {expected}")
    for key, value in {"p2p": 1, "func": expected, "sec": expected, "f2p": expected}.items():
        require(rewards.get(key) == value, f"{context}: inconsistent {key} reward")
    for suite, count_key in (("F2P", "f2p"), ("SEC", "sec"), ("P2P", "p2p")):
        result = proof.get("suites", {}).get(suite, {})
        count = counts.get(count_key)
        require(isinstance(count, int) and count > 0, f"{context}: missing positive {suite} count")
        require(result.get("expected") == count, f"{context}: {suite} count differs from task metadata")
        require(result.get("passed") == (count if expected or suite == "P2P" else 0),
                f"{context}: inconsistent {suite} passes")


def audit(root: Path, manifest_path: Path, *, against: Path | None = None) -> tuple[dict, dict]:
    root = root.resolve()
    manifest_path = relative_path(root, manifest_path.as_posix())
    manifest = load_json(manifest_path)
    require(manifest.get("submission_owner") == "Khamir Desai", "Unexpected submission owner")
    require(manifest.get("baseline_commit") == BASELINE, "Unexpected Click baseline commit")
    tasks = manifest.get("tasks", [])
    require(manifest.get("task_count") == len(tasks) == 9, "Current submission must select nine tasks")
    require(len({t.get("task_id") for t in tasks}) == 9, "Duplicate or missing task IDs")
    dataset = relative_path(root, manifest.get("dataset", ""))
    require({p.name for p in dataset.iterdir()} == {t["task_id"] for t in tasks},
            "Dataset entries differ from manifest")
    variation_json = relative_path(root, "evidence/variation/divergence.json")
    variation_md = relative_path(root, "evidence/variation/divergence.md")
    variation = load_json(variation_json)
    rows, hashes = [], {}
    evidence_hashes = {p.relative_to(root).as_posix(): digest(p) for p in (variation_json, variation_md)}
    for item in tasks:
        task_id = item["task_id"]
        require(re.fullmatch(r"t\d\d[a-z]-click(?:-v\d+)?", task_id) is not None, "Invalid task ID")
        selected = relative_path(root, item.get("path", ""))
        package = relative_path(root, item.get("package", ""))
        require(selected.parent == dataset and selected.name == task_id, f"{task_id}: wrong selection path")
        require(selected.resolve() == package.resolve(), f"{task_id}: selected package mapping differs")
        require(package.is_dir(), f"{task_id}: package is not a directory")
        for name in REQUIRED:
            require((package / name).is_file(), f"{task_id}: missing Harbor file {name}")
        config = tomllib.loads((package / "task.toml").read_text())
        metadata = config.get("metadata", {})
        g = metadata.get("gauntlet", {})
        source_id = g.get("source_task")
        require(config.get("task", {}).get("name") == f"gauntlet/{task_id}", f"{task_id}: wrong package name")
        require(metadata.get("base_commit") == g.get("upstream_sha") == BASELINE,
                f"{task_id}: baseline mismatch")
        require(metadata.get("repo_url") == "https://github.com/pallets/click" and
                metadata.get("starts_from_unmodified_commit") is True, f"{task_id}: wrong repository contract")
        require(bool(metadata.get("repo_license")) and bool(metadata.get("task_license")),
                f"{task_id}: missing license metadata")
        require(g.get("twin") is False and isinstance(source_id, str), f"{task_id}: not an ordinary task")
        require(config.get("environment", {}).get("network_mode") == "no-network",
                f"{task_id}: default environment must be offline")
        require(config.get("agent", {}).get("user") == "agent", f"{task_id}: agent must be unprivileged")
        counts = g.get("counts", {})
        for file, count_key in (("fail_to_pass.json", "f2p"), ("pass_to_pass.json", "p2p")):
            values = load_json(package / "tests" / file)
            expected_count = counts.get(count_key, 0) + (counts.get("sec", 0) if count_key == "f2p" else 0)
            require(isinstance(values, list) and len(values) == expected_count and
                    len(set(values)) == len(values), f"{task_id}: inconsistent {file}")
        checksums = g.get("checksums", {}).get("tests", {})
        require(bool(checksums), f"{task_id}: missing recorded test checksums")
        for name, expected_hash in checksums.items():
            # TOML test checksums are relative to tests/, never package root.
            test_file = relative_path((package / "tests").resolve(), name)
            require(test_file.is_file() and digest(test_file) == expected_hash,
                    f"{task_id}: recorded test checksum differs: {name}")
        validation_md = relative_path(root, item.get("validation", ""))
        proof_dir = validation_md.parent
        summary_path = relative_path(root, (proof_dir / "summary.json").relative_to(root).as_posix())
        summary = load_json(summary_path)
        evidence_hashes[summary_path.relative_to(root).as_posix()] = digest(summary_path)
        evidence_hashes[validation_md.relative_to(root).as_posix()] = digest(validation_md)
        revision = str(metadata.get("instruction_revision", "1"))
        if revision == "1":
            require(source_id == task_id, f"{task_id}: unexpected source identity")
            matches = [r for r in summary.get("records", []) if r.get("task_id") == task_id and r.get("twin") is False]
            require(len(matches) == 1 and matches[0].get("ok") is True,
                    f"{task_id}: canonical package proof absent or failed")
            record = matches[0]
            require(record.get("base_commit") == g.get("squashed_commit"), f"{task_id}: proof baseline differs")
            proof_paths = {kind: proof_dir / kind / task_id / "results.json" for kind in ("nop", "oracle")}
        else:
            require(summary.get("revision") == task_id and summary.get("baseline_commit") == BASELINE,
                    f"{task_id}: revision proof identity differs")
            require(summary.get("package") == item["package"], f"{task_id}: revision proof package differs")
            instruction_hash = digest(package / "instruction.md")
            require(metadata.get("instruction_sha256") == summary.get("instruction_sha256", {}).get("revision") == instruction_hash,
                    f"{task_id}: revision instruction checksum differs")
            parent = relative_path(root, summary.get("parent_package", ""))
            parent_hash = digest(parent / "instruction.md")
            require(metadata.get("parent_instruction_sha256") == summary.get("instruction_sha256", {}).get("parent") == parent_hash,
                    f"{task_id}: parent instruction checksum differs")
            require(metadata.get("revises_task") == f"gauntlet/{source_id}", f"{task_id}: parent identity differs")
            for tree in ("tests", "solution", "environment"):
                require(fingerprint(package / tree) == fingerprint(parent / tree),
                        f"{task_id}: revised {tree} differs from historical package")
            proof_paths = {kind: proof_dir / kind / "results.json" for kind in ("nop", "oracle")}
        for kind, expected in (("nop", 0), ("oracle", 1)):
            proof_paths[kind] = relative_path(root, proof_paths[kind].relative_to(root).as_posix())
            proof = load_json(proof_paths[kind])
            evidence_hashes[proof_paths[kind].relative_to(root).as_posix()] = digest(proof_paths[kind])
            require(proof.get("task_id") == source_id and proof.get("twin") is False,
                    f"{task_id}: {kind} proof identity differs")
            check_rewards(proof, expected, counts, f"{task_id}/{kind}")
            recorded = (record[kind] if revision == "1" else summary.get("validation", {}).get(kind, {}).get("reward"))
            require(recorded == proof["rewards"], f"{task_id}: {kind} summary differs from verifier JSON")
            if revision != "1":
                require(summary["validation"][kind].get("exception") is None,
                        f"{task_id}: revision proof contains harness exception")
        gates_path = relative_path(root, f"evidence/{source_id}/gates.json")
        gates = load_json(gates_path)
        evidence_hashes[gates_path.relative_to(root).as_posix()] = digest(gates_path)
        require({r.get("gate") for r in gates} == {f"G{i}" for i in range(1, 9)} and
                all(r.get("passed") is True for r in gates), f"{task_id}: gate proof missing or failed")
        require(g.get("template") in variation.get("library", {}), f"{task_id}: variation evidence absent")
        hashes[task_id] = fingerprint(package)
        rows.append({"task_id": task_id, "source_task": source_id, "instruction_revision": revision,
                     "path": item["path"], "package": item["package"], "baseline_commit": BASELINE,
                     "suite_counts": counts,
                     "nop_reward": 0.0, "oracle_reward": 1.0, "gates": gates_path.relative_to(root).as_posix(),
                     "validation": validation_md.relative_to(root).as_posix(),
                     "proof_json": {k: v.relative_to(root).as_posix() for k, v in proof_paths.items()},
                     "gate_scope": "Historical gates; revision changes prompt only" if revision != "1" else "Original package gates",
                     "sha256": hashes[task_id]["sha256"], "file_count": hashes[task_id]["file_count"]})
    fingerprints = {"schema_version": 1, "manifest_sha256": digest(manifest_path), "packages": hashes,
                    "evidence_sha256": evidence_hashes}
    if against is not None:
        previous = load_json(relative_path(root, against.as_posix()))
        require(previous == fingerprints, "Package or manifest fingerprint differs from supplied audit baseline")
    result = {"schema_version": 1, "status": "pass", "scope": SCOPE, "fresh_execution": False,
              "submission_owner": manifest["submission_owner"], "manifest": manifest_path.relative_to(root).as_posix(),
              "task_count": len(rows), "baseline_commit": BASELINE, "tasks": rows,
              "variation": {"report": variation_md.relative_to(root).as_posix(),
                            "json": variation_json.relative_to(root).as_posix(),
                            "scope": "Library divergence; no same-template Click task pairs"},
              "against_prior_fingerprints": against is not None}
    return result, fingerprints


def markdown(result: dict, root: Path, out: Path) -> str:
    def link(label: str, value: str) -> str:
        return f"[{label}]({Path(os.path.relpath(root / value, out)).as_posix()})"
    lines = ["# Submission evidence audit", "", result["scope"], "",
             f"Status: **PASS**. Owner: {result['submission_owner']}. Selected tasks: {result['task_count']}.", "",
             "Recorded nop/oracle evidence was checked against verifier JSON and package test counts. This command",
             "does not build images, rerun tests, validate current model access, or produce new benchmark observations.", "",
             "Package SHA256 values cover relative file paths, contents and executable bits; referenced proof files",
             "also receive SHA256 hashes. Supply `fingerprints.json` with `--against` to detect later drift. Hashes capture this audit's",
             "inputs; historical execution evidence is not retroactively bound to newly recorded whole-package hashes.", "",
             "| Package | Instruction revision | Nop | Oracle | Recorded proof | Gates | SHA256 |",
             "|---|---:|---:|---:|---|---|---|"]
    for row in result["tasks"]:
        lines.append(f"| {link(row['task_id'], row['package'])} | {row['instruction_revision']} | 0.0 | 1.0 | "
                     f"{link('nop JSON', row['proof_json']['nop'])}, {link('oracle JSON', row['proof_json']['oracle'])} | "
                     f"{link('G1–G8', row['gates'])} | `{row['sha256']}` |")
    lines += ["", "T09 revision 2 retains historical gates and unchanged tests/reference/environment; its recorded",
              "nop/oracle proof uses the revised prompt. It is one feature, not an additional tenth task.", "",
              "Variation: " + link("divergence report", result["variation"]["report"]) +
              ". This proves library variation; the Click dataset has one variant per template.", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("submission/task_manifest.json"))
    parser.add_argument("--out", type=Path, default=Path("evidence/submission-audit-20261205"))
    parser.add_argument("--against", type=Path, help="Previously reviewed fingerprints.json; fail on any drift")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        out = relative_path(root, args.out.as_posix(), exists=False)
        require(out != root and not out.is_symlink(), "Unsafe output directory")
        require(not out.exists(), "Audit output already exists; choose a new --out to preserve evidence")
        result, fingerprints = audit(root, args.manifest, against=args.against)
        out.mkdir(parents=True)
        (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
        (out / "fingerprints.json").write_text(json.dumps(fingerprints, indent=2) + "\n")
        (out / "README.md").write_text(markdown(result, root, out))
        print(f"PASS: {result['task_count']} selected packages; structural/hash audit only. {args.out}/README.md")
        return 0
    except (AuditError, OSError, ValueError, KeyError, TypeError) as exc:
        # Errors use logical paths and input names; never dump a package or exception traceback.
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
