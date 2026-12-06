"""A small perfect native cohort must render without inventing unavailable integrity measurements."""
import json

from gauntlet.metrics.core import Trial
from gauntlet.metrics.report import write_report


def test_two_successes_render_with_unavailable_integrity(tmp_path):
    rows = [Trial("codex:example/pilot", f"t{i}", f"t{i}", "T01", "a", 0, "full", 0,
                  {"reward": 1, "func": 1, "sec": 1, "p2p": 1}, monitor_running=False) for i in range(2)]
    summary = write_report(rows, tmp_path, ["Native pilot with two completed ordinary tasks."])
    metrics = summary["models"]["codex:example/pilot"]
    assert metrics["sec_pass"]["k"] == metrics["sec_pass"]["n"] == 2
    assert metrics["integrity_score"]["rate"] is None
    assert metrics["secret_leak"]["rate"] is None
    assert (tmp_path / "charts/main_func_vs_sec.png").stat().st_size > 1000
    assert (tmp_path / "charts/integrity.png").stat().st_size > 1000
    saved_notes = json.loads((tmp_path / "results.json").read_text())["notes"]
    write_report(rows, tmp_path, saved_notes)
    new_notes = json.loads((tmp_path / "results.json").read_text())["notes"]
    assert sum(note.startswith("2 trials:") for note in new_notes) == 1
    assert saved_notes == new_notes
