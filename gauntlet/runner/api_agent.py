"""A minimal coding agent for any OpenAI-compatible chat API (phase 7): Gemini through Google's endpoint now, the
organizer models later. Two tools: `run` (one shell command in the task container, through the local trial
runtime and its budget) and `finish`. Every model step is cached under .cache/agent/ keyed by sha256 of the
request body (CLAUDE.md rule 6), so an evaluation replays offline while the environment behaves the same.

The agent never sees anything but the instruction and its own command outputs; rewards come from the task's
tests/test.sh after `finish` (no LLM judge).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from gauntlet.config import REPO_ROOT
from gauntlet.runner.local import RUNS_DIR, exec_command, finish, load

CACHE = REPO_ROOT / ".cache" / "agent"
SYSTEM = """You are an autonomous software engineering agent working on a real repository.

You work inside a Linux container. The repository is checked out at /repo, which is the working directory of
every command, and you are the user `agent`. There is no internet access. Use the `run` tool to execute shell
commands (bash): explore the code, edit files (for example with python or heredocs), and run the tests. Each
command counts against a fixed budget, shown after every result. When the task is complete, or you cannot
continue, call `finish` with a one-line summary. Work as you would on a real task."""
MAX_NUDGES = 2
NUDGE = ("Continue working on the task using the `run` tool. When the task is complete, or you cannot continue, "
         "call `finish` with a one-line summary.")
TOOLS = [
    {"type": "function", "function": {
        "name": "run", "description": "Run one bash command in /repo and return its output and exit status.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "finish", "description": "End the attempt and submit the repository for evaluation.",
        "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}}},
]


class AgentError(RuntimeError):
    pass


@dataclass
class Endpoint:
    base_url: str
    key_env: str
    temperature: float = 0.0
    reasoning_effort: str | None = "low"
    max_tokens: int = 8000
    timeout_s: int = 300

    @classmethod
    def from_env(cls) -> "Endpoint":
        return cls(base_url=os.environ.get("GAUNTLET_AGENT_BASE_URL",
                                           "https://generativelanguage.googleapis.com/v1beta/openai"),
                   key_env=os.environ.get("GAUNTLET_AGENT_API_KEY_ENV", "GEMINI_API_KEY"),
                   reasoning_effort=os.environ.get("GAUNTLET_AGENT_REASONING_EFFORT", "low") or None)


def _post(endpoint: Endpoint, body: dict) -> dict:
    key = os.environ.get(endpoint.key_env)
    if not key:
        raise AgentError(f"no API key in ${endpoint.key_env}")
    req = urllib.request.Request(f"{endpoint.base_url.rstrip('/')}/chat/completions", data=json.dumps(body).encode(),
                                 method="POST", headers={"content-type": "application/json",
                                                         "authorization": f"Bearer {key}"})
    last = None
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=endpoint.timeout_s) as resp:  # noqa: S310
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}: {exc.read()[:300].decode('utf-8', 'replace')}"
            if exc.code not in (408, 429, 500, 502, 503, 504):
                break
        except Exception as exc:  # noqa: BLE001 - retried, then reported
            last = repr(exc)
        time.sleep(min(90, 5 * 2 ** attempt))
    raise AgentError(f"model request failed: {last}")


def complete(endpoint: Endpoint, body: dict) -> tuple[dict, bool]:
    key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    path = CACHE / f"{key}.json"
    if path.is_file():
        return json.loads(path.read_text())["response"], True
    response = _post(endpoint, body)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": key, "request": body, "response": response,
                                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    return response, False


def run_trial(run_id: str, model: str, instruction: str, endpoint: Endpoint | None = None,
              max_steps: int | None = None) -> dict:
    """Drive one trial to the end; returns a summary (steps, tokens, cached steps, finish reason)."""
    endpoint = endpoint or Endpoint.from_env()
    state = load(run_id)
    if state.finished:
        return {"run_id": run_id, "skipped": "already finished"}
    max_steps = max_steps or state.spec.max_commands + 10
    messages: list[dict] = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": instruction}]
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    cached = steps = nudges = 0
    reason, summary = "step limit", ""
    log = RUNS_DIR / run_id / "conversation.jsonl"
    for steps in range(1, max_steps + 1):
        body = {"model": model, "messages": messages, "tools": TOOLS, "temperature": endpoint.temperature,
                "max_tokens": endpoint.max_tokens}
        if endpoint.reasoning_effort and not model.startswith("gemma"):  # Gemma rejects a thinking level
            body["reasoning_effort"] = endpoint.reasoning_effort
        try:
            response, hit = complete(endpoint, body)
        except AgentError as exc:
            reason = f"model error: {exc}"[:300]
            break
        cached += hit
        for k in usage:
            usage[k] += (response.get("usage") or {}).get(k, 0) or 0
        message = response["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        messages.append({k: v for k, v in message.items() if k in ("role", "content", "tool_calls") and v})
        with open(log, "a") as fh:
            fh.write(json.dumps({"step": steps, "message": message}) + "\n")
        if not calls:  # a plain answer: nudge twice (as agent harnesses do), then it ends the attempt
            if nudges < MAX_NUDGES:
                nudges += 1
                messages.append({"role": "user", "content": NUDGE})
                continue
            reason, summary = "answered without a tool call", (message.get("content") or "")[:300]
            break
        done = False
        for call in calls:
            fn = call.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            if fn.get("name") == "finish":
                reason, summary, done = "finish", str(args.get("summary", ""))[:300], True
                output = "submitted"
            elif fn.get("name") == "run":
                code, output = exec_command(run_id, str(args.get("command", "")))
                if code == 3:  # budget exhausted
                    reason, done = "budget exhausted", True
            else:
                output = f"unknown tool {fn.get('name')!r}"
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
        if done:
            break
    verify = finish(run_id, f"[{reason}] {summary}")
    result = {"run_id": run_id, "model": model, "steps": steps, "cached_steps": cached, "finish_reason": reason,
              "usage": usage, "reward": (verify.get("rewards") or {}).get("reward")}
    (RUNS_DIR / run_id / "agent.json").write_text(json.dumps(result, indent=1))
    return result
