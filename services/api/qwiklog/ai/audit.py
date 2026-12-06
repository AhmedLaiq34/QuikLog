"""The record of each entry and question, kept in PostgreSQL (migrations 006 and 007).

The words are committed before the model is called, so a failed call still leaves them behind. If
they cannot be stored, the model is not called. The gateway's own SQLite log keeps metadata only.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from psycopg.types.json import Jsonb

from qwiklog.errors import Problem
from qwiklog.platform.db import session

from . import gateway


def _code_version():
    """A digest of the running package, so a record names the code that produced it."""
    package = Path(__file__).resolve().parents[1]
    digest = sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(path.relative_to(package).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:16]


CODE_VERSION = _code_version()
# The only way words are interpreted. Recorded so that older rows stay distinguishable.
MODE = "groq"


def _clean(value):
    """PostgreSQL stores no NUL characters, and a model reply may contain one."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {_clean(key): _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    return value


def _json(value):
    return None if value is None else Jsonb(_clean(value))


def args_hash(arguments: dict) -> str:
    """The digest of a tool call's arguments, as canonical JSON (sorted keys, no spaces)."""
    canonical = json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(canonical.encode()).hexdigest()


def _failure(exc):
    return exc.message if isinstance(exc, Problem) else type(exc).__name__


@contextmanager
def interpretation(cred, workflow, text, *, question_id=None):
    """Record one reading of the person's words. The caller fills parsed, issues, draft_id and steps."""
    row = uuid4()
    with session(cred, capability="audit.write") as (conn, shop, actor):
        conn.execute(
            "INSERT INTO public.interpretations (shop_id, id, actor_id, workflow, question_id, mode,"
            " input_text, code_version) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (shop, row, actor, workflow, question_id, MODE, text, CODE_VERSION))
    outcome = {}
    with gateway.record() as exchange:
        try:
            yield outcome
        except BaseException as exc:
            outcome["error"] = _failure(exc)
            raise
        finally:
            with session(cred, capability="audit.write") as (conn, shop, _):
                conn.execute(
                    "UPDATE public.interpretations SET draft_id = %s, model = %s, prompt_hash = %s,"
                    " schema_hash = %s, raw_output = %s, parsed = %s, issues = %s, status = %s, error = %s,"
                    " completed_at = statement_timestamp() WHERE shop_id = %s AND id = %s",
                    (outcome.get("draft_id"), exchange.get("model"), exchange.get("prompt_hash"),
                     exchange.get("schema_hash"), _clean(exchange.get("raw_output")), _json(outcome.get("parsed")),
                     _json(outcome.get("issues")), "failed" if "error" in outcome else "ok",
                     outcome.get("error"), shop, row))
                for number, step in enumerate(outcome.get("steps", []), 1):
                    conn.execute(
                        "INSERT INTO public.interpretation_steps (shop_id, interpretation_id, step_no, node,"
                        " input, model, prompt_hash, schema_hash, raw_output, parsed, tokens, latency_ms,"
                        " status, error, tool, args_hash)"
                        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (shop, row, number, step["node"], _clean(step.get("input")), step.get("model"),
                         step.get("prompt_hash"), step.get("schema_hash"), _clean(step.get("raw_output")),
                         _json(step.get("parsed")), step.get("tokens"), step.get("latency_ms"),
                         step["status"], _clean(step.get("error")), step.get("tool"), step.get("args_hash")))


@contextmanager
def question(cred, question_id, *, text, as_of, reply=None, selection=None):
    """Record one question turn. The caller fills the plan, SQL, evidence and disposition."""
    with session(cred, capability="audit.write") as (conn, shop, actor):
        conn.execute(
            "INSERT INTO public.questions (shop_id, id, actor_id, text, reply, selection, mode, as_of)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (shop, question_id, actor, text, reply, selection, MODE, as_of))
    turn = {}
    try:
        yield turn
    except BaseException as exc:
        turn.update(disposition="failed", error=_failure(exc))
        raise
    finally:
        with session(cred, capability="audit.write") as (conn, shop, _):
            conn.execute(
                "UPDATE public.questions SET previous_id = %s, disposition = %s, plan = %s, answer = %s,"
                " sql_text = %s, params = %s, evidence_ids = %s, error = %s, completed_at = statement_timestamp()"
                " WHERE shop_id = %s AND id = %s",
                (turn.get("previous_id"), turn.get("disposition", "failed"), _json(turn.get("plan")),
                 turn.get("answer"), turn.get("sql"), _json(turn.get("params")), _json(turn.get("evidence")),
                 turn.get("error"), shop, question_id))
