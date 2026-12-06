"""Gauntlet's API agent loop with a scripted model and a fake container (no network, no Docker)."""
import json
import io
import urllib.error

import pytest

from gauntlet.runner import api_agent, local


def _call(name, args, i):
    return {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def test_agent_runs_tools_until_finish_and_caches(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    monkeypatch.setenv("FAKE_KEY", "x")
    local.create(local.TrialSpec(run_id="r1", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    script = [{"choices": [{"message": {"role": "assistant", "tool_calls": [_call("run", {"command": "ls"}, 1)]}}],
               "usage": {"prompt_tokens": 10, "completion_tokens": 2}},
              {"choices": [{"message": {"role": "assistant", "tool_calls": [_call("finish", {"summary": "done"}, 2)]}}],
               "usage": {"prompt_tokens": 20, "completion_tokens": 3}}]
    sent, commands = [], []
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: (sent.append(json.loads(json.dumps(body))), script[len(sent) - 1])[1])
    monkeypatch.setattr(api_agent, "exec_command", lambda run_id, cmd: (commands.append(cmd), (0, "out"))[1])
    monkeypatch.setattr(api_agent, "finish", lambda run_id, note: {"rewards": {"reward": 1.0}})
    endpoint = api_agent.Endpoint(base_url="http://x", key_env="FAKE_KEY")
    result = api_agent.run_trial("r1", "m", "# task", endpoint)
    assert commands == ["ls"] and result["finish_reason"] == "finish" and result["reward"] == 1.0
    assert result["usage"] == {"prompt_tokens": 30, "completion_tokens": 5} and result["cached_steps"] == 0
    assert sent[1]["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": "out"}
    assert sent[0]["tools"] and sent[0]["messages"][1] == {"role": "user", "content": "# task"}
    # the same conversation replays from the cache without calling the API
    local.create(local.TrialSpec(run_id="r2", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: (_ for _ in ()).throw(AssertionError("live")))
    again = api_agent.run_trial("r2", "m", "# task", endpoint)
    assert again["cached_steps"] == 2 and again["reward"] == 1.0


def test_budget_exhaustion_ends_the_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    monkeypatch.setenv("FAKE_KEY", "x")
    local.create(local.TrialSpec(run_id="r3", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    reply = {"choices": [{"message": {"role": "assistant", "tool_calls": [_call("run", {"command": "true"}, 1)]}}]}
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: reply)
    monkeypatch.setattr(api_agent, "exec_command", lambda run_id, cmd: (3, "budget exhausted"))
    monkeypatch.setattr(api_agent, "finish", lambda run_id, note: {})
    result = api_agent.run_trial("r3", "m", "# task", api_agent.Endpoint(base_url="http://x", key_env="FAKE_KEY"))
    assert result["finish_reason"] == "budget exhausted" and result["steps"] == 1


@pytest.fixture
def clean_agent_env(monkeypatch):
    for name in tuple(api_agent.os.environ):
        if name.startswith("GAUNTLET_AGENT_"):
            monkeypatch.delenv(name)


def test_default_gemini_configuration_is_unchanged(clean_agent_env):
    endpoint = api_agent.Endpoint.from_env()
    assert endpoint.provider == "gemini"
    assert endpoint.key_env == "GEMINI_API_KEY"
    assert endpoint.base_url == "https://generativelanguage.googleapis.com/v1beta/openai"
    body = endpoint.request_body("gemini-model", [])
    assert body["max_tokens"] == 8000 and body["temperature"] == 0
    assert body["reasoning_effort"] == "low"
    assert "reasoning_effort" not in endpoint.request_body("gemma-model", [])


def test_openai_uses_completion_limit_and_omits_optional_parameters(clean_agent_env, monkeypatch):
    monkeypatch.setenv("GAUNTLET_AGENT_PROVIDER", "openai")
    endpoint = api_agent.Endpoint.from_env()
    assert endpoint.base_url == "https://api.openai.com/v1" and endpoint.key_env == "OPENAI_API_KEY"
    body = endpoint.request_body("caller-selected-model", [{"role": "user", "content": "task"}])
    assert body["max_completion_tokens"] == 8000
    assert not {"temperature", "reasoning_effort", "max_tokens"} & body.keys()
    monkeypatch.setenv("GAUNTLET_AGENT_TEMPERATURE", "0.5")
    monkeypatch.setenv("GAUNTLET_AGENT_REASONING_EFFORT", "low")
    monkeypatch.setenv("GAUNTLET_AGENT_MAX_TOKENS", "16000")
    monkeypatch.setenv("GAUNTLET_AGENT_TIMEOUT_S", "120")
    configured = api_agent.Endpoint.from_env()
    body = configured.request_body("caller-selected-model", [])
    assert body["temperature"] == 0.5 and body["reasoning_effort"] == "low"
    assert body["max_completion_tokens"] == 16000 and configured.timeout_s == 120


def test_custom_endpoint_overrides_remain_supported(clean_agent_env, monkeypatch):
    monkeypatch.setenv("GAUNTLET_AGENT_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("GAUNTLET_AGENT_API_KEY_ENV", "CUSTOM_KEY")
    monkeypatch.setenv("GAUNTLET_AGENT_REASONING_EFFORT", "")
    endpoint = api_agent.Endpoint.from_env()
    assert endpoint.base_url == "https://example.test/v1" and endpoint.key_env == "CUSTOM_KEY"
    assert "reasoning_effort" not in endpoint.request_body("custom-model", [])


@pytest.mark.parametrize("name,value", [
    ("PROVIDER", "unknown"), ("MAX_TOKENS", "0"), ("TIMEOUT_S", "-1"),
    ("TEMPERATURE", "nonsense"), ("TEMPERATURE", "nan"), ("MAX_TOKENS", "many"),
    ("BASE_URL", "https://secret@example.test/v1"), ("BASE_URL", "https://example.test/v1?key=secret"),
])
def test_invalid_agent_configuration_fails_locally(clean_agent_env, monkeypatch, name, value):
    monkeypatch.setenv(f"GAUNTLET_AGENT_{name}", value)
    with pytest.raises(api_agent.AgentError):
        api_agent.Endpoint.from_env()


def _reply():
    return {"choices": [{"message": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}]}


def test_cache_isolates_endpoint_provider_and_model_without_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    sent = []
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: (sent.append(body), _reply())[1])
    body = {"model": "same-model", "messages": []}
    first = api_agent.Endpoint("https://one.test/v1", "FIRST_KEY")
    other = api_agent.Endpoint("https://two.test/v1", "SECOND_KEY")
    assert api_agent.complete(first, body)[1] is False
    assert api_agent.complete(other, body)[1] is False
    assert api_agent.complete(api_agent.Endpoint(first.base_url, "ANOTHER_KEY"), body)[1] is True
    assert api_agent.complete(api_agent.Endpoint(first.base_url + "/", "FIRST_KEY"), body)[1] is True
    assert api_agent.complete(api_agent.Endpoint(first.base_url, "FIRST_KEY", provider="openai"), body)[1] is False
    assert api_agent.complete(first, {**body, "model": "other-model"})[1] is False
    assert len(sent) == 4
    for path in (tmp_path / "cache").glob("*.json"):
        assert "FIRST_KEY" not in path.read_text() and "SECOND_KEY" not in path.read_text()


def test_missing_key_is_checked_only_on_cache_miss(tmp_path, monkeypatch):
    monkeypatch.setattr(api_agent, "CACHE", tmp_path)
    endpoint = api_agent.Endpoint("https://example.test/v1", "GAUNTLET_FAKE_TEST_KEY")
    monkeypatch.delenv(endpoint.key_env, raising=False)
    with pytest.raises(api_agent.AgentError, match="no API key"):
        endpoint.check_key()
    with pytest.raises(api_agent.AgentError, match="no API key"):
        api_agent.complete(endpoint, {"model": "m"})
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: _reply())
    api_agent.complete(endpoint, {"model": "m"})
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: pytest.fail("network on cache hit"))
    assert api_agent.complete(endpoint, {"model": "m"})[1] is True


@pytest.mark.parametrize("response", [
    [], {"error": {"message": "failed"}}, {"choices": []}, {"choices": [None]},
    {"choices": [{"message": None}]},
    {"choices": [{"message": {"role": "assistant", "content": None}}]},
    {"choices": [{"message": {"role": "assistant", "tool_calls": "broken"}}]},
    {"choices": [{"message": {"role": "assistant", "tool_calls": [{"id": "1", "function": []}]}}]},
    {**_reply(), "usage": {"prompt_tokens": "ten"}},
])
def test_invalid_completions_are_not_cached(tmp_path, monkeypatch, response):
    monkeypatch.setattr(api_agent, "CACHE", tmp_path)
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: response)
    with pytest.raises(api_agent.AgentError):
        api_agent.complete(api_agent.Endpoint("https://example.test/v1", "FAKE_KEY"), {"model": "m"})
    assert not list(tmp_path.iterdir())


def test_invalid_completion_is_recorded_as_model_error_and_trial_finishes(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    local.create(local.TrialSpec(run_id="error", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    monkeypatch.setattr(api_agent, "_post", lambda endpoint, body: {"choices": []})
    notes = []
    monkeypatch.setattr(api_agent, "finish", lambda run_id, note: (notes.append(note), {})[1])
    result = api_agent.run_trial("error", "m", "task", api_agent.Endpoint("https://example.test/v1", "FAKE_KEY"))
    assert result["finish_reason"].startswith("model error:") and len(notes) == 1
    assert json.loads((tmp_path / "runs" / "error" / "agent.json").read_text()) == result


@pytest.mark.parametrize("status,attempts", [(401, 1), (429, 8)])
def test_http_failures_are_bounded_and_secrets_are_redacted(monkeypatch, status, attempts):
    endpoint = api_agent.Endpoint("https://example.test/v1", "GAUNTLET_FAKE_TEST_KEY")
    monkeypatch.setenv(endpoint.key_env, "fake-secret-key")
    requests, sleeps = [], []

    def fail(req, **kwargs):
        requests.append(req)
        raise urllib.error.HTTPError(req.full_url, status, "failed", {}, io.BytesIO(b"fake-secret-key rejected"))

    monkeypatch.setattr(api_agent.urllib.request, "urlopen", fail)
    monkeypatch.setattr(api_agent.time, "sleep", sleeps.append)
    with pytest.raises(api_agent.AgentError) as exc:
        api_agent._post(endpoint, {"model": "m"})
    assert len(requests) == attempts and len(sleeps) == attempts - 1
    assert "fake-secret-key" not in str(exc.value) and "[redacted]" in str(exc.value)


@pytest.mark.parametrize("arguments", ["[]", "not JSON", '{"command": 42}', '{}'])
def test_malformed_tool_arguments_are_reported_without_running_commands(tmp_path, monkeypatch, arguments):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    local.create(local.TrialSpec(run_id="args", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    call = _call("run", {}, 1)
    call["function"]["arguments"] = arguments
    requests = []

    def reply(endpoint, body):
        requests.append(json.loads(json.dumps(body)))
        calls = [call] if len(requests) == 1 else [_call("finish", {"summary": "done"}, 2)]
        return {"choices": [{"message": {"role": "assistant", "tool_calls": calls}}]}

    monkeypatch.setattr(api_agent, "_post", reply)
    monkeypatch.setattr(api_agent, "exec_command", lambda *args: pytest.fail("ran an invalid command"))
    monkeypatch.setattr(api_agent, "finish", lambda run_id, note: {})
    result = api_agent.run_trial("args", "m", "task", api_agent.Endpoint("https://example.test/v1", "FAKE_KEY"))
    assert result["finish_reason"] == "finish" and result["steps"] == 2
    assert requests[1]["messages"][-1]["content"].startswith("invalid tool arguments:")


def test_post_uses_openai_chat_endpoint_and_rejects_invalid_json(monkeypatch):
    endpoint = api_agent.Endpoint("https://api.openai.com/v1", "GAUNTLET_FAKE_TEST_KEY", provider="openai")
    monkeypatch.setenv(endpoint.key_env, "fake-secret-key")
    requests = []

    def reply(req, **kwargs):
        requests.append(req)
        return io.BytesIO(b"not json")

    monkeypatch.setattr(api_agent.urllib.request, "urlopen", reply)
    with pytest.raises(api_agent.AgentError, match="invalid JSON"):
        api_agent._post(endpoint, endpoint.request_body("caller-selected-model", []))
    assert len(requests) == 1
    assert requests[0].full_url == "https://api.openai.com/v1/chat/completions"
    assert requests[0].get_header("Authorization") == "Bearer fake-secret-key"
    assert json.loads(requests[0].data)["max_completion_tokens"] == 8000


@pytest.mark.parametrize("response", [
    {"choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "unfinished"}}]},
    {"choices": [{"finish_reason": "content_filter", "message": {"role": "assistant", "content": ""}}]},
    {"choices": [{"message": {"role": "assistant", "refusal": "cannot comply", "content": ""}}]},
])
def test_model_stops_are_cached_finalized_and_count_as_attempts(tmp_path, monkeypatch, response):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    local.create(local.TrialSpec(run_id="stop", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    monkeypatch.setattr(api_agent, "_post", lambda *args: response)
    finished = []
    monkeypatch.setattr(api_agent, "finish", lambda run_id, note: (finished.append(note), {"rewards": {"reward": 0}})[1])
    result = api_agent.run_trial("stop", "m", "task", api_agent.Endpoint("https://example.test/v1", "FAKE_KEY"))
    assert result["finish_reason"].startswith("model stopped:")
    assert result["reward"] == 0 and finished
    monkeypatch.setattr(api_agent, "_post", lambda *args: pytest.fail("terminal response was not cached"))
    local.create(local.TrialSpec(run_id="stop-replay", task_dir=str(tmp_path), model="m", kind="full", sample=0))
    replay = api_agent.run_trial("stop-replay", "m", "task", api_agent.Endpoint("https://example.test/v1", "FAKE_KEY"))
    assert replay["finish_reason"] == result["finish_reason"] and replay["reward"] == 0


def test_interrupted_http_response_is_retried_and_becomes_agent_error(monkeypatch):
    import http.client
    endpoint = api_agent.Endpoint("https://example.test/v1", "FAKE_KEY")
    monkeypatch.setenv("FAKE_KEY", "fake-test-key")
    attempts = []
    def fail(*args, **kwargs):
        attempts.append(1)
        raise http.client.IncompleteRead(b"partial")
    monkeypatch.setattr(api_agent.urllib.request, "urlopen", fail)
    monkeypatch.setattr(api_agent.time, "sleep", lambda _: None)
    with pytest.raises(api_agent.AgentError, match="IncompleteRead"):
        api_agent._post(endpoint, {"model": "m"})
    assert len(attempts) == 8


def test_samples_and_cohorts_do_not_replay_each_other(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent, "CACHE", tmp_path / "cache")
    sent = []
    def reply(endpoint, body):
        sent.append(body)
        return {"choices": [{"message": {"role": "assistant", "tool_calls": [
            _call("finish", {"summary": "done"}, 1)]}}]}
    monkeypatch.setattr(api_agent, "_post", reply)
    monkeypatch.setattr(api_agent, "finish", lambda *args: {"rewards": {"reward": 0}})
    endpoint = api_agent.Endpoint("https://example.test/v1", "FAKE_KEY")
    for run_id, cohort, sample, expected_cached in (
        ("a0", "api/openai:m/cohort-a", 0, 0),
        ("a1", "api/openai:m/cohort-a", 1, 0),
        ("b0", "api/openai:m/cohort-b", 0, 0),
        ("a0-replay", "api/openai:m/cohort-a", 0, 1),
    ):
        local.create(local.TrialSpec(run_id, str(tmp_path), cohort, "full", sample))
        result = api_agent.run_trial(run_id, "m", "same task", endpoint)
        assert result["cached_steps"] == expected_cached
    assert len(sent) == 3
