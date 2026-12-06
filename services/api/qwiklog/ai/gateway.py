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
DEFAULT_MODEL = "qwen/qwen3.8-27b"  # ADR 001
MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "openai/gpt-oss-safeguard-20b", DEFAULT_MODEL}
# Published free-plan ceilings; the account's limits may be lower.
CEILINGS = {"RPM": 30, "RPD": 1000, "TPM": 8000, "TPD": 200000}
# The shop's own allowances, beneath the account's limits. Each can be set higher or lower.
ALLOWANCES = {"QWIKLOG_SHOP_DAILY_TOKENS": 100_000, "QWIKLOG_ACTOR_RPM": 10,
              "QWIKLOG_RESEARCH_DAILY_TOKENS": 50_000}
# Output tokens per minute, which this account enforces on one model only (ADR 001). Groq counts a
# request's whole output cap when it starts and the tokens actually written once it finishes.
OUTPUT_CEILINGS = {DEFAULT_MODEL: 1000}
# Bytes of request per input token, on the safe side: measured requests ran 4 to 8 (ADR 001).
BYTES_PER_TOKEN = 3.5
# gpt-oss writes its reasoning within the reply limit, so each of its replies gets this much more.
REASONING_ROOM = {"entry": 350, "numbers": 350, "review": 350, "question": 280, "clarify": 280, "ask_step": 350,
                  "ask_reply": 280}
ROLES = {"entry", "numbers", "question", "research", "review", "clarify", "ask_step", "ask_reply"}
# Each role may run on its own model (Task G, G2). Unset, a role uses its own default, else QWIKLOG_GROQ_MODEL.
ROLE_MODEL_ENV = {role: "QWIKLOG_GROQ_MODEL_" + role.upper() for role in ROLES}
# The Ask roles default to gpt-oss-20b (the owner, 4 December 2026; provisional until the Phase 4 gate), so the
# global setting cannot move the agent onto Qwen, which may write only 1,000 output tokens a minute.
ROLE_DEFAULT: dict[str, str] = {"ask_step": "openai/gpt-oss-20b", "ask_reply": "openai/gpt-oss-20b"}
_context = ContextVar("qwiklog_model_trace", default=None)
_exchange = ContextVar("qwiklog_model_exchange", default=None)


@contextmanager
def record(*, share=False):
    """Collect what a call used and received, for the audit store. Nothing here is logged.
    A call that was sent also leaves latency_ms, and tokens when Groq reported them.
    A record inside another hides its calls from the outer one, unless it shares them."""
    outer = _exchange.get()
    exchange = {}
    token = _exchange.set(exchange)
    try:
        yield exchange
    finally:
        _exchange.reset(token)
        if share and outer is not None:
            outer.update(exchange)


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
                id TEXT PRIMARY KEY, model TEXT NOT NULL, started REAL NOT NULL, tokens INTEGER NOT NULL,
                output INTEGER NOT NULL DEFAULT 0, shop TEXT, actor TEXT,
                charge TEXT NOT NULL DEFAULT 'product')""")
            columns = {column[1] for column in db.execute("PRAGMA table_info(calls)")}
            for column, definition in (("output", "INTEGER NOT NULL DEFAULT 0"), ("shop", "TEXT"),
                                       ("actor", "TEXT"), ("charge", "TEXT NOT NULL DEFAULT 'product'")):
                if column not in columns:  # a store made by earlier code
                    db.execute(f"ALTER TABLE calls ADD COLUMN {column} {definition}")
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


def model_name(role=None):
    """The role's own setting; else the role's default (ROLE_DEFAULT); else QWIKLOG_GROQ_MODEL; else
    DEFAULT_MODEL. No role means the global model (research code and tests that name none)."""
    if role is not None:
        if role not in ROLES:
            raise ValueError("Unknown model role")
        own = os.getenv(ROLE_MODEL_ENV[role], "").strip()
        if own:
            return own
        if role in ROLE_DEFAULT:
            return ROLE_DEFAULT[role]
    return os.getenv("QWIKLOG_GROQ_MODEL", DEFAULT_MODEL).strip()


def _reasoning_room(role, model):
    return REASONING_ROOM.get(role, 0) if model.startswith("openai/gpt-oss") else 0


def model_settings(role=None):
    model = model_name(role)
    if model not in MODELS:
        raise Problem(503, "Select a supported Groq free-plan text model.")
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or os.getenv("QWIKLOG_GROQ_FREE_PLAN_CONFIRMED", "") != "1":
        raise Problem(503, "The language model is not set up, so nothing was read. Add a key from a "
                           "confirmed Groq Free-plan organization (see the README).")
    return model, key


def _limits(model):
    values = {}
    ceilings = dict(CEILINGS)
    if model in OUTPUT_CEILINGS:
        ceilings["OTPM"] = OUTPUT_CEILINGS[model]
    for name, ceiling in ceilings.items():
        try:
            value = int(os.getenv("QWIKLOG_GROQ_" + name, str(ceiling)))
            if not 0 < value <= ceiling:
                raise ValueError
        except ValueError:
            raise Problem(503, "Set a positive local quota within Groq free-plan limits.") from None
        values[name] = value
    return values


def _limited(seconds, message=None):
    wait = max(1, math.ceil(seconds))
    if message is None:
        message = (f"Groq quota is busy. Retry in {wait} seconds." if wait <= 3600 else
                   f"Today's Groq quota is used up. Try again in about {math.ceil(wait / 3600)} hours.")
    problem = Problem(429, message)
    problem.retry_after = wait
    return problem


def _allowances():
    values = {}
    for name, default in ALLOWANCES.items():
        try:
            values[name] = int(os.getenv(name, str(default)))
            if values[name] <= 0:
                raise ValueError
        except ValueError:
            raise Problem(503, f"Set {name} to a positive whole number.") from None
    return values


def _charge(role):
    """Which allowance a call counts against. Evaluation runs set QWIKLOG_BUDGET=research."""
    budget = os.getenv("QWIKLOG_BUDGET", "product")
    if budget not in ("product", "research"):
        raise Problem(503, "Set QWIKLOG_BUDGET to product or research.")
    return "research" if role == "research" else budget


def _reserve(db, model, input_tokens, output_tokens, limits, call_id, role):
    now = time.time()
    budget = input_tokens + output_tokens
    _, shop, actor = _context.get()
    shop, actor, charge = _uuid(shop), _uuid(actor), _charge(role)
    allowances = _allowances()
    db.execute("BEGIN IMMEDIATE")
    db.execute("DELETE FROM calls WHERE started<=?", (now - 86400,))
    if budget > min(limits["TPM"], limits["TPD"]):
        _event(db, "model.denied", {"role": role, "model": model, "reason": "oversize", "tokens": budget})
        db.commit()
        raise Problem(422, "This request exceeds the local per-call token budget. Shorten the wording.")
    cooldown = db.execute("SELECT until FROM cooldowns WHERE model=?", (model,)).fetchone()
    wait, reason, message = (max(0, cooldown[0] - now) if cooldown else 0), "quota", None

    # (window seconds, limit, what this call adds, column counted, whose calls, reason, message)
    account = ("model=?", (model,))
    checks = [(60, limits["RPM"], 1, "1", account, "quota", None),
              (86400, limits["RPD"], 1, "1", account, "quota", None),
              (60, limits["TPM"], budget, "tokens", account, "quota", None),
              (86400, limits["TPD"], budget, "tokens", account, "quota", None)]
    if "OTPM" in limits:
        checks.append((60, limits["OTPM"], output_tokens, "output", account, "quota", None))
    if charge == "research":
        checks.append((86400, allowances["QWIKLOG_RESEARCH_DAILY_TOKENS"], budget, "tokens",
                       ("charge=?", ("research",)), "research_budget",
                       "Today's research and evaluation allowance is used up."))
    elif shop:
        checks.append((86400, allowances["QWIKLOG_SHOP_DAILY_TOKENS"], budget, "tokens",
                       ("shop=? AND charge='product'", (shop,)), "shop_allowance",
                       "This shop has used today's model allowance. Try again later."))
    if actor:
        checks.append((60, allowances["QWIKLOG_ACTOR_RPM"], 1, "1", ("actor=?", (actor,)), "actor_rate",
                       "You have sent too many requests in a minute. Wait a moment and try again."))

    # Reserve before network I/O. Short-lived SQLite writer lock covers every worker.
    for window, limit, units, column, (whose, params), why, said in checks:
        rows = db.execute(f"SELECT started,{column} FROM calls WHERE {whose} AND started>? ORDER BY started",
                          (*params, now - window)).fetchall()
        total = sum(row[1] for row in rows)
        blocked = window if units > limit else 0  # more than the whole allowance never fits
        for started, spent in rows:
            if blocked or total + units <= limit:
                break
            if total - spent + units <= limit:
                blocked = started + window - now
            total -= spent
        if blocked > wait:
            wait, reason, message = blocked, why, said
    if wait > 0:
        _event(db, "model.denied", {"role": role, "model": model, "reason": reason})
        db.commit()
        raise _limited(wait, message)
    db.execute("INSERT INTO calls(id,model,started,tokens,output,shop,actor,charge) VALUES(?,?,?,?,?,?,?,?)",
               (call_id, model, now, budget, output_tokens, shop, actor, charge))
    _event(db, "model.request", {"role": role, "model": model, "reserved_tokens": budget,
                                 "reserved_output_tokens": output_tokens, "call_id": call_id})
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


class InvalidReply(Exception):
    """Groq refused the model's reply as invalid (HTTP 400 with one of these codes). Not a ValueError."""
    CODES = ("json_validate_failed", "tool_use_failed", "output_parse_failed")

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class _Rejected(Exception):
    """The reply parsed but the caller's `check` refused its shape."""


_INVALID = "Groq returned an incomplete or invalid result."
# usage fields recorded when Groq reports them: cached input (not counted by Groq's limits, if real) and
# the reasoning a gpt-oss model wrote inside its reply limit.
_USAGE_DETAILS = {"cached_tokens": ("prompt_tokens_details", "cached_tokens"),
                  "reasoning_tokens": ("completion_tokens_details", "reasoning_tokens")}


def completion(role, instruction, text, response_format, output_tokens, *, check=None):
    """One model call with one system and one user message. `check`, if given, takes the parsed reply and raises
    ValueError (pydantic's ValidationError is one) when its shape is wrong. It runs on Qwen only (JSON-object
    mode); other models are strict and the caller validates anyway. A refused or wrong-shaped Qwen reply is
    asked for once more, with the reason; if the second reply is still the wrong shape it is returned, so the
    caller's own validation gives its specific message. A reply Groq refused twice, or once on another model,
    is a 502."""
    messages = [{"role": "system", "content": instruction}, {"role": "user", "content": text}]
    return chat(role, messages, output_tokens, response_format=response_format, check=check)


def chat(role, messages, output_tokens, *, response_format=None, tools=None, check=None, raise_refused=False):
    """The general call (Task G, G3): a message history, and exactly one of `response_format` and `tools`.

    messages[0] is the system message. With response_format the result is (parsed JSON object, meta), exactly
    as `completion`. With tools, tool_choice is "required" and no response_format is sent on any model; the
    result is ({"content": str | None, "tool_calls": [...]}, meta). A Groq refusal of a tool step raises
    InvalidReply to the caller, with no re-ask and no 502. meta = {"usage", "provider_model", "model", "role"}.
    `raise_refused` makes a refused JSON reply raise InvalidReply too, in place of the 502, for a caller that
    counts it as a failed attempt of its own (the Ask reply)."""
    if role not in ROLES:
        raise ValueError("Unknown model role")
    if (response_format is None) == (tools is None):
        raise ValueError("Give exactly one of response_format and tools")
    _check_messages(messages)
    if role != "research" and not _uuid((_context.get() or (None, None, None))[1]):
        # Every shop call counts against that shop's allowance, so none may go uncounted.
        raise Problem(503, "This model call does not name its shop, so it was refused.")
    if _context.get() is None:
        with trace():
            return chat(role, messages, output_tokens, response_format=response_format, tools=tools, check=check,
                        raise_refused=raise_refused)
    if tools is not None:
        return _attempt(role, messages, None, tools, output_tokens, None)
    try:
        return _attempt(role, messages, response_format, None, output_tokens, check)
    except (InvalidReply, _Rejected) as err:
        if not (model_name(role).startswith("qwen/") and response_format.get("type") == "json_schema"):
            if raise_refused and isinstance(err, InvalidReply):
                raise
            raise Problem(502, _INVALID) from None
        reason = " ".join(str(err).split())[:300]
    note = f"\n\nYour previous reply was rejected: {reason}. Reply again with JSON matching the schema."
    again = [{**messages[0], "content": messages[0]["content"] + note}, *messages[1:]]
    try:
        return _attempt(role, again, response_format, None, output_tokens, check, final=True)
    except InvalidReply:
        if raise_refused:
            raise
        raise Problem(502, _INVALID) from None


def _check_messages(messages):
    """system first; user, assistant and tool after it; a tool message answers a call the assistant made."""
    if not messages or not isinstance(messages[0], dict) or messages[0].get("role") != "system":
        raise ValueError("The first message must be the system message")
    calls = set()
    for message in messages[1:]:
        role = message.get("role") if isinstance(message, dict) else None
        if role == "assistant":
            calls = {call.get("id") for call in message.get("tool_calls") or []}
        elif role == "tool":
            if message.get("tool_call_id") not in calls:
                raise ValueError("A tool message must answer a tool call of the assistant message before it")
        elif role != "user":
            raise ValueError("Messages after the first are user, assistant or tool messages")


def _hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _attempt(role, messages, response_format, tools, output_tokens, check, final=False):
    model, key = model_settings(role)
    instruction = messages[0]["content"]
    original_format = response_format
    json_mode = (response_format is not None and model.startswith("qwen/")
                 and response_format.get("type") == "json_schema")
    if json_mode:
        # Qwen's strict mode is refused by Groq on ~18% of calls (Dec 2026); JSON-object mode with code checking the shape was not. Remove when strict mode is reliable again.
        schema = response_format["json_schema"]["schema"]
        instruction += ("\n\nReply with one JSON object only, no other text. It must match this JSON Schema exactly:\n"
                        + json.dumps(schema, ensure_ascii=False, separators=(",", ":")))
        response_format = {"type": "json_object"}
    shape = json.dumps(tools if tools is not None else original_format, sort_keys=True)
    exchange = _exchange.get()
    if exchange is None:
        exchange = {}
    for field in ("tokens", "latency_ms", *_USAGE_DETAILS):  # not "key": that is the API key
        exchange.pop(field, None)  # never an earlier call's figures
    exchange.update(model=model, prompt_hash=_hash(instruction), schema_hash=_hash(shape))
    limits = _limits(model)
    if role == "numbers":  # its cap is sized for the reply alone, whichever model reads it
        output_tokens += _reasoning_room(role, model)
    output_tokens = min(output_tokens, limits.get("OTPM", output_tokens))
    sent = [{**messages[0], "content": instruction}, *messages[1:]]
    request = {"model": model, "temperature": 0, "max_completion_tokens": output_tokens}
    if tools is not None:
        request.update(messages=sent, tools=tools, tool_choice="required")
    else:
        request.update(response_format=response_format, messages=sent)
    if model.startswith("openai/gpt-oss"):
        request["reasoning_effort"] = "low"
    request_bytes = len(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode())
    estimated_input = math.ceil(request_bytes / BYTES_PER_TOKEN) + 64
    call_id = str(uuid4())
    with _store() as db:
        _reserve(db, model, estimated_input, output_tokens, limits, call_id, role)
    started = time.monotonic()
    # The gateway log's prompt version names the model too; the audit's prompt_hash stays the instruction's.
    prompt_version = _hash(model + "\n" + instruction + shape)
    fields = {"model": model, "role": role, "call_id": call_id, "prompt_version": prompt_version}
    observed = written = None
    try:
        response = httpx.post(ENDPOINT, headers={"Authorization": "Bearer " + key}, json=request, timeout=30.0)
        fields["http_status"] = response.status_code
        exchange["raw_output"] = response.text[:32768]  # replaced by the model's words when there are any
        for header, field in (("x-ratelimit-limit-tokens", "limit_tokens"),
                              ("x-ratelimit-remaining-tokens", "remaining_tokens"),
                              ("x-ratelimit-limit-requests", "limit_requests"),
                              ("x-ratelimit-remaining-requests", "remaining_requests")):
            if (observed_limit := response.headers.get(header, "")).isdecimal():
                fields[field] = int(observed_limit)
        if response.status_code != 200:
            observed = written = 0  # refused or failed before writing: it counts as a request only
        if response.status_code in (413, 429) and "Request too large" in response.text:
            raise Problem(503, "Groq refused this request as larger than the account's per-minute limit. "
                               "Retrying will not help.")
        wait = _depleted_until(response.headers)
        if response.status_code == 429:
            wait = max(wait, _retry_seconds(response.headers.get("Retry-After")))
        _cooldown(model, wait)
        if response.status_code == 429:
            raise _limited(wait)
        if response.status_code in (401, 403):
            raise Problem(503, "Groq refused the model key, so nothing was read. Check the key (see the README).")
        if response.status_code == 400:
            try:
                code = response.json()["error"]["code"]
            except (ValueError, KeyError, TypeError):
                code = None
            if code in InvalidReply.CODES:
                raise InvalidReply(code)
        if response.status_code != 200:
            raise Problem(503, "Groq could not complete this request. Your words are kept. Try again.")
        result = response.json()
        usage = result.get("usage", {})
        count = usage.get("total_tokens") if isinstance(usage, dict) else None
        if type(count) is int and count > 0:
            observed = count
            fields["tokens"] = count
            for part in ("prompt_tokens", "completion_tokens"):
                if type(usage.get(part)) is int and usage[part] >= 0:
                    fields[part] = usage[part]
            written = fields.get("completion_tokens")
            # Measured only (3A, A2): whether cached input is real decides the capacity figure. Quota counting
            # is unchanged.
            for part, (details, name) in _USAGE_DETAILS.items():
                found = usage.get(details)
                value = found.get(name) if isinstance(found, dict) else None
                if type(value) is int and value >= 0:
                    fields[part] = exchange[part] = value
        choice = result["choices"][0]
        finish = choice.get("finish_reason")
        if finish in ("stop", "length", "tool_calls", "content_filter"):
            fields["finish_reason"] = finish
        message = choice["message"]
        meta = {"usage": usage, "provider_model": result.get("model"), "model": model, "role": role}
        if tools is not None:
            exchange["raw_output"] = json.dumps(message, ensure_ascii=False)[:32768]
            if finish == "length":
                raise Problem(422, "The model's step was cut off.")
            content, calls = message.get("content"), message.get("tool_calls") or []
            if finish not in ("tool_calls", "stop") or not (content is None or isinstance(content, str)):
                raise ValueError()
            for item in calls:
                function = item["function"]
                if not (isinstance(item.get("id"), str) and isinstance(function.get("name"), str)
                        and isinstance(function.get("arguments"), str)):
                    raise ValueError()
            fields["status"] = "ok"
            return {"content": content, "tool_calls": [{"id": item["id"], "type": "function",
                                                        "function": {"name": item["function"]["name"],
                                                                     "arguments": item["function"]["arguments"]}}
                                                       for item in calls]}, meta
        raw = message["content"]
        if isinstance(raw, str):
            exchange["raw_output"] = raw[:32768]  # kept even when the reply was cut off
        if finish == "length":
            raise Problem(422, "This is too long to read in one go on the current model limit. "
                               "Split it into smaller entries.")
        if finish != "stop" or not isinstance(raw, str) or len(raw) > 32768:
            raise ValueError()
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError()
        if json_mode and check is not None and not final:
            try:
                check(obj)
            except ValueError as err:
                raise _Rejected(str(err)) from None
        fields["status"] = "ok"
        return obj, meta
    except httpx.RequestError:
        raise Problem(503, "Groq could not be reached. Your input can be retried.") from None
    except (ValueError, KeyError, IndexError, AttributeError, TypeError):
        raise Problem(502, "Groq returned an incomplete or invalid result.") from None
    finally:
        fields.setdefault("status", "failed")
        fields["latency_ms"] = round((time.monotonic() - started) * 1000)
        exchange.update({key: fields[key] for key in ("tokens", "latency_ms") if key in fields})
        with _store() as db:
            db.execute("BEGIN IMMEDIATE")
            if observed is not None:
                db.execute("UPDATE calls SET tokens=? WHERE id=?", (observed, call_id))
            if written is not None:
                db.execute("UPDATE calls SET output=? WHERE id=?", (written, call_id))
            _event(db, "model.result", fields)
            db.commit()


def request_room(role: str, output_tokens: int) -> int:
    """The most bytes a request of this role may have, with this output cap, before the local per-call budget
    (the smaller of the minute and day token limits) refuses it with 422. The Ask loop shortens its history to
    fit. Uses the gateway's own estimate (BYTES_PER_TOKEN, plus 64 tokens)."""
    model = model_name(role)
    limits = _limits(model)
    if role == "numbers":
        output_tokens += _reasoning_room(role, model)
    output_tokens = min(output_tokens, limits.get("OTPM", output_tokens))
    return max(0, math.floor((min(limits["TPM"], limits["TPD"]) - output_tokens - 64) * BYTES_PER_TOKEN))


def output_cap(role: str, text: str, model: str, lines: int = 1) -> int:
    """The most a reply may write, for the shopkeeper's words `text`. Kept close to need, because the
    cap counts against the output limit when a request starts. Measured on Qwen on 1 December 2026: an
    entry reading wrote 127 to 247 tokens for one or two items, and a question under 40. The gpt-oss
    room is not measured against these caps. The number reader sizes its own."""
    room = _reasoning_room(role, model)
    if role in ("question", "clarify", "ask_reply"):
        return 120 + room
    if role == "ask_step":
        return 350 + room
    if role == "review":
        # Labels and numbers per item, whatever the words' length (measured: 94 for one item, 145 for
        # two). It shares a minute's output limit with the reading before it.
        return min(1000, 120 + 70 * max(1, lines) + room)
    items = len(re.findall(r"\baur\b|\band\b|اور|[,،]", text, re.IGNORECASE))
    # The entry reply lists search words for each name, so it and each of its items need more.
    return min(1000, 250 + room + len(text) + 80 * items)


def structured(role: str, instruction: str, text: str, schema: dict, *, check=None) -> dict:
    response_format = {"type": "json_schema", "json_schema":{"name": role, "strict": True, "schema": schema}}
    result, _ = completion(role, instruction, text, response_format, output_cap(role, text, model_name(role)),
                           check=check)
    return result
