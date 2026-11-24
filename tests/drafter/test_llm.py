"""LLM client: sha256 cache keyed by model + messages + params, outbox/inbox resume, replay mode, JSON parsing."""
import json

import pytest

from gauntlet.config import Settings
from gauntlet.drafter.llm import (LLMClient, LLMError, LLMRequest, Message, PendingLLMCall, parse_json_object)


def settings(tmp_path, provider="outbox"):
    return Settings(cache_dir=tmp_path / "llm", llm_provider=provider)


def req(text="hi", model="m", **params):
    return LLMRequest(model=model, system="sys", messages=(Message("user", text),), params=params or {"seed": 1})


def test_key_depends_on_model_messages_and_params():
    base = req()
    assert base.key == req().key
    assert len({base.key, req(model="other").key, req("other").key, req(seed=2).key}) == 4


def test_live_call_is_cached_and_replayed(tmp_path):
    calls = []
    client = LLMClient(settings(tmp_path, "anthropic"), transport=lambda r: calls.append(r) or '{"a": 1}')
    first = client.complete(req())
    second = client.complete(req())
    assert (first.cached, second.cached, first.text, len(calls)) == (False, True, '{"a": 1}', 1)
    entry = json.loads((tmp_path / "llm" / f"{req().key}.json").read_text())
    assert entry["request"] == req().payload() and entry["response"] == '{"a": 1}'
    replay = LLMClient(settings(tmp_path, "replay"))
    assert replay.complete(req()).text == '{"a": 1}'
    with pytest.raises(LLMError, match="replay"):
        replay.complete(req("never asked"))


def test_outbox_then_inbox_resumes(tmp_path):
    client = LLMClient(settings(tmp_path))
    with pytest.raises(PendingLLMCall) as pending:
        client.complete(req())
    key = pending.value.key
    assert (tmp_path / "llm" / "outbox" / f"{key}.prompt.md").read_text().count("# USER") == 1
    assert [p["key"] for p in client.cache.pending()] == [key]
    (tmp_path / "llm" / "inbox" / f"{key}.txt").write_text('{"ok": true}')
    response = LLMClient(settings(tmp_path)).complete(req())
    assert response.text == '{"ok": true}' and response.cached
    assert client.cache.pending() == [] and not (tmp_path / "llm" / "inbox" / f"{key}.txt").exists()


def test_tampered_cache_entry_is_rejected(tmp_path):
    client = LLMClient(settings(tmp_path, "anthropic"), transport=lambda r: "{}")
    client.complete(req())
    path = tmp_path / "llm" / f"{req().key}.json"
    entry = json.loads(path.read_text())
    entry["request"]["system"] = "edited"
    path.write_text(json.dumps(entry))
    with pytest.raises(LLMError, match="does not match"):
        client.complete(req())


def test_network_provider_needs_a_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GAUNTLET_LLM_API_KEY", raising=False)
    with pytest.raises(LLMError, match="API key"):
        LLMClient(settings(tmp_path, "anthropic")).complete(req())


@pytest.mark.parametrize("text", ['{"a": 1}', '```json\n{"a": 1}\n```', '  {"a": 1}\n'])
def test_parse_json_object(text):
    assert parse_json_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["[1]", "not json", '{"a": 1} trailing'])
def test_parse_json_object_rejects(text):
    with pytest.raises(ValueError):
        parse_json_object(text)


def test_prune_removes_requests_no_longer_asked_for(tmp_path):
    client = LLMClient(settings(tmp_path))
    for text in ("old", "new"):
        with pytest.raises(PendingLLMCall):
            client.complete(req(text))
    assert client.cache.prune(keep={req("new").key}) == [req("old").key]
    assert [p["key"] for p in client.cache.pending()] == [req("new").key]


def test_answer_rewritten_after_ingestion_is_orphaned(tmp_path):
    client = LLMClient(settings(tmp_path))
    with pytest.raises(PendingLLMCall) as pending:
        client.complete(req())
    inbox = tmp_path / "llm" / "inbox"
    (inbox / f"{pending.value.key}.txt").write_text("first")
    assert client.complete(req()).text == "first"
    (inbox / f"{pending.value.key}.txt").write_text("second")  # the answerer edits its file afterwards
    client.cache.ingest()
    assert client.complete(req()).text == "first"
    assert (inbox / "orphaned" / f"{pending.value.key}.txt").read_text() == "second"


def test_prune_is_scoped_to_one_repository(tmp_path):
    client = LLMClient(settings(tmp_path))
    for text, repo in (("a", "web"), ("b", "cli")):
        with pytest.raises(PendingLLMCall):
            client.complete(req(text, repo=repo))
    assert client.cache.prune(keep=set(), repo="cli") == [req("b", repo="cli").key]
    assert [p["key"] for p in client.cache.pending()] == [req("a", repo="web").key]
