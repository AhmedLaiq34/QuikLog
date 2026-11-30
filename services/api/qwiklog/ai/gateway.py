"""Local, process-shared budget and audit trail for Groq inference.

Request reservations survive crashes and cover requests with unknown outcomes.
A SQLite file must be shared by every API worker and research client on the host.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
from uuid import UUID, uuid4

import httpx

from ..errors import Problem

ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"}
# Published free-plan ceilings; the account's limits may be lower.
CEILINGS = {"RPM": 30, "RPD": 1000, "TPM": 8000, "TPD": 200000}
ROLES = {"entry", "question", "research"}
_context = ContextVar("qwiklog_model_trace", default=None)
_exchange = ContextVar("qwiklog_model_exchange", default=None)


@contextmanager
def record():
    """Collect what a call used and received, for the audit store. Nothing here is logged."""
    exchange = {}
    token = _exchange.set(exchange)
    try:
        yield exchange
    finally:
        _exchange.reset(token)


@contextmanager
def trace(shop_id=None, actor_id=None):
    trace_id = str(uuid4())
    token = _context.set((trace_id, shop_id, actor_id))
    try:
        yield trace_id
    finally:
        _context.reset(token)


@contextmanager
def _store():
    path = Path(os.getenv("QWIKLOG_GATEWAY_DB", ".local/groq-gateway.sqlite3"))
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        db = sqlite3.connect(path, timeout=5, isolation_level=None)
        try:
            db.execute("""CREATE TABLE IF NOT EXISTS calls (
                id TEXT PRIMARY KEY, model TEXT NOT NULL, started REAL NOT NULL, tokens INTEGER NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS calls_window ON calls(model,started)")
            db.execute("""CREATE TABLE IF NOT EXISTS cooldowns (
                model TEXT PRIMARY KEY, until REAL NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY, at TEXT NOT NULL, trace_id TEXT NOT NULL,
                shop_id TEXT, actor_id TEXT, event TEXT NOT NULL, fields TEXT NOT NULL)""")
            yield db
        finally:
            db.close()
    except (OSError, sqlite3.Error):
        raise Problem(503, "The local model budget and audit store is unavailable.") from None


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except ValueError:
        return None


def _event(db, name, fields):
    trace_id, shop, actor = _context.get() or (str(uuid4()), None, None)
    db.execute("INSERT INTO events(at,trace_id,shop_id,actor_id,event,fields) VALUES(?,?,?,?,?,?)",
               (datetime.now(timezone.utc).isoformat(), trace_id, _uuid(shop), _uuid(actor),
                name, json.dumps(fields, separators=(",", ":"))))


def audit(event, **fields):
    """Log operational identifiers and bounded metadata; never serialize source text."""
    if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", event):
        raise ValueError("Audit events require a static event name")
    safe = {}
    for key, value in fields.items():
        if key in {"status", "role", "reason", "model", "tool", "metric", "mode", "prompt_version"}:
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_./-]{1,96}", value):
                safe[key] = value
        elif key in {"count", "candidate_count", "revision", "latency_ms", "tokens", "http_status"}:
            if type(value) is int and value >= 0:
                safe[key] = value
        elif key in {"draft_id", "event_id", "entity_id"} and _uuid(value):
            safe[key] = _uuid(value)
        elif key == "evidence_ids" and isinstance(value, (list, tuple)):
            safe[key] = [uid for item in value[:8] if (uid := _uuid(item))]
    with _store() as db:
        _event(db, event, safe)


def model_settings():
    model = os.getenv("QWIKLOG_GROQ_MODEL", "openai/gpt-oss-20b").strip()
    if model not in MODELS:
        raise Problem(503, "Select a supported Groq free-plan text model.")
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or os.getenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "") != "1":
        raise Problem(503, "Groq requires a key from a confirmed free-plan organization.")
    return model, key


def _limits():
    values = {}
    for name, ceiling in CEILINGS.items():
        try:
            value = int(os.getenv("QWIKLOG_GROQ_" + name, str(ceiling)))
            if not 0 < value <= ceiling:
                raise ValueError
        except ValueError:
            raise Problem(503, "Set a positive local quota within Groq free-plan limits.") from None
        values[name] = value
    return values


def _limited(seconds):
    wait = max(1, math.ceil(seconds))
    problem = Problem(429, f"Groq quota is busy. Retry in {wait} seconds.")
    problem.retry_after = wait
    return problem


def _reserve(db, model, budget, limits, call_id, role):
    now = time.time()
    db.execute("BEGIN IMMEDIATE")
    db.execute("DELETE FROM calls WHERE started<=?", (now - 86400,))
    cooldown = db.execute("SELECT until FROM cooldowns WHERE model=?", (model,)).fetchone()
    wait = max(0, cooldown[0] - now) if cooldown else 0
    if budget > min(limits["TPM"], limits["TPD"]):
        _event(db, "model.denied", {"role": role, "model": model, "reason": "oversize", "tokens": budget})
        db.commit()
        raise Problem(422, "This request exceeds the local per-call token budget. Shorten the wording.")
    # Reserve before network I/O. Short-lived SQLite writer lock covers every worker.
    for window, req, tok in ((60, "RPM", "TPM"), (86400, "RPD", "TPD")):
        rows = db.execute("SELECT started,tokens FROM calls WHERE model=? AND started>? ORDER BY started",
                          (model, now - window)).fetchall()
        n, total = len(rows), sum(row[1] for row in rows)
        for started, tokens in rows:
            if n + 1 <= limits[req] and total + budget <= limits[tok]:
                break
            wait = max(wait, started + window - now)
            n -= 1
            total -= tokens
    if wait > 0:
        _event(db, "model.denied", {"role": role, "model": model, "reason": "quota"})
        db.commit()
        raise _limited(wait)
    db.execute("INSERT INTO calls VALUES(?,?,?,?)", (call_id, model, now, budget))
    _event(db, "model.request", {"role": role, "model": model, "reserved_tokens": budget, "call_id": call_id})
    db.commit()


def _retry_seconds(raw):
    try:
        seconds = float(raw)
    except (TypeError, ValueError):
        try:
            seconds = parsedate_to_datetime(raw).timestamp() - time.time()
        except (ValueError, TypeError, OverflowError):
            return 60
    return max(1, math.ceil(seconds)) if math.isfinite(seconds) and seconds < 1e9 else 60


def _depleted_until(headers):
    """Groq expresses token/request resets as durations such as 7.5s or 1h2m."""
    waits = []
    for resource in ("requests", "tokens"):
        if headers.get("x-ratelimit-remaining-" + resource) != "0":
            continue
        duration = headers.get("x-ratelimit-reset-" + resource, "")
        if not re.fullmatch(r"(?:[0-9]{1,9}(?:\.[0-9]{1,9})?(?:ms|s|m|h|d)){1,5}", duration):
            continue
        scales = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}
        waits.append(sum(float(n) * scales[u] for n, u in
                         re.findall(r"([0-9.]+)(ms|s|m|h|d)", duration)))
    return math.ceil(max(waits, default=0))


def _cooldown(model, wait):
    if wait:
        with _store() as db:
            db.execute("""INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(model)
                       DO UPDATE SET until=max(until, excluded.until)""", (model, time.time() + wait))


def completion(role, instruction, text, response_format, output_tokens):
    if role not in ROLES:
        raise ValueError("Unknown model role")
    if _context.get() is None:
        with trace():
            return completion(role, instruction, text, response_format, output_tokens)
    model, key = model_settings()
    exchange = _exchange.get()
    if exchange is None:
        exchange = {}
    exchange.update(model=model, prompt_hash=hashlib.sha256(instruction.encode()).hexdigest(),
                    schema_hash=hashlib.sha256(json.dumps(response_format, sort_keys=True).encode()).hexdigest())
    messages = [{"role": "system", "content": instruction}, {"role": "user", "content": text}]
    request = {"model": model, "temperature": 0, "max_completion_tokens": output_tokens,
               "response_format": response_format, "messages": messages}
    if model.startswith("openai/gpt-oss"):
        request["reasoning_effort"] = "low"
    estimated_input = len(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()) + 128
    call_id = str(uuid4())
    limits = _limits()
    with _store() as db:
        _reserve(db, model, estimated_input + output_tokens, limits, call_id, role)
    started = time.monotonic()
    prompt_version = hashlib.sha256((instruction + json.dumps(response_format, sort_keys=True)).encode()).hexdigest()
    fields = {"model": model, "role": role, "call_id": call_id, "prompt_version": prompt_version}
    observed = None
    try:
        response = httpx.post(ENDPOINT, headers={"Authorization": "Bearer " + key}, json=request, timeout=30.0)
        fields["http_status"] = response.status_code
        exchange["raw_output"] = response.text[:32768]  # replaced by the model's words when there are any
        wait = _depleted_until(response.headers)
        if response.status_code == 429:
            wait = max(wait, _retry_seconds(response.headers.get("Retry-After")))
        _cooldown(model, wait)
        if response.status_code == 429:
            raise _limited(wait)
        if response.status_code != 200:
            raise Problem(503, "Groq could not complete this request. Retry or use manual entry.")
        result = response.json()
        usage = result.get("usage", {})
        count = usage.get("total_tokens") if isinstance(usage, dict) else None
        if type(count) is int and count > 0:
            observed = count
            fields["tokens"] = count
        choice = result["choices"][0]
        raw = choice["message"]["content"]
        if isinstance(raw, str):
            exchange["raw_output"] = raw[:32768]  # kept even when the reply was cut off
        if choice.get("finish_reason") != "stop" or not isinstance(raw, str) or len(raw) > 32768:
            raise ValueError()
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError()
        fields["status"] = "ok"
        return obj, {"usage": usage, "provider_model": result.get("model"), "model": model}
    except httpx.RequestError:
        raise Problem(503, "Groq could not be reached. Your input can be retried.") from None
    except (ValueError, KeyError, IndexError, AttributeError, TypeError):
        raise Problem(502, "Groq returned an incomplete or invalid result.") from None
    finally:
        fields.setdefault("status", "failed")
        fields["latency_ms"] = round((time.monotonic() - started) * 1000)
        with _store() as db:
            db.execute("BEGIN IMMEDIATE")
            if observed is not None:
                db.execute("UPDATE calls SET tokens=? WHERE id=?", (observed, call_id))
            _event(db, "model.result", fields)
            db.commit()


def structured(role: str, instruction: str, text: str, schema: dict) -> dict:
    response_format = {"type": "json_schema", "json_schema":{"name": role, "strict": True, "schema": schema}}
    result, _ = completion(role, instruction, text, response_format, 1024)
    return result
