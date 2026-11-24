"""Variation checker (D53): pair distinctness, the drop rule and the evidence files (task runs stubbed)."""
from pathlib import Path

import gauntlet.pipeline as pipeline
from gauntlet.config import Settings
from gauntlet.models import Anchor, TaskPlan
from gauntlet.validator import variation
from gauntlet.validator.variation import CrossRun


def cell(n):
    return {"status": "ok", "failed": ["p"] * n, "total": 5}


def matrix(**cells):
    m = {x: {y: cell(0) for y in "abc"} for x in "abc"}
    for key, n in cells.items():
        m[key[0]][key[1]] = cell(n)
    return m


def test_pairs_distinct_needs_one_direction_per_pair():
    assert variation.pairs_distinct(matrix(ab=1, ca=2, bc=1))  # b adds to a, a adds to c, ...
    assert not variation.pairs_distinct(matrix(ab=1, ac=1))  # b and c never differ


def outcome(tid, variant, tmp_path):
    src = tmp_path / f"{tid}{variant}"
    src.mkdir()
    (src / "task.json").write_text(f"{tid}{variant}")
    plan = TaskPlan(template_id=tid, variant_id=variant, anchor=Anchor(file="x.py", symbol="f"), touchpoint_level=0,
                    seed=1)
    return pipeline.TaskOutcome(task_id=f"{tid.lower()}{variant}-r", plan=plan, status="shipped", source_dir=src)


def test_pair_without_divergence_drops_the_later_task(tmp_path, monkeypatch):
    divergent = {("t03a-r", "t03b-r"): 2, ("t03b-r", "t03a-r"): 0, ("t03a-r", "t03c-r"): 0, ("t03c-r", "t03a-r"): 0}

    def fake(x, y, settings, work):
        n = divergent[(Path(x).name.lower() + "-r", Path(y).name.lower() + "-r")]
        return CrossRun("T03", Path(x).name, Path(y).name, "ok", n, 4, 0, 6)

    monkeypatch.setattr(variation, "cross_task", fake)
    outs = [outcome("T03", v, tmp_path) for v in "abc"] + [outcome("T05", "a", tmp_path)]
    runs, dropped = pipeline.check_variation(outs, Settings(work_dir=tmp_path / "w"), tmp_path / "vc", lambda m: None)
    assert [o.status for o in outs] == ["shipped", "shipped", "dropped", "shipped"]
    assert outs[2].gate == "variation" and dropped == [{"task_id": "t03c-r", "kept": "t03a-r", "reason": outs[2].reason}]
    assert len(runs) == 4  # a<->b, then a<->c; c dropped before being compared with b
    monkeypatch.setattr(variation, "cross_task", None)  # a second run must not call it again
    again, _ = pipeline.check_variation(outs[:2], Settings(work_dir=tmp_path / "w"), tmp_path / "vc", lambda m: None)
    assert len(again) == 2  # served from the cache


def test_interface_mismatch_counts_as_divergent():
    assert CrossRun("T09", "x", "y", "interface", 0, 0, 0, 0).divergent
    assert not CrossRun("T09", "x", "y", "harness_error", 0, 0, 0, 0).divergent
    assert not CrossRun("T09", "x", "y", "ok", 0, 3, 0, 4).divergent


def test_evidence_files(tmp_path):
    settings = Settings(evidence_dir=tmp_path)
    data = variation.record_tasks(variation.load_evidence(settings), "notes_web",
                                  [CrossRun("T03", "t03a", "t03b", "ok", 2, 4, 1, 6)], [])
    data["library"]["T03"] = matrix(ab=1, ba=1, ac=1, bc=1)
    path = variation.write_evidence(data, settings)
    md = path.with_suffix(".md").read_text()
    assert "| T03 | 1 | 1 | 1 | 1 | 0 | 0 | 0/0/0 | yes |" in md and "| T03 | t03a | t03b | ok | 2/4 | 1/6 | yes |" in md
