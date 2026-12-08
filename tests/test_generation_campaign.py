import json

import pytest

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMClient, LLMError
from scripts.generation_campaign import CampaignClient


def make_client(tmp_path, budget=1):
    settings = Settings(llm_max_attempts=2, llm_max_tokens=1000)
    protocol = {"max_completion_requests": 2, "max_seconds": 60,
                "max_estimated_text_cost_usd": budget}
    return CampaignClient(settings, tmp_path, protocol)


def test_budget_refuses_before_transport(tmp_path, monkeypatch):
    client = make_client(tmp_path, 0.001)
    def forbidden(*args):
        raise AssertionError("No HTTP request may happen without a reservation")
    monkeypatch.setattr(LLMClient, "_post", forbidden)
    with pytest.raises(LLMError, match="budget exhausted"):
        client._post("url", {"model": "gemini-3.5-flash-lite", "max_tokens": 1000}, {})
    assert not client.records


def test_failed_request_retains_budget_and_does_not_save_credentials(tmp_path, monkeypatch):
    client = make_client(tmp_path)
    def fail(*args):
        raise LLMError("Provider unavailable")
    monkeypatch.setattr(LLMClient, "_post", fail)
    with pytest.raises(LLMError):
        client._post("url", {"model": "gemini-3.5-flash-lite", "max_tokens": 1000},
                     {"authorization": "Bearer secret-test-only"})
    ledger = (tmp_path / "provider-usage.json").read_text()
    assert "secret-test-only" not in ledger
    assert json.loads(ledger)["reserved_cost_usd"] > 0
    assert client.records[0]["status"] == "provider_error"


def test_unusable_model_output_is_retained_before_parsing(tmp_path, monkeypatch):
    client = make_client(tmp_path)
    raw = {"choices": [{"finish_reason": "length", "message": {"content": '{"unfinished'}}],
           "usage": {"prompt_tokens": 10, "completion_tokens": 1000}}
    monkeypatch.setattr(LLMClient, "_post", lambda *args: raw)
    assert client._post("url", {"model": "gemini-3.5-flash-lite", "max_tokens": 1000}, {}) == raw
    assert json.loads((tmp_path / "provider-responses/001.json").read_text()) == raw
    assert client.spent > client.records[0]["returned_usage_cost_usd"]
