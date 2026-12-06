"""The /api/ask body of section 2.4 through `main.ask_agent` (Phase 4 plan, step 14; routed in step 21)."""

import pytest
from pydantic import ValidationError

from qwiklog.api_models import AskInput
from qwiklog.main import ask_agent
from scripted import call, script
from test_posting import invoice, line, post
from test_tools_records import party

FIELDS = {"status", "reply", "reply_error", "marker", "figures", "options", "passages", "refuse_reason",
          "continuation", "as_of"}
CARD = {"label", "kind", "description", "value", "raw", "unit", "start", "end", "record", "alternatives", "entries",
        "unchecked", "search", "marker"}


def asked(monkeypatch, shop, steps, question, **fields):
    script(monkeypatch, steps)
    return ask_agent(AskInput(question=question, **fields), shop.token)


def test_the_response_body_shape(monkeypatch, shop):
    post(shop, invoice("purchase", [line(shop.product_id, 40, 10000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(shop.product_id, 6, 15000)], 40000, party=shop.customer_id))
    party(shop, "Islam", "customer")
    answered = asked(monkeypatch, shop, [call("find_records", {"kind": "party", "search_words": ["Aslam"]}),
                                         call("balance", {"party": "r1"}),
                                         call("finish", {"status": "answered", "figures": ["f1"]})], "Aslam?")
    assert set(answered) == FIELDS and answered["status"] == "answered"
    assert set(answered["figures"][0]) == CARD
    assert {alt["name"] for alt in answered["figures"][0]["alternatives"]} >= {"Islam"}

    unverified = asked(monkeypatch, shop, [call("query", {"sql": "SELECT business_date, SUM(net_paisa) AS net "
                                                                 "FROM ask.sale_lines GROUP BY 1 ORDER BY 2 DESC",
                                                          "purpose": "sales by day"}),
                                           call("finish", {"status": "answered", "figures": ["d1", "u1"]})],
                       "Kis din?")
    assert set(unverified) == FIELDS and unverified["status"] == "answered_unverified" and unverified["marker"]
    assert [card["kind"] for card in unverified["figures"]] == ["date", "unchecked"]

    clarify = asked(monkeypatch, shop, [call("find_records", {"kind": "party", "search_words": ["Aslam", "Islam"]}),
                                        call("finish", {"status": "clarify", "clarify_question": "Kaun sa?",
                                                        "options": ["r1", "r2"]})], "Aslam ya Islam?")
    assert set(clarify) == FIELDS and [o["name"] for o in clarify["options"]] == ["Aslam", "Islam"]
    assert [card["kind"] for card in clarify["figures"]] == ["record", "record"]

    refused = asked(monkeypatch, shop, [call("finish", {"status": "refuse", "refuse_reason": "change_request"})],
                    "Aslam ka udhaar khatam kar do")
    assert set(refused) == FIELDS and refused["status"] == "refused" and refused["figures"] == []
    assert refused["refuse_reason"] == "change_request" and refused["reply"]


def test_ask_input_rules():
    with pytest.raises(ValidationError):
        AskInput(question="x", selection="r2")                    # a selection needs its continuation
    with pytest.raises(ValidationError):
        AskInput(question="x", selection="f1", continuation="t")   # only a record label
    with pytest.raises(ValidationError):
        AskInput(question="x", transcription_id="not-a-uuid")
    assert AskInput(question="x", selection="r2", continuation="t").selection == "r2"
