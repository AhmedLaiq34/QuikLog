"""The agent's step records land in the audit (Phase 4 plan, section 11.2). Step 13 writes them from `answer()`;
here the test writes them the same way, through `audit.question` and `audit.interpretation`."""

import os
from uuid import uuid4

import psycopg

from qwiklog.ai import audit, gateway
from qwiklog.ask.graph import run_agent
from qwiklog.ask.reader import AskReader
from qwiklog.ask.tools import Tools
from qwiklog.platform import manage
from qwiklog.platform.db import session
from helpers import shop_today
from scripted import ACTOR, SHOP, call, script

QUESTION = "Aslam se abhi kitne paise lene hain?"
FIND = {"kind": "party", "search_words": ["Aslam", "اسلم"]}
SQL = {"sql": "SELECT name FROM ask.parties ORDER BY name LIMIT 3", "purpose": "the first parties by name"}


def asked(monkeypatch, shop, steps):
    script(monkeypatch, steps)
    question = uuid4()
    with audit.question(shop.token, question, text=QUESTION, as_of=shop_today()) as turn:
        with audit.interpretation(shop.token, "question", QUESTION, question_id=question) as outcome:
            with gateway.trace(SHOP, ACTOR):
                result = run_agent(Tools(AskReader(shop.token), shop_today()), QUESTION)
            outcome["steps"] = result.steps
        turn["disposition"] = result.status
    return result


def stored(token):
    with session(token, capability="shop.read") as (conn, _, _):
        return conn.execute("SELECT step_no, node, tool, args_hash, input, raw_output, parsed "
                            "FROM interpretation_steps ORDER BY step_no").fetchall()


def test_every_step_is_recorded_in_order(monkeypatch, shop):
    asked(monkeypatch, shop, [call("find_records", FIND), call("balance", {"party": "r1"}),
                              call("finish", {"status": "answered", "figures": ["f1"]})])
    rows = stored(shop.token)
    assert [row["step_no"] for row in rows] == [1, 2, 3, 4, 5, 6]
    assert [row["node"] for row in rows] == ["ask_step", "ask_tool", "ask_step", "ask_tool", "ask_step", "ask_finish"]
    assert [row["tool"] for row in rows] == ["find_records"] * 2 + ["balance"] * 2 + ["finish"] * 2
    assert rows[0]["args_hash"] == rows[1]["args_hash"] == audit.args_hash(FIND)
    assert rows[1]["raw_output"].startswith("r1: ") and rows[1]["parsed"]["labels"][0] == "r1"
    assert rows[5]["parsed"] == {"status": "answered", "labels": ["f1"], "set_status": "answered"}
    with session(shop.token, capability="shop.read") as (conn, _, _):
        assert conn.execute("SELECT disposition FROM questions").fetchone()["disposition"] == "answered"


def test_a_query_text_is_kept_only_in_a_purgeable_column(monkeypatch, shop):
    asked(monkeypatch, shop, [call("query", SQL), call("finish", {"status": "refuse", "refuse_reason": "unsupported"})])
    tool = stored(shop.token)[1]
    assert tool["node"] == "ask_tool" and "ask.parties" in tool["input"]
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        manage.purge_audit(conn, 0)
    for row in stored(shop.token):
        assert row["input"] is None and row["raw_output"] is None
    assert stored(shop.token)[1]["tool"] == "query"


def test_isolation_of_ask_steps(monkeypatch, shop, new_shop):
    asked(monkeypatch, shop, [call("finish", {"status": "refuse", "refuse_reason": "unsupported"})])
    assert len(stored(shop.token)) == 2
    assert stored(new_shop().token) == []
