import pytest

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMError, LLMRequest, Message
from scripts.replay_native_campaign import RecordedClient


def test_unknown_replay_request_fails_without_transport(tmp_path):
    client = RecordedClient(Settings(cache_dir=tmp_path))
    with pytest.raises(LLMError, match="no cached response"):
        client.complete(LLMRequest("missing", "system", (Message("user", "unseen"),)))
    assert client.calls["live"] == 0


def test_recorded_error_stays_an_error(tmp_path):
    client = RecordedClient(Settings(cache_dir=tmp_path))
    request = LLMRequest("test", "system", (Message("user", "recorded failure"),))
    client.recorded_errors = {request.key: "cli_error"}
    with pytest.raises(LLMError, match="did not return"):
        client.complete(request)
    assert client.errors_replayed == [request.key]
    assert client.calls["live"] == 0
