import json
import subprocess
from pathlib import Path

import pytest

from gauntlet.drafter.llm import LLMError, LLMRequest, Message
from scripts.native_generation_campaign import NativeTransport


def request():
    return LLMRequest("test-model", "Return JSON", (Message("user", "Public task only"),), {"purpose": "draft_b"})


def test_native_budget_stops_before_starting_a_process(tmp_path, monkeypatch):
    transport = NativeTransport(tmp_path, {"max_native_calls": 0, "max_seconds": 60})
    def forbidden(*args, **kwargs):
        raise AssertionError("Process must not start")
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    with pytest.raises(LLMError, match="budget exhausted"):
        transport(request())


def test_native_b_has_empty_context_and_retains_exact_request_and_events(tmp_path, monkeypatch):
    observed = {}
    class Process:
        returncode = 0
        def __init__(self, command, **kwargs):
            observed.update(command=command, **kwargs)
            assert not list(Path(kwargs["cwd"]).iterdir())
            assert command[command.index("--sandbox") + 1] == "read-only"
            assert "--ephemeral" in command and "--ignore-user-config" in command
            Path(command[command.index("--output-last-message") + 1]).write_text('{"reference_files": {}}')
        def communicate(self, prompt, timeout):
            observed["prompt"] = prompt
            return '{"type":"turn.completed"}\n', ""
    monkeypatch.setattr(subprocess, "Popen", Process)
    transport = NativeTransport(tmp_path, {"max_native_calls": 1, "max_seconds": 60, "per_call_seconds": 10})
    assert json.loads(transport(request())) == {"reference_files": {}}
    assert "Public task only" in observed["prompt"]
    assert json.loads((tmp_path / "native-calls/001/request.json").read_text()) == request().payload()
    assert (tmp_path / "native-calls/001/events.jsonl").read_text().strip() == '{"type":"turn.completed"}'
    assert transport.records[0]["status"] == "response"
    with pytest.raises(LLMError, match="budget exhausted"):
        transport(request())
