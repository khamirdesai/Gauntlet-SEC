"""Gauntlet's API agent loop with a scripted model and a fake container (no network, no Docker)."""
import json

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
