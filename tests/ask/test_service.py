"""`answer()`: a question from start to end, with its thread and audit rows (Phase 4 plan, step 13)."""

import hashlib
import os
import sqlite3
from uuid import uuid4

import psycopg
import pytest

from qwiklog.ask.service import answer
from qwiklog.errors import Problem
from qwiklog.platform.db import session
from helpers import shop_today
from scripted import call, script
from test_posting import invoice, line, post
from test_tools_records import gold_balance, party

FIND_ASLAM = call("find_records", {"kind": "party", "search_words": ["Aslam", "اسلم"]})


def done(*figures):
    return call("finish", {"status": "answered", "figures": list(figures)})


def asked(monkeypatch, shop, steps, question, **kwargs):
    requests = script(monkeypatch, steps)
    body, result = answer(shop.token, question, today=shop_today(), **kwargs)
    return body, result, requests


def questions(shop):
    with session(shop.token, capability="shop.read") as (conn, _, _):
        return conn.execute("SELECT id, previous_id, selection, disposition FROM questions ORDER BY created_at"
                            ).fetchall()


def stock_up(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 50, 10000)], 0, party=shop.supplier_id))


def test_q33_follow_up(monkeypatch, shop):
    islam = party(shop, "Islam", "customer")
    stock_up(shop)
    post(shop, invoice("sale", [line(shop.product_id, 4, 15000)], 0, party=islam))
    first, _, _ = asked(monkeypatch, shop, [FIND_ASLAM, call("balance", {"party": "r1"}), done("f1")],
                        "Aslam ka kitna udhar hai?")
    second, result, requests = asked(monkeypatch, shop, [call("balance", {"party": "r2"}), done("f2")],
                                     "aur Islam ka?", continuation_token=first["continuation"])
    assert second["status"] == "answered"
    assert result.session.refs["r2"].name == "Islam"
    assert result.session.figures["f2"].value == gold_balance(shop, islam, "receivable") == 60000
    messages = requests[0]["messages"]
    assert messages[1] == {"role": "user", "content": "Aslam ka kitna udhar hai?"}
    assert messages[2]["content"].startswith("Earlier answer: answered, naming f1. Labels you may use again")
    assert "r2: Islam (customer)" in messages[2]["content"] and "Rs" not in messages[2]["content"]
    rows = questions(shop)
    assert rows[1]["previous_id"] == rows[0]["id"]


def test_q34_follow_up_reruns_a_carried_figure(monkeypatch, shop):
    stock_up(shop)
    post(shop, invoice("sale", [line(shop.product_id, 2, 15000)], 30000))
    sales = call("sales", {"period": {"kind": "this_week"}})
    first, before, _ = asked(monkeypatch, shop, [sales, done("f1")], "is hafte kitni sale hui?")
    post(shop, invoice("sale", [line(shop.product_id, 3, 15000)], 45000))
    _, after, _ = asked(monkeypatch, shop, [done("f1")], "aur ab?", continuation_token=first["continuation"])
    assert before.session.figures["f1"].value == 30000
    assert after.session.figures["f1"].value == 75000        # worked out again, not carried
    assert after.session.carried == {}


def test_a_carried_figure_works_in_a_difference(monkeypatch, shop):
    stock_up(shop)
    post(shop, invoice("sale", [line(shop.product_id, 2, 15000)], 30000))
    first, _, _ = asked(monkeypatch, shop, [call("sales", {"period": {"kind": "this_week"}}), done("f1")],
                        "is hafte kitni sale hui?")
    _, result, _ = asked(monkeypatch, shop, [call("sales", {"period": {"kind": "today"}}),
                                             call("difference", {"a": "f1", "b": "f2"}), done("f1", "f2", "f3")],
                         "aur aaj ki? farq?", continuation_token=first["continuation"])
    assert list(result.session.figures) == ["f2", "f1", "f3"]
    assert result.session.figures["f3"].value == 0


def ali_clarified(monkeypatch, shop):
    party(shop, "Ali Raza", "customer")
    party(shop, "Ali Wholesale", "supplier")
    return asked(monkeypatch, shop, [call("find_records", {"kind": "party", "search_words": ["Ali"]}),
                                     call("finish", {"status": "clarify", "clarify_question": "Kaun sa Ali?",
                                                     "options": ["r1", "r2"]})], "Ali ka hisaab batao")


def test_a_clarification_reply_is_the_next_turn(monkeypatch, shop):
    first, clarified, _ = ali_clarified(monkeypatch, shop)
    assert (first["status"], [option["label"] for option in first["options"]]) == ("clarify", ["r1", "r2"])
    chosen = clarified.session.refs["r2"]
    second, result, requests = asked(monkeypatch, shop, [call("balance", {"party": "r2"}), done("f1")],
                                     "Ali ka hisaab batao", selection="r2", continuation_token=first["continuation"])
    assert second["status"] == "answered"
    assert requests[0]["messages"][-1]["content"].endswith("The shopkeeper chose r2.\nAli ka hisaab batao")
    assert str(questions(shop)[1]["selection"]) == chosen.id
    typed, _, _ = asked(monkeypatch, shop, [call("balance", {"party": "r1"}), done("f1")], "Ali Raza",
                        continuation_token=first["continuation"])
    assert typed["status"] == "answered"


def test_a_selection_outside_the_options_is_409(monkeypatch, shop):
    first, _, _ = ali_clarified(monkeypatch, shop)
    requests = script(monkeypatch, [])
    for selection in ("r7", "r3"):
        with pytest.raises(Problem) as err:
            answer(shop.token, "Ali", today=shop_today(), selection=selection,
                   continuation_token=first["continuation"])
        assert err.value.status == 409
    assert requests == []


def test_a_viewer_gets_403_with_no_quota_and_no_model_call(monkeypatch, shop):
    token, viewer = uuid4().hex, uuid4()
    with session(shop.token, capability="shop.read") as (_, shop_id, _):
        pass
    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        conn.execute("INSERT INTO shop_actors VALUES (%s, %s, 'viewer')", (shop_id, viewer))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (hashlib.sha256(token.encode()).hexdigest(), shop_id, viewer))
    requests = script(monkeypatch, [done("r1")])
    with pytest.raises(Problem) as err:
        answer(token, "Aslam?", today=shop_today())
    assert err.value.status == 403 and requests == []
    store = os.environ["QWIKLOG_GATEWAY_DB"]
    if os.path.exists(store):
        with sqlite3.connect(store) as db:
            assert db.execute("SELECT COUNT(*) FROM calls").fetchone()[0] == 0


def test_the_audit_rows_of_a_question(monkeypatch, shop):
    asked(monkeypatch, shop, [FIND_ASLAM, done("r1")], "Aslam kaun hai?")
    with pytest.raises(Problem) as err:
        asked(monkeypatch, shop, [FIND_ASLAM] * 6, "Aslam?")
    assert err.value.status == 502 and "too many steps" in err.value.message
    with session(shop.token, capability="shop.read") as (conn, _, _):
        readings = conn.execute("SELECT workflow, question_id, status FROM interpretations ORDER BY created_at"
                                ).fetchall()
        steps = conn.execute("SELECT count(*) AS n FROM interpretation_steps").fetchone()["n"]
    assert [row["disposition"] for row in questions(shop)] == ["answered", "failed"]
    assert [(row["workflow"], row["status"]) for row in readings] == [("question", "ok"), ("question", "failed")]
    assert [row["question_id"] for row in readings] == [row["id"] for row in questions(shop)]
    assert steps == 4 + 2 + 12      # the reply and its guard; the failed question keeps its twelve steps
