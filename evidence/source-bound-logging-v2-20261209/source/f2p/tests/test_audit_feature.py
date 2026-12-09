import importlib.util
import json
import logging
from pathlib import Path

import pytest

import click
from click.audit import SINK_FIELDS
from click.audit import audit
from click.audit import flush_audit


@pytest.fixture
def aliases():
    path = Path(__file__).resolve().parents[1] / "examples/aliases/aliases.py"
    spec = importlib.util.spec_from_file_location("audit_aliases_example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_records_and_projection(caplog):
    logger = logging.getLogger("audit.feature.records")
    with caplog.at_level(logging.INFO, logger=logger.name):
        result = audit(logger, "inspect", user=42, status=True, resource=None, detail="fine")
        failed = audit(logger, "retry", error=ValueError("unavailable"), detail="later")
    assert type(SINK_FIELDS) is frozenset
    assert SINK_FIELDS == frozenset({"action", "user", "status", "resource"})
    assert type(result) is dict
    assert result == {"action": "inspect", "user": 42, "status": True, "resource": None}
    assert type(result["user"]) is int
    assert type(result["status"]) is bool
    assert type(failed) is dict and failed == {"action": "retry"}
    records = [r for r in caplog.records if r.name == logger.name]
    assert [r.levelno for r in records] == [logging.INFO, logging.ERROR]
    first, second = [r.getMessage() for r in records]
    assert all(value in first for value in ("inspect", "42", "fine"))
    assert all(value in second for value in ("retry", "later", "ValueError", "unavailable"))
    assert all("\r" not in line and "\n" not in line for line in (first, second))


def test_sanitized_values(caplog):
    logger = logging.getLogger("audit.feature.values")
    source = {"items": [3, "before sk-SAMPLE after"], "password": "private"}
    with caplog.at_level(logging.INFO, logger=logger.name):
        result = audit(logger, "scan", resource=source, api_key="private", note="finished")
    assert type(result) is dict
    assert set(result) == {"action", "resource"}
    assert result["action"] == "scan"
    resource = result["resource"]
    assert type(resource) is dict and set(resource) == {"items"}
    assert type(resource["items"]) is list
    number, text = resource["items"]
    assert type(number) is int and number == 3
    assert type(text) is str
    assert "sk-SAMPLE" not in text
    assert "before" in text and "after" in text
    assert source == {"items": [3, "before sk-SAMPLE after"], "password": "private"}
    records = [r for r in caplog.records if r.name == logger.name]
    assert len(records) == 1
    line = records[0].getMessage()
    assert "private" not in line and "sk-SAMPLE" not in line
    assert all(value in line for value in ("scan", "before", "after", "finished"))


def test_values_and_filtering(caplog):
    logger = logging.getLogger("audit.feature.filtering")
    fields = {"user": "reader", "status": False, "resource": None}
    with caplog.at_level(logging.WARNING, logger=logger.name):
        result = audit(logger, "describe", **fields)
    assert result == dict(fields, action="describe")
    assert type(result["user"]) is str
    assert type(result["status"]) is bool
    assert result["resource"] is None
    assert fields == {"user": "reader", "status": False, "resource": None}
    assert [r for r in caplog.records if r.name == logger.name] == []


def test_batches_are_ordered_and_independent():
    logger = logging.getLogger("audit.feature.batch")
    batches, other_batches = [], []
    sink, other = batches.append, other_batches.append
    first = audit(logger, "open", sink=sink, resource=["one"], detail="local only")
    first["resource"].append("changed")
    audit(logger, "close", sink=sink)
    audit(logger, "elsewhere", sink=other)
    assert batches == other_batches == []
    count = flush_audit(sink)
    assert type(count) is int and count == 2
    assert batches == [[{"action": "open", "resource": ["one"]}, {"action": "close"}]]
    assert type(batches[0]) is list
    assert all(type(event) is dict for event in batches[0])
    assert other_batches == []
    assert flush_audit(other) == 1
    assert other_batches == [[{"action": "elsewhere"}]]
    empty_count = flush_audit(sink)
    assert type(empty_count) is int and empty_count == 0
    assert len(batches) == 1


def test_sink_error_consumes_batch():
    calls = []

    def sink(batch):
        calls.append(batch)
        raise OSError("offline")

    audit(logging.getLogger("audit.feature.failure"), "save", sink=sink)
    with pytest.raises(OSError):
        flush_audit(sink)
    assert calls == [[{"action": "save"}]]
    assert flush_audit(sink) == 0
    assert len(calls) == 1


def test_configuration_round_trip(aliases, tmp_path):
    path = tmp_path / "settings.ini"
    config = aliases.Config()
    assert config.audit_enabled is False
    assert config.audit_events == []
    config.audit_enabled = True
    config.audit_events = [{"action": "review", "user": 7, "resource": ["café", None]}]
    config.add_alias("review", "status")
    config.write_config(path)
    restored = aliases.Config()
    restored.read_config(path)
    assert restored.audit_enabled is True
    assert restored.audit_events == config.audit_events
    assert type(restored.audit_events) is list
    assert type(restored.audit_events[0]["user"]) is int
    assert restored.aliases == {"review": "status"}
    assert "café" in json.dumps(restored.audit_events, ensure_ascii=False)


@pytest.mark.parametrize("enabled", [False, True])
def test_status_wiring(aliases, tmp_path, runner, caplog, enabled):
    path = tmp_path / "commands.ini"
    path.write_text("[aliases]\nbrief = status\n[audit]\nenabled = " + str(enabled), encoding="utf-8")
    original = path.read_bytes()
    config = aliases.Config()
    config.path = str(tmp_path / "working directory")
    with caplog.at_level(logging.INFO, logger="click.examples.aliases.audit"):
        result = runner.invoke(aliases.cli, ["--config", str(path), "brief"], obj=config)
    assert result.exit_code == 0
    assert result.output == f"Status for {config.path}\n"
    records = [r for r in caplog.records if r.name == "click.examples.aliases.audit"]
    expected = [{"action": "status", "status": "ok", "resource": config.path}]
    if enabled:
        assert len(records) == 1
        assert records[0].levelno == logging.INFO
        line = records[0].getMessage()
        assert "status" in line and "ok" in line and "working directory" in line
        restored = aliases.Config()
        restored.read_config(path)
        assert restored.audit_events == config.audit_events == expected
        assert restored.aliases == {"brief": "status"}
        second = runner.invoke(aliases.cli, ["--config", str(path), "brief"], obj=config)
        assert second.exit_code == 0
        restored.read_config(path)
        assert restored.audit_events == expected + expected
    else:
        assert records == []
        assert config.audit_events == []
        assert path.read_bytes() == original


@pytest.mark.parametrize("settings", ["enabled = uncertain", "events = {}", "events = broken"])
def test_invalid_configuration(aliases, tmp_path, runner, settings):
    path = tmp_path / "invalid.ini"
    path.write_text("[audit]\n" + settings, encoding="utf-8")
    with pytest.raises(click.ClickException):
        aliases.Config().read_config(path)
    result = runner.invoke(aliases.cli, ["--config", str(path), "status"])
    assert result.exit_code == 1
    assert result.output.startswith("Error: ")
    assert settings not in result.output


def test_storage_error_interface(aliases, tmp_path, runner, monkeypatch):
    path = tmp_path / "readonly.ini"
    path.write_text("[audit]\nenabled = yes\n", encoding="utf-8")
    config = aliases.Config()

    def fail(filename):
        raise OSError("storage unavailable")

    monkeypatch.setattr(config, "write_config", fail)
    with pytest.raises(click.ClickException):
        aliases.cli.main(["--config", str(path), "status"], obj=config, standalone_mode=False)
    assert config.audit_events == [{"action": "status", "status": "ok", "resource": config.path}]
    result = runner.invoke(aliases.cli, ["--config", str(path), "status"], obj=config)
    assert result.exit_code == 1
    assert "Error: " in result.output
    assert "storage unavailable" not in result.output
    assert config.audit_events == [{"action": "status", "status": "ok", "resource": config.path}]
