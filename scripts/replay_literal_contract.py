"""Check T07-R04 on the unchanged v7 package with a supplemental binding to two pre-existing tests."""

import json, hashlib
from pathlib import Path
from scripts.verify_submission import fingerprint
from scripts.requirement_ablation import execute, evaluate
from scripts.matched_local import BASE, TASKS


def main():
    old = Path("evidence/gap-calibration-v2-20261208")
    tid = "t07a-click"
    meta = next(
        t
        for t in json.loads((old / "protocol.json").read_text())["tasks"]
        if t["task_id"] == tid
    )
    package = Path(meta["parent_package"])
    assert (
        fingerprint(package)["sha256"] == meta["parent_sha256"] == TASKS[tid]["sha256"]
    )
    clause = next(
        r
        for r in json.loads(
            Path("evidence/requirements-20261205/summary.json").read_text()
        )["rows"]
        if r["requirement_id"] == "T07-R04"
    )
    bindings = [
        "gauntlet_sec/test_gauntlet_sec_t07.py::test_"
        + kind
        + "_braces_are_literal_arguments"
        for kind in ["empty", "nested"]
    ]
    clause["tests"] += bindings
    rows = []
    for name in ["oracle", "reference-b", meta["fault"]]:
        item = dict(id=name, image=BASE[tid])
        if name != "oracle":
            item["source_sha256"] = hashlib.sha256(
                (old / "mutants" / tid / (name + ".py")).read_bytes()
            ).hexdigest()
            assert (
                item["source_sha256"]
                == meta[
                    "reference_b_sha256" if name == "reference-b" else "fault_sha256"
                ]
            )
        row = execute((tid, item, package, meta["contract_file"], old, [clause]))
        if name != meta["fault"]:
            row.update(
                evaluate(
                    row["verifier_results"], row["verifier_returncode"], [clause], True
                )
            )
        rows.append(row)
    assert [x["status"] for x in rows] == [
        "control_pass",
        "control_pass",
        "assertion_rejection",
    ]
    assert rows[2]["plausible"] and set(
        rows[2]["requirement_assertions"]["T07-R04"]
    ) == set(bindings)
    print(
        json.dumps(
            dict(
                scope="Post-hoc binding extension on unchanged v7. Historical 65/77 retained. One supplemental clause.",
                package_sha256=meta["parent_sha256"],
                clause=clause,
                rows=rows,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
