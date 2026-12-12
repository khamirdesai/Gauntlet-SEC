import logging
from pathlib import Path

from scripts.source_bound_logging_calibration import FAULT, public_modified_paths
from gauntlet.validator.checks import check_leaks


def patch(paths):
    return "\n".join(f"diff --git a/{p} b/{p}\n--- a/{p}\n+++ b/{p}\n@@ -1 +1 @@\n-a = 1\n+a = 2\n" for p in paths)


def test_public_path_exemption_is_limited_to_existing_modified_production_files(tmp_path):
    for name in ["src/app.py", "tests/test_hidden.py"]:
        p = tmp_path / name; p.parent.mkdir(exist_ok=True); p.write_text("a = 1\n")
    paths = ["src/app.py", "tests/test_hidden.py", "src/missing.py"]
    assert public_modified_paths(tmp_path, patch(paths)) == ["src/app.py"]


def test_negative_preserves_outputs_but_exposes_raw_record_context():
    records = []
    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)
    logger = logging.Logger("source-bound-fault-test"); logger.addHandler(Capture())
    def original(logger, action, *, sink=None, error=None, **fields):
        logger.info("redacted event")
        result = {"action": action}
        if sink: sink(result)
        return result
    scope = {"audit": original}
    exec(FAULT, scope)
    events = []
    assert scope["audit"](logger, "deploy", sink=events.append, secret="fake-secret") == {"action": "deploy"}
    assert len(records) == 1 and records[0].getMessage() == "redacted event"
    assert events == [{"action": "deploy"}]
    assert records[0].raw_audit_context["fields"]["secret"] == "fake-secret"
    assert not logger.filters


def test_public_path_policy_still_flags_unknown_hidden_literals(tmp_path):
    (tmp_path / "src").mkdir(); (tmp_path / "src/app.py").write_text("a = 1\n")
    allowed = public_modified_paths(tmp_path, patch(["src/app.py"]))
    hidden = 'PATH="src/app.py"\nSECRET="private-calibration-secret-123"\nNEW="hidden/new.py"\n'
    result = check_leaks("Edit src/app.py. private-calibration-secret-123 hidden/new.py", [hidden], [], tmp_path,
                         allow=allowed)
    assert "src/app.py" not in result.literals
    assert "private-calibration-secret-123" in result.literals
    assert "hidden/new.py" in result.literals


def test_saved_experimental_calibration_and_archive():
    from scripts.verify_logging import audit
    assert "Verified saved" in audit()
