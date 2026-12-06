"""Migration 011: Ask's steps in the audit (Task G, G4b). No model call."""

from datetime import date
from hashlib import sha256
import os
from uuid import uuid4

import psycopg
import pytest

from qwiklog import readiness
from qwiklog.ai import audit
from qwiklog.platform import manage
from qwiklog.platform.db import session

ARGS = {"kind": "party", "search_words": ["Aslam", "اسلم"]}
STEPS = [
    {"node": "ask_step", "tool": "find_records", "args_hash": audit.args_hash(ARGS), "status": "ok",
     "raw_output": '{"tool_calls": []}', "parsed": {"call": 1, "tool": "find_records"}},
    {"node": "ask_tool", "tool": "find_records", "args_hash": audit.args_hash(ARGS), "status": "ok",
     "input": '{"kind": "party", "search_words": ["Aslam"]}', "raw_output": "r1: Aslam (customer, exact match)",
     "parsed": {"labels": ["r1"], "rows": 1}},
    {"node": "ask_finish", "tool": "finish", "args_hash": audit.args_hash({"status": "answered"}), "status": "ok",
     "input": '{"status": "answered"}', "parsed": {"status": "answered", "labels": ["f1"], "set_status": "answered"}},
    {"node": "ask_reply", "status": "ok", "input": "the material", "raw_output": '{"reply": "x"}',
     "parsed": {"attempt": 1}},
    {"node": "ask_guard", "status": "ok", "parsed": {"problems": []}},
]


def record(token, steps):
    question = ask(token, "answered")
    with audit.interpretation(token, "question", "Aslam se kitne lene hain?", question_id=question) as outcome:
        outcome["steps"] = steps


def stored(token):
    with session(token, capability="shop.read") as (conn, _, _):
        return conn.execute("SELECT step_no, node, tool, args_hash, input, raw_output, parsed "
                            "FROM interpretation_steps ORDER BY step_no").fetchall()


def test_an_ask_step_is_stored_with_its_tool_and_hash(disposable_database, tenants):
    token = tenants[0].token
    record(token, STEPS)
    rows = stored(token)
    assert [row["step_no"] for row in rows] == [1, 2, 3, 4, 5]
    assert [row["node"] for row in rows] == [step["node"] for step in STEPS]
    assert [row["tool"] for row in rows] == ["find_records", "find_records", "finish", None, None]
    expected = sha256('{"kind":"party","search_words":["Aslam","اسلم"]}'.encode()).hexdigest()
    assert rows[0]["args_hash"] == rows[1]["args_hash"] == expected
    assert rows[3]["args_hash"] is None


@pytest.mark.parametrize("bad", [{"node": "ask_other"}, {"args_hash": "xyz"}, {"tool": ""}])
def test_an_unknown_node_or_a_bad_hash_is_refused(disposable_database, tenants, bad):
    with pytest.raises(psycopg.errors.CheckViolation):
        record(tenants[0].token, [{**STEPS[0], **bad}])


def ask(token, disposition):
    question = uuid4()
    with audit.question(token, question, text="Aslam?", as_of=date(2026, 12, 6)) as turn:
        turn["disposition"] = disposition
    return question


def test_the_new_dispositions_are_accepted(disposable_database, tenants):
    token = tenants[0].token
    for disposition in ("answered_unverified", "refused", "answered", "clarify"):
        ask(token, disposition)
    with pytest.raises(psycopg.errors.CheckViolation):
        ask(token, "invented")
    with session(token, capability="shop.read") as (conn, _, _):
        assert {row["disposition"] for row in conn.execute("SELECT disposition FROM questions")} == {
            "answered_unverified", "refused", "answered", "clarify", "pending"}     # the refused update left it pending


def test_ask_steps_are_private_to_their_shop(disposable_database, tenants):
    first, second = tenants
    record(first.token, STEPS)
    assert stored(second.token) == []
    with session(second.token, capability="audit.write") as (conn, _, _):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("INSERT INTO public.interpretations (shop_id, id, actor_id, workflow, mode, input_text,"
                         " code_version) VALUES (%s, %s, %s, 'entry', 'groq', 'x', 'v')",
                         (first.shop, uuid4(), first.actor))


def test_purge_clears_ask_inputs_and_tool_results_only(disposable_database, tenants):
    token = tenants[0].token
    record(token, STEPS)
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        manage.purge_audit(conn, 0)
    tool = stored(token)[1]
    assert tool["input"] is None and tool["raw_output"] is None
    assert tool["tool"] == "find_records" and tool["args_hash"] == audit.args_hash(ARGS)
    assert tool["parsed"] == {"labels": ["r1"], "rows": 1}


def test_the_readiness_check_still_passes(disposable_database):
    assert readiness.failures() == []
