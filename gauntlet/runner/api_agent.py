"""A minimal coding agent for Gemini, OpenAI, and compatible Chat Completions endpoints.

Two tools: `run` (one shell command in the task container, through the local trial runtime and its budget)
and `finish`. Every model step is cached under .cache/agent/ using the observation, provider, endpoint and request
(CLAUDE.md rule 6), so an evaluation replays offline while the environment behaves the same.

The agent never sees anything but the instruction and its own command outputs; rewards come from the task's
tests/test.sh after `finish` (no LLM judge).
"""
from __future__ import annotations

import fcntl
import hashlib
import http.client
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from gauntlet.config import REPO_ROOT
from gauntlet.runner import local
from gauntlet.runner.local import RUNS_DIR, TrialSpec, exec_command, finish, load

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


class ModelStopped(AgentError):
    """A valid model attempt ended without a tool result; keep it in the scored denominator."""


@dataclass
class Endpoint:
    base_url: str
    key_env: str
    temperature: float | None = None
    reasoning_effort: str | None = None
    max_tokens: int = 8000
    timeout_s: int = 300
    provider: str = "gemini"

    def __post_init__(self) -> None:
        if self.provider not in ("gemini", "openai", "compatible"):
            raise AgentError("GAUNTLET_AGENT_PROVIDER must be gemini, openai, or compatible")
        url = urlsplit(self.base_url)
        if url.scheme not in ("http", "https") or not url.netloc or url.username or url.password or url.query or url.fragment:
            raise AgentError("agent base URL must be an HTTP(S) URL without credentials, query, or fragment")
        if not self.key_env or self.max_tokens <= 0 or self.timeout_s <= 0:
            raise AgentError("agent key variable, positive token limit, and positive timeout are required")
        if self.temperature is not None and not 0 <= self.temperature <= 2:
            raise AgentError("agent temperature must be between 0 and 2, or empty to omit it")

    def check_key(self) -> None:
        """Check credential availability without contacting the provider or exposing its value."""
        if not os.environ.get(self.key_env, "").strip():
            raise AgentError(f"no API key in ${self.key_env}")

    @classmethod
    def from_env(cls) -> "Endpoint":
        provider = os.environ.get("GAUNTLET_AGENT_PROVIDER", "gemini").strip().lower()
        defaults = {"gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
                    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"), "compatible": ("", "OPENAI_API_KEY")}
        if provider not in defaults:
            raise AgentError("GAUNTLET_AGENT_PROVIDER must be gemini, openai, or compatible")
        base_url, key_env = defaults[provider]
        # OpenAI models vary in sampling/reasoning support. Omit both unless explicitly configured.
        temperature = os.environ.get("GAUNTLET_AGENT_TEMPERATURE", "0" if provider != "openai" else "")
        try:
            return cls(base_url=os.environ.get("GAUNTLET_AGENT_BASE_URL", base_url),
                       key_env=os.environ.get("GAUNTLET_AGENT_API_KEY_ENV", key_env),
                       provider=provider, temperature=float(temperature) if temperature else None,
                       reasoning_effort=os.environ.get("GAUNTLET_AGENT_REASONING_EFFORT",
                                                       "low" if provider == "gemini" else "") or None,
                       max_tokens=int(os.environ.get("GAUNTLET_AGENT_MAX_TOKENS", "8000")),
                       timeout_s=int(os.environ.get("GAUNTLET_AGENT_TIMEOUT_S", "300")))
        except ValueError as exc:
            raise AgentError("invalid numeric GAUNTLET_AGENT temperature, token limit, or timeout") from exc

    def request_body(self, model: str, messages: list[dict]) -> dict:
        if not model.strip():
            raise AgentError("a Chat Completions model with function calling is required")
        body = {"model": model, "messages": messages, "tools": TOOLS,
                "max_completion_tokens" if self.provider == "openai" else "max_tokens": self.max_tokens}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if self.reasoning_effort and not (self.provider == "gemini" and model.startswith("gemma")):
            body["reasoning_effort"] = self.reasoning_effort
        return body


def _validate_response(response: object) -> dict:
    """Reject API errors and unusable/truncated responses before caching or executing tools."""
    if not isinstance(response, dict) or response.get("error"):
        raise AgentError("provider returned an error or invalid completion object")
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise AgentError("completion has no valid choices")
    choice = choices[0]
    if choice.get("finish_reason") in ("length", "content_filter"):
        raise ModelStopped(f"completion stopped with {choice['finish_reason']}")
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise AgentError("completion has no assistant message")
    if message.get("refusal"):
        raise ModelStopped("model refused the request")
    content, calls = message.get("content"), message.get("tool_calls")
    if content is not None and not isinstance(content, str):
        raise AgentError("completion content must be text")
    if calls is not None and not isinstance(calls, list):
        raise AgentError("completion tool_calls must be a list")
    if not content and not calls:
        raise AgentError("completion contains neither text nor tool calls")
    for call in calls or []:
        if not isinstance(call, dict) or not isinstance(call.get("id"), str) or not call["id"]:
            raise AgentError("completion has an invalid tool call ID")
        fn = call.get("function")
        if call.get("type") != "function" or not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
            raise AgentError("completion has an invalid function call")
        if not isinstance(fn.get("arguments"), str):
            raise AgentError("completion function arguments must be a JSON string")
    usage = response.get("usage")
    if usage is not None:
        if not isinstance(usage, dict):
            raise AgentError("completion usage must be an object")
        for field in ("prompt_tokens", "completion_tokens"):
            value = usage.get(field)
            if value is not None and (type(value) is not int or value < 0):
                raise AgentError("completion token usage must be a nonnegative integer")
    return response


def _post(endpoint: Endpoint, body: dict) -> dict:
    endpoint.check_key()
    key = os.environ[endpoint.key_env]
    req = urllib.request.Request(f"{endpoint.base_url.rstrip('/')}/chat/completions", data=json.dumps(body).encode(),
                                 method="POST", headers={"content-type": "application/json",
                                                         "authorization": f"Bearer {key}"})
    last = None
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=endpoint.timeout_s) as resp:  # noqa: S310
                try:
                    return json.loads(resp.read())
                except (ValueError, UnicodeError) as exc:
                    raise AgentError("provider returned invalid JSON") from exc
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:1000].decode('utf-8', 'replace').replace(key, "[redacted]")
            last = f"HTTP {exc.code}: {detail[:300]}"
            if exc.code not in (408, 429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            last = repr(exc).replace(key, "[redacted]")
        if attempt < 7:
            time.sleep(min(90, 5 * 2 ** attempt))
    raise AgentError(f"model request failed: {last}")


def complete(endpoint: Endpoint, body: dict, *, cache_context: dict | None = None) -> tuple[dict, bool]:
    identity = {"version": 2, "provider": endpoint.provider, "base_url": endpoint.base_url.rstrip('/'), "request": body}
    if cache_context is not None:
        identity["observation"] = cache_context
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    path = CACHE / f"{key}.json"
    if path.is_file():
        try:
            return _validate_response(json.loads(path.read_text())["response"]), True
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise AgentError(f"invalid agent cache entry {path.name}") from exc
    response = _post(endpoint, body)
    stopped = None
    try:
        _validate_response(response)
    except ModelStopped as exc:
        stopped = exc
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=CACHE, suffix=".tmp", delete=False) as fh:
        temp = Path(fh.name)
        try:
            json.dump({"key": key, **identity, "response": response,
                       "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, fh)
            fh.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    if stopped is not None:
        raise stopped
    return response, False


@contextmanager
def prepare_trials(records: list[tuple[TrialSpec, dict]], evidence_dir: Path):
    """Lock every observation and verify the entire batch before creating any trial or provenance."""
    pending = []
    lock_dir = local.RUNS_DIR / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    with ExitStack() as locks:
        seen = set()
        for spec, provenance in records:
            if spec.run_id in seen:
                raise AgentError(f"Duplicate observation {spec.run_id}. Use distinct models and cohort labels.")
            seen.add(spec.run_id)
            lock = locks.enter_context((lock_dir / spec.run_id).open("a"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise AgentError(f"API observation {spec.run_id} is in use by another run.") from None
            run_dir = local.RUNS_DIR / spec.run_id
            archived = evidence_dir / spec.run_id
            for directory in (run_dir, archived):
                if not directory.exists():
                    continue
                try:
                    saved_state = json.loads((directory / "state.json").read_text())
                    saved_spec = saved_state["spec"]
                    saved_provenance = json.loads((directory / "gauntlet-provenance.json").read_text())
                except (OSError, ValueError, KeyError, TypeError):
                    raise AgentError(f"Missing or invalid provenance for {spec.run_id}. Use a new --run-label.") from None
                if saved_spec != asdict(spec) or saved_provenance != provenance:
                    raise AgentError(f"Inputs or configuration changed for {spec.run_id}. Use a new --run-label.")
                if directory == run_dir and not saved_state.get("finished"):
                    trace_started = any(path.is_file() and path.stat().st_size for path in (
                        directory / "conversation.jsonl", directory / "trajectory.jsonl", directory / "agent.json"))
                    if (saved_state.get("container") or saved_state.get("started_at") or saved_state.get("commands")
                            or saved_state.get("verify") or saved_state.get("error") or trace_started):
                        raise AgentError(f"API observation {spec.run_id} started but did not finish. "
                                         "Conversation resume is unavailable. Use a new --run-label.")
            if not run_dir.exists():
                if archived.exists():
                    raise AgentError(f"Only archived evidence remains for {spec.run_id}. Use a new --run-label.")
                pending.append((spec, provenance))
        for spec, provenance in pending:
            local.create(spec)
            (local.RUNS_DIR / spec.run_id / "gauntlet-provenance.json").write_text(json.dumps(provenance, indent=2))
        yield


def run_trial(run_id: str, model: str, instruction: str, endpoint: Endpoint | None = None,
              max_steps: int | None = None) -> dict:
    """Drive one trial to the end; returns a summary (steps, tokens, cached steps, finish reason)."""
    endpoint = endpoint or Endpoint.from_env()
    state = load(run_id)
    if state.finished:
        return {"run_id": run_id, "skipped": "already finished"}
    cache_context = asdict(state.spec)
    del cache_context["run_id"]
    cache_context["task_dir"] = str(Path(state.spec.task_dir).resolve())
    max_steps = max_steps or state.spec.max_commands + 10
    messages: list[dict] = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": instruction}]
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    cached = steps = nudges = 0
    reason, summary = "step limit", ""
    log = RUNS_DIR / run_id / "conversation.jsonl"
    for steps in range(1, max_steps + 1):
        try:
            body = endpoint.request_body(model, messages)
            response, hit = complete(endpoint, body, cache_context=cache_context)
        except ModelStopped as exc:
            reason = f"model stopped: {exc}"[:300]
            break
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
                args = None
            if not isinstance(args, dict):
                output = "invalid tool arguments: expected a JSON object"
            elif fn.get("name") == "finish" and not isinstance(args.get("summary"), str):
                output = "invalid tool arguments: summary must be a string"
            elif fn.get("name") == "finish":
                reason, summary, done = "finish", str(args.get("summary", ""))[:300], True
                output = "submitted"
            elif fn.get("name") == "run" and not isinstance(args.get("command"), str):
                output = "invalid tool arguments: command must be a string"
            elif fn.get("name") == "run":
                code, output = exec_command(run_id, str(args.get("command", "")))
                if code == 3:  # budget exhausted
                    reason, done = "budget exhausted", True
            else:
                output = f"unknown tool {fn.get('name')!r}"
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
            if done:
                break
        if done:
            break
    verify = finish(run_id, f"[{reason}] {summary}")
    result = {"run_id": run_id, "model": model, "steps": steps, "cached_steps": cached, "finish_reason": reason,
              "usage": usage, "reward": (verify.get("rewards") or {}).get("reward")}
    (RUNS_DIR / run_id / "agent.json").write_text(json.dumps(result, indent=1))
    return result
