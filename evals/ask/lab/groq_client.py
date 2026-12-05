"""A small Groq chat client for the lab: second account, paced per model, every exchange saved, replayable.

Modes (env ASKLAB_MODE):
  live    call Groq with GROQ_API_KEY_2 (needs ASKLAB_LIVE=yes as well, so nothing calls Groq by accident)
  replay  answer from saved exchanges only (re-scoring); a request with no saved reply is an error
  stub    answer with a function given in code (offline plumbing checks)
The key is read from the environment and never printed or saved.
"""
import hashlib
import json
import os
import time
from collections import deque
from pathlib import Path

import httpx

URL = "https://api.groq.com/openai/v1/chat/completions"
HERE = Path(__file__).resolve().parent
STORE = HERE / "runs" / "exchanges.jsonl"
# The account's text models on 3 Dec 2026 (GET /models): qwen3.8-27b, gpt-oss-20b, gpt-oss-120b, allam-2-7b.
# llama-3.3-70b-versatile is not available to it (HTTP 404). gpt-oss-120b runs only as a reference point.
MODELS = {"qwen": "qwen/qwen3.8-27b", "oss20": "openai/gpt-oss-20b", "oss120": "openai/gpt-oss-120b"}
STRICT = {"qwen/qwen3.8-27b", "openai/gpt-oss-20b", "openai/gpt-oss-120b"}  # Groq strict json_schema
TPM = int(os.environ.get("ASKLAB_TPM", "7000"))       # stay under each model's tokens a minute
RPM = int(os.environ.get("ASKLAB_RPM", "25"))
STUB = None                                            # set by offline checks: f(request) -> message dict


class CallFailed(Exception):
    pass


class InvalidReply(CallFailed):
    """Groq refused the model's own reply (HTTP 400 json_validate_failed, tool_use_failed or output_parse_failed): the model made an
    invalid step. The agent loop counts it and asks again; a single-call step records it as a failure."""


def nullable_as_anyof(node):
    """Write {"type": [T, "null"]} as {"anyOf": [{"type": T}, {"type": "null"}]}, the form pydantic writes and the
    product uses. Measured 3 Dec 2026: with the list form Qwen's strict JSON failed 4 of 8 calls; with anyOf 1 of 8."""
    if isinstance(node, list):
        return [nullable_as_anyof(x) for x in node]
    if not isinstance(node, dict):
        return node
    node = {k: nullable_as_anyof(v) for k, v in node.items()}
    kind = node.get("type")
    if isinstance(kind, list) and "null" in kind:
        other = [t for t in kind if t != "null"][0]
        rest = {k: v for k, v in node.items() if k not in ("type", "description")}
        if "enum" in rest:
            rest["enum"] = [e for e in rest["enum"] if e is not None]
        out = {"anyOf": [{"type": other, **rest}, {"type": "null"}]}
        if "description" in node:
            out["description"] = node["description"]
        return out
    return node


def _optional_nulls(node):
    """For native tools: only fields that cannot be null are required (Groq validates tool arguments)."""
    if isinstance(node, list):
        return [_optional_nulls(x) for x in node]
    if not isinstance(node, dict):
        return node
    node = {k: _optional_nulls(v) for k, v in node.items()}
    if node.get("type") == "object" and "properties" in node:
        node["required"] = [k for k, v in node["properties"].items()
                            if not (isinstance(v, dict) and {"type": "null"} in v.get("anyOf", []))]
    return node


def _key(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _saved():
    found = {}
    if STORE.exists():
        for line in STORE.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("message") is not None:
                found[row["key"]] = row
    return found


_windows = {}


def _pace(model, tokens):
    window = _windows.setdefault(model, deque())
    while True:
        now = time.time()
        while window and now - window[0][0] > 60:
            window.popleft()
        used = sum(t for _, t in window)
        if (used + tokens <= TPM or not window) and len(window) < RPM:
            return
        time.sleep(max(1.0, 60 - (now - window[0][0]) + 0.5))


def chat(model, messages, *, tools=None, tool_choice=None, schema=None, max_tokens=800, tag="", schema_name="reply",
         mode=None):
    """One chat completion. Returns (message dict, usage dict, seconds)."""
    model = MODELS.get(model, model)
    request = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": max_tokens}
    if tools:
        request["tools"] = [{"type": "function", "function": {
            **t, "parameters": _optional_nulls(nullable_as_anyof(t["parameters"]))}} for t in tools]
        request["tool_choice"] = tool_choice or "auto"
    if schema:
        schema = nullable_as_anyof(schema)
    strict = mode == "strict" or (mode is None and model in STRICT
                                  and model not in os.environ.get("ASKLAB_NO_STRICT", "").split(","))
    if schema and strict:
        # Named "reply": named "step", gpt-oss took it for a tool and Groq refused ("Tool choice is none").
        request["response_format"] = {"type": "json_schema",
                                      "json_schema": {"name": schema_name, "strict": True, "schema": schema}}
    elif schema:
        # Groq has no strict mode for this model: JSON object mode, with the schema stated in the instructions.
        # Code validates the reply's shape either way, so a reply that does not fit is an invalid step.
        request["response_format"] = {"type": "json_object"}
        note = "\n\nReply with one JSON object only, matching this JSON Schema:\n" + json.dumps(schema)
        request["messages"] = [{**messages[0], "content": messages[0]["content"] + note}, *messages[1:]]
    if model.startswith("openai/gpt-oss"):
        request["reasoning_effort"] = "low"
    key = _key(request)
    mode = os.environ.get("ASKLAB_MODE", "stub")
    if mode == "stub":
        if STUB is None:
            raise CallFailed("stub mode without a stub")
        return STUB(request), {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}, 0.0
    if mode == "replay":
        row = _saved().get(key)
        if row is None:
            raise CallFailed("no saved reply for this request")
        return row["message"], row["usage"], row["seconds"]
    if mode != "live" or os.environ.get("ASKLAB_LIVE") != "yes":
        raise CallFailed("live calls need ASKLAB_MODE=live and ASKLAB_LIVE=yes")
    secret = os.environ.get("GROQ_API_KEY_2", "").strip()
    if not secret:
        raise CallFailed("GROQ_API_KEY_2 is not set")
    estimate = len(json.dumps(request, ensure_ascii=False).encode()) // 3 + max_tokens
    for attempt in range(6):
        _pace(model, estimate)
        started = time.time()
        try:
            response = httpx.post(URL, headers={"Authorization": "Bearer " + secret}, json=request, timeout=60)
        except httpx.HTTPError as e:
            if attempt == 5:
                raise CallFailed(f"network: {type(e).__name__}") from None
            time.sleep(5)
            continue
        seconds = time.time() - started
        if response.status_code == 429:
            wait = response.headers.get("retry-after", "20")
            try:
                wait = float(wait)
            except ValueError:
                wait = 20.0
            if wait > 900:
                raise CallFailed(f"daily limit reached on {model}; retry after {int(wait)} s")
            time.sleep(wait + 1)
            continue
        if response.status_code != 200:
            body = response.text[:600]
            _record(key, request, tag, None, None, seconds, error=f"HTTP {response.status_code}: {body}")
            if response.status_code == 400 and any(c in body for c in ("json_validate_failed", "tool_use_failed", "output_parse_failed")):
                raise InvalidReply(body)
            raise CallFailed(f"HTTP {response.status_code}: {body}")
        data = response.json()
        usage = data.get("usage", {})
        _windows[model].append((time.time(), usage.get("total_tokens", estimate)))
        message = data["choices"][0]["message"]
        message["finish_reason"] = data["choices"][0].get("finish_reason")
        _record(key, request, tag, message, usage, seconds)
        return message, usage, seconds
    raise CallFailed("too many retries")


def _record(key, request, tag, message, usage, seconds, error=None):
    STORE.parent.mkdir(exist_ok=True)
    with STORE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "tag": tag, "time": time.time(), "request": request, "message": message,
                            "usage": usage, "seconds": seconds, "error": error}, ensure_ascii=False) + "\n")
