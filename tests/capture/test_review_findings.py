"""Defects found by the Phase 0 code review. Each would record or answer something wrong."""
from datetime import date

import pytest

from qwiklog import capture
from qwiklog.ai import gateway
from qwiklog.ask.questions import prepare_product, reply_product
from qwiklog.capture import words
from research.fixtures import CATALOG as ASK_CATALOG

CATALOG = {"products": [{"id": "milk", "name": "Milk", "unit": "bottle", "sale_price_paisa": 15000, "aliases": ["doodh"]}],
           "parties": [{"id": "aslam", "name": "Aslam", "role": "customer", "aliases": []}]}


def fact(value, source):
    return {"value": value, "source": source}


def draft(monkeypatch, text, *, price=None, paid=None, quantity="2"):
    spoken = "do" if " do " in f" {text} " else "2"
    reply = {"kind": fact("sale", "diye"), "party": None, "discount_paisa": None, "issues": [], "paid_paisa": paid,
             "lines": [{"product": "doodh", "unit": None, "quantity": fact(quantity, spoken), "unit_price_paisa": price}]}
    monkeypatch.setattr(gateway, "structured", lambda *_: reply)
    monkeypatch.setattr(capture.provider.numbers, "read", lambda phrases: [5000] * len(phrases))
    return capture.extract(text, CATALOG)


@pytest.mark.parametrize("paid", [None, {"value": 5000, "source": "pachas rupay cash"}])
def test_a_spelled_part_payment_never_becomes_the_whole_total(monkeypatch, paid):
    result = draft(monkeypatch, "2 doodh diye 150 rupay each, pachas rupay cash diye",
                   price=fact(15000, "150 rupay each"), paid=paid)
    assert result["paid_paisa"] in (None, 5000) and "paid_source" not in result


@pytest.mark.parametrize("channel", ["easypaisa se paise de diye", "jazz cash se paise de diye",
                                     "bank transfer, paid in full", "card se cash diye", "ایزی پیسہ سے نقد دیے"])
def test_a_digital_payment_is_never_booked_as_cash(monkeypatch, channel):
    result = draft(monkeypatch, f"2 doodh diye 150 rupay each, {channel}", price=fact(15000, "150 rupay each"),
                   paid=fact(30000, channel))
    assert result["paid_paisa"] is None and "paid_source" not in result
    assert any("digital or bank" in issue for issue in result["issues"])


def test_cash_named_beside_a_digital_payment_is_kept(monkeypatch):
    result = draft(monkeypatch, "2 doodh diye 150 rupay each, 200 cash diye, 100 easypaisa",
                   price=fact(15000, "150 rupay each"), paid=fact(20000, "200 cash"))
    assert result["paid_paisa"] == 20000


@pytest.mark.parametrize("figure", ["160rs each", "Rs.160 each", "sau rupay each", "ek sau saath rupay", "پچاس روپے"])
def test_a_spoken_price_is_never_replaced_by_the_catalogue(monkeypatch, figure):
    line, = draft(monkeypatch, f"do doodh diye {figure}")["lines"]
    assert line["unit_price_paisa"] is None and "price_source" not in line


def test_the_total_in_slash_dash_form_is_not_a_unit_price():
    assert not words.PRICE_BASIS.search("300/-")
    assert words.PRICE_BASIS.search("150/kg") and words.PRICE_BASIS.search("150 / bottle")


def plan(**changes):
    return {"operation": "sold_quantity", "entity": "milk", "period": None, "unit": None, "whole_shop": False, **changes}


@pytest.mark.parametrize("question", ["How much milk sold since yesterday?", "How much milk sold before today?",
                                      "How much milk sold except today?", "Milk sold from yesterday?",
                                      "doodh kal se pehle kitna bika tha?"])
def test_a_qualified_period_the_model_left_out_is_asked_about(monkeypatch, question):
    entity = "doodh" if "doodh" in question else "milk"
    monkeypatch.setattr(gateway, "structured", lambda *_: plan(entity=entity))
    result = prepare_product(question, ASK_CATALOG, date(2026, 11, 27))
    assert result["disposition"] == "clarify" and result["sql"] is None


def test_a_follow_up_is_not_refused_over_capitals(monkeypatch):
    replies = iter([plan(entity="Milk", operation="net_sales"), plan(entity="milk", operation="net_sales", period="today")])
    monkeypatch.setattr(gateway, "structured", lambda *_: next(replies))
    first = prepare_product("Milk sales?", ASK_CATALOG, date(2026, 11, 27))
    resolved = reply_product("Milk sales?", ASK_CATALOG, date(2026, 11, 27), first["continuation_state"], "Today")
    assert resolved["disposition"] == "ready"
