"""The reply step, the marker and the cards through `answer()` (Phase 4 plan, step 14). Scripted model."""

from qwiklog.ask.response import MARKER
from qwiklog.ask.reply import REPLY_ERROR
from qwiklog.ask.service import answer
from helpers import shop_today
from scripted import call, refused, say, script
from test_posting import invoice, line, post

FIND = call("find_records", {"kind": "party", "search_words": ["Aslam", "اسلم"]})
QUERY = call("query", {"sql": "SELECT business_date, SUM(net_paisa) AS net_paisa FROM ask.sale_lines "
                              "GROUP BY business_date ORDER BY 2 DESC LIMIT 1", "purpose": "the best day"})


def asked(monkeypatch, shop, steps, question="Aslam se abhi kitne paise lene hain?"):
    requests = script(monkeypatch, steps)
    body, result = answer(shop.token, question, today=shop_today())
    return body, result, requests


def credit_sale(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 40, 10000)], 0, party=shop.supplier_id))
    post(shop, invoice("sale", [line(shop.product_id, 6, 15000)], 40000, party=shop.customer_id))


def reply_requests(requests):
    return [r for r in requests if "response_format" in r]


def test_the_good_reply_is_filled_by_code(monkeypatch, shop):
    credit_sale(shop)
    body, _, requests = asked(monkeypatch, shop, [FIND, call("balance", {"party": "r1"}),
                                                  call("finish", {"status": "answered", "figures": ["f1"]}),
                                                  say("{r1} ka udhaar {f1} hai.")])
    assert body["reply"] == "Aslam ka udhaar Rs 500.00 hai." and body["reply_error"] is None
    (card,) = body["figures"]
    assert card["value"] == "Rs 500.00" and card["raw"] == 50000 and card["description"] == "what Aslam owes the shop"
    assert card["record"]["name"] == "Aslam" and card["unchecked"] is False and body["marker"] is None
    (sent,) = reply_requests(requests)
    assert sent["response_format"]["json_schema"]["name"] == "reply"
    assert "Rs" not in sent["messages"][1]["content"].split("\n", 1)[1]


def test_one_re_ask_with_the_problems_listed(monkeypatch, shop):
    credit_sale(shop)
    body, _, requests = asked(monkeypatch, shop, [FIND, call("balance", {"party": "r1"}),
                                                  call("finish", {"status": "answered", "figures": ["f1"]}),
                                                  say("Aslam ka udhaar 500 hai."), say("Udhaar {f1} hai.")])
    assert body["reply"] == "Udhaar Rs 500.00 hai."
    second = reply_requests(requests)[1]["messages"]
    assert second[-1]["content"].startswith("Your reply had these problems: digit outside a label; label left out")


def test_cards_survive_a_reply_that_fails_twice(monkeypatch, shop):
    credit_sale(shop)
    body, _, _ = asked(monkeypatch, shop, [FIND, call("balance", {"party": "r1"}),
                                           call("finish", {"status": "answered", "figures": ["f1"]}),
                                           say("500 rupay"), refused("json_validate_failed")])
    assert body["reply"] is None and body["reply_error"] == REPLY_ERROR
    assert body["figures"][0]["value"] == "Rs 500.00"


def test_the_marker_is_added_by_code(monkeypatch, shop):
    credit_sale(shop)
    body, _, _ = asked(monkeypatch, shop, [QUERY, call("finish", {"status": "answered", "figures": ["u1"]}),
                                           say("Sab se zyada sale {u1} hui. " + "Worked out by a search")],
                       "Kis din sab se zyada sale hui?")
    assert body["status"] == "answered_unverified" and body["marker"] == MARKER
    (card,) = body["figures"]
    assert card["kind"] == "unchecked" and card["unchecked"] is True and card["marker"] == MARKER
    assert card["search"]["purpose"] == "the best day"


def test_the_reply_step_is_asked_in_the_questions_script(monkeypatch, shop):
    credit_sale(shop)
    steps = [FIND, call("balance", {"party": "r1"}), call("finish", {"status": "answered", "figures": ["f1"]})]
    roman, _, requests = asked(monkeypatch, shop, [*steps, say("{r1} ka udhaar {f1} hai.")])
    assert "Question: Aslam se abhi kitne paise lene hain?" in reply_requests(requests)[0]["messages"][1]["content"]
    urdu, _, _ = asked(monkeypatch, shop, [*steps, say("{r1} کا ادھار {f1} ہے۔")], "اسلم کا کتنا ادھار ہے؟")
    assert roman["reply"].startswith("Aslam ka udhaar") and urdu["reply"] == "Aslam کا ادھار Rs 500.00 ہے۔"
