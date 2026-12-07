"""LLM client: provider adapters behind a content-addressed cache (CLAUDE.md rule 6, D12, D39).

Every call is identified by sha256(model + messages + params). The cache file `.cache/llm/<key>.json` holds the
full request and the raw response, so a run with the same seed and repository replays offline and an auditor
can read exactly what the model was asked and what it said.

Providers:
- `outbox`: on a cache miss the request is written to `.cache/llm/outbox/<key>.json` (plus a readable
  `<key>.prompt.md`) and `PendingLLMCall` is raised. Whoever plays the model (a human, or a Claude Code subagent
  in a fresh context) writes the raw response to `.cache/llm/inbox/<key>.txt`; the next run ingests it into the
  cache. The pipeline is resumable, so generation simply continues where it stopped.
- `anthropic`: the Messages API (`GAUNTLET_LLM_BASE_URL`, key from the env var named by `llm_api_key_env`).
- `openai`: any OpenAI-compatible chat completions endpoint, with `response_format={"type": "json_object"}`.
- `replay`: cache only; a miss is an error (offline demo).

The LLM only drafts: nothing it returns decides pass/fail (rule 1).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.config import Settings


class LLMError(RuntimeError):
    pass


class PendingLLMCall(LLMError):
    """The request is in the outbox and has no answer yet."""

    def __init__(self, key: str, path: Path):
        super().__init__(f"LLM call {key[:12]} is waiting for an answer: {path}")
        self.key, self.path = key, path


@dataclass(frozen=True)
class Message:
    role: str  # "user" | "assistant"
    content: str


@dataclass(frozen=True)
class LLMRequest:
    model: str
    system: str
    messages: tuple[Message, ...]
    params: dict = field(default_factory=dict)  # temperature, seed, max_tokens, purpose, ...

    def payload(self) -> dict:
        return {"model": self.model, "system": self.system,
                "messages": [{"role": m.role, "content": m.content} for m in self.messages],
                "params": self.params}

    @property
    def key(self) -> str:
        blob = json.dumps(self.payload(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def as_markdown(self) -> str:
        parts = [f"<!-- gauntlet LLM request {self.key} model={self.model} params={json.dumps(self.params, sort_keys=True)} -->",
                 "# SYSTEM", self.system]
        for m in self.messages:
            parts += [f"# {m.role.upper()}", m.content]
        return "\n\n".join(parts) + "\n"


@dataclass
class LLMResponse:
    key: str
    text: str
    cached: bool
    provider: str


class LLMCache:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.outbox = self.root / "outbox"
        self.inbox = self.root / "inbox"

    def path(self, key: str) -> Path:
        return self.root / f"{key}.json"

    def get(self, request: LLMRequest) -> dict | None:
        path = self.path(request.key)
        if not path.is_file():
            return None
        entry = json.loads(path.read_text())
        if entry.get("request") != request.payload():  # a hash collision or a hand-edited file
            raise LLMError(f"cache entry {path} does not match its request")
        return entry

    def put(self, request: LLMRequest, text: str, provider: str, meta: dict | None = None) -> dict:
        self.root.mkdir(parents=True, exist_ok=True)
        entry = {"key": request.key, "provider": provider, "request": request.payload(), "response": text,
                 "meta": meta or {}}
        tmp = self.path(request.key).with_suffix(".tmp")
        tmp.write_text(json.dumps(entry, indent=1, ensure_ascii=False) + "\n")
        tmp.replace(self.path(request.key))
        return entry

    # ----- outbox / inbox
    def post(self, request: LLMRequest) -> Path:
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)
        path = self.outbox / f"{request.key}.json"
        if not path.is_file():
            path.write_text(json.dumps(request.payload(), indent=1, ensure_ascii=False) + "\n")
            (self.outbox / f"{request.key}.prompt.md").write_text(request.as_markdown())
        return path

    def pending(self) -> list[dict]:
        if not self.outbox.is_dir():
            return []
        out = []
        for path in sorted(self.outbox.glob("*.json")):
            payload = json.loads(path.read_text())
            out.append({"key": path.stem, "model": payload["model"], "params": payload["params"],
                        "prompt": str(self.outbox / f"{path.stem}.prompt.md"),
                        "answer": str(self.inbox / f"{path.stem}.txt")})
        return out

    def prune(self, keep: set[str], repo: str | None = None) -> list[str]:
        """Remove outbox requests that the current run no longer asks for (answered ones are ingested first).
        With repo, only requests made for that repository (params["repo"]) are considered, so runs on different
        repositories never prune each other's requests."""
        self.ingest()
        removed = []
        if self.outbox.is_dir():
            for path in self.outbox.glob("*.json"):
                if repo is not None and json.loads(path.read_text()).get("params", {}).get("repo") != repo:
                    continue
                if path.stem not in keep:
                    path.unlink()
                    (self.outbox / f"{path.stem}.prompt.md").unlink(missing_ok=True)
                    removed.append(path.stem)
        return removed

    def ingest(self, provider_label: str = "outbox") -> list[str]:
        """Move answered outbox requests into the cache; return the keys ingested."""
        done = []
        if not self.inbox.is_dir():
            return done
        for answer in sorted(self.inbox.glob("*.txt")):
            key = answer.stem
            request_path = self.outbox / f"{key}.json"
            if not request_path.is_file():
                if self.path(key).is_file():  # rewritten after it was ingested: the first answer stands
                    orphaned = self.inbox / "orphaned"
                    orphaned.mkdir(exist_ok=True)
                    answer.replace(orphaned / answer.name)
                continue
            payload = json.loads(request_path.read_text())
            request = LLMRequest(payload["model"], payload["system"],
                                 tuple(Message(m["role"], m["content"]) for m in payload["messages"]),
                                 payload["params"])
            if request.key != key:
                raise LLMError(f"outbox request {request_path} does not hash to its name")
            text = answer.read_text()
            if not text.strip():
                continue
            self.put(request, text, provider_label, {"answered_by": payload["model"], "ingested_from": answer.name})
            for stale in (request_path, self.outbox / f"{key}.prompt.md", answer):
                stale.unlink(missing_ok=True)
            done.append(key)
        return done


class LLMClient:
    def __init__(self, settings: Settings | None = None, provider: str | None = None, transport=None):
        """`transport(request) -> str` replaces the network call (tests)."""
        self.settings = settings or Settings.from_env()
        self.provider = provider or self.settings.llm_provider
        self.cache = LLMCache(self.settings.cache_dir)
        self.transport = transport
        self.calls = {"cached": 0, "live": 0, "pending": 0}
        self.posted: set[str] = set()  # outbox keys this client asked for

    def complete(self, request: LLMRequest) -> LLMResponse:
        if self.settings.llm_reasoning_effort and "reasoning_effort" not in request.params:
            # part of the request (and so of the cache key): it changes what the model returns
            request = dataclasses.replace(request, params={**request.params,
                                                           "reasoning_effort": self.settings.llm_reasoning_effort})
        entry = self.cache.get(request)
        if entry is None and self.provider == "outbox":
            self.cache.ingest()
            entry = self.cache.get(request)
        if entry is not None:
            self.calls["cached"] += 1
            return LLMResponse(request.key, entry["response"], True, entry["provider"])
        if self.provider == "replay":
            raise LLMError(f"replay mode: no cached response for {request.key[:12]}")
        if self.provider == "outbox" and self.transport is None:
            path = self.cache.post(request)
            self.posted.add(request.key)
            self.calls["pending"] += 1
            raise PendingLLMCall(request.key, path)
        started = time.monotonic()
        text = self.transport(request) if self.transport else self._call(request)
        self.calls["live"] += 1
        self.cache.put(request, text, self.provider, {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                      "seconds": round(time.monotonic() - started, 1)})
        return LLMResponse(request.key, text, False, self.provider)

    # ----- network providers
    def _key(self) -> str:
        key = os.environ.get(self.settings.llm_api_key_env)
        if not key:
            raise LLMError(f"provider {self.provider!r} needs an API key in ${self.settings.llm_api_key_env}")
        return key

    def _post(self, url: str, body: dict, headers: dict) -> dict:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"content-type": "application/json", **headers})
        last: Exception | None = None
        for attempt in range(self.settings.llm_max_attempts):
            try:
                with urllib.request.urlopen(req, timeout=self.settings.llm_timeout_s) as resp:  # noqa: S310
                    return json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                detail = exc.read()[:300].decode("utf-8", "replace")
                last = LLMError(f"HTTP {exc.code}: {detail}")
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    break  # a client error will not succeed on retry
            except Exception as exc:  # noqa: BLE001 - retried, then reported
                last = exc
            if attempt + 1 < self.settings.llm_max_attempts:
                time.sleep(min(60, 5 * 2 ** attempt))
        raise LLMError(f"{self.provider} request failed: {last}")

    def _call(self, request: LLMRequest) -> str:
        p = request.params
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        if self.provider == "anthropic":
            base = (self.settings.llm_base_url or "https://api.anthropic.com").rstrip("/")
            data = self._post(f"{base}/v1/messages",
                              {"model": request.model, "system": request.system, "messages": messages,
                               "max_tokens": p.get("max_tokens", self.settings.llm_max_tokens),
                               "temperature": p.get("temperature", 0.0)},
                              {"x-api-key": self._key(), "anthropic-version": "2023-06-01"})
            return "".join(block.get("text", "") for block in data.get("content", []))
        if self.provider == "openai":
            if not self.settings.llm_base_url:
                raise LLMError("provider 'openai' needs GAUNTLET_LLM_BASE_URL")
            body = {"model": request.model, "messages": [{"role": "system", "content": request.system}] + messages,
                    "max_tokens": p.get("max_tokens", self.settings.llm_max_tokens),
                    "temperature": p.get("temperature", 0.0), "response_format": {"type": "json_object"}}
            if p.get("reasoning_effort"):
                body["reasoning_effort"] = p["reasoning_effort"]
            if "seed" in p and self.settings.llm_send_seed:
                body["seed"] = p["seed"]
            data = self._post(f"{self.settings.llm_base_url.rstrip('/')}/chat/completions", body,
                              {"authorization": f"Bearer {self._key()}"})
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":  # never cache a truncated draft
                raise LLMError(f"{request.model} stopped at the token limit ({data.get('usage')}); raise "
                               "GAUNTLET_LLM_MAX_TOKENS or lower GAUNTLET_LLM_REASONING_EFFORT")
            return choice["message"]["content"]
        raise LLMError(f"unknown LLM provider {self.provider!r}")


def parse_json_object(text: str, *, allow_string_repair: bool = False) -> dict:
    """V1: strict JSON with an optional surrounding fence. V2 optionally preserves malformed string escapes."""
    body = text.strip()
    if body.startswith("```"):
        first_newline = body.find("\n")
        body = body[first_newline + 1:] if first_newline != -1 else ""
        if body.rstrip().endswith("```"):
            body = body.rstrip()[:-3]
    try:
        value = json.loads(body)
    except json.JSONDecodeError:
        if not allow_string_repair:
            raise
        # Preserve literal string contents for two common JSON transport defects only:
        # raw control characters and backslashes that are not valid JSON escapes.
        # Never infer missing quotes/braces, append code, remove prose or repair truncation.
        out, inside, i = [], False, 0
        while i < len(body):
            c = body[i]
            if c == '"':
                inside = not inside
            if inside and c == "\\":
                next_char = body[i + 1:i + 2]
                unicode_ok = (next_char == "u" and len(body[i + 2:i + 6]) == 4
                              and all(v in "0123456789abcdefABCDEF" for v in body[i + 2:i + 6]))
                if next_char and (next_char in '"\\/bfnrt' or unicode_ok):
                    count = 6 if unicode_ok else 2
                    out.append(body[i:i + count]); i += count; continue
                out.append("\\\\"); i += 1; continue
            if inside and ord(c) < 32:
                out.append(json.dumps(c)[1:-1])
            else:
                out.append(c)
            i += 1
        value = json.loads("".join(out))
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value
