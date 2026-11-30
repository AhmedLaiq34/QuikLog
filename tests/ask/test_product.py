from datetime import date

import pytest

from qwiklog.ai import gateway
from qwiklog.ask.questions import prepare_product, reply_product, resume_product
from qwiklog.errors import Problem
from qwiklog.reporting import run_prepared
from research.fixtures import BASE, CATALOG, PARTIES, Fixture
from research.manifest import SHOP_ID

CLOCK = date(2026, 11, 27)
QUESTION = "Aslam se abhi kitne paise lene hain?"
BALANCE = dict(operation="receivable", entity="Aslam", period="abhi", unit=None, whole_shop=False)


@pytest.mark.parametrize("mode", ["offline", "groq"])
def test_resolve_ambiguous_name_then_return_evidence_without_second_call(mode, monkeypatch):
    calls = []
    def provider(role, instruction, question, schema):
        calls.append(question)
        return BALANCE
    monkeypatch.setattr(gateway, "structured", provider)
    first = prepare_product(QUESTION, CATALOG, CLOCK, mode=mode)
    assert first["disposition"] == "clarify" and first["sql"] is None
    assert {c["name"] for c in first["choices"]} == {"Aslam Khan", "Aslam Baig"}
    second = resume_product(QUESTION, CATALOG, CLOCK, first["continuation_state"], PARTIES["khan"]["id"], mode=mode)
    assert calls == ([QUESTION] if mode == "groq" else [])
    fixture = Fixture(BASE)
    try:
        result = run_prepared(fixture, SHOP_ID, second)
        assert result["status"] == "answered" and result["value"] == 115000 and len(result["evidence"]) == 2
    finally:
        fixture.close()


def test_resume_rechecks_current_candidates_even_for_valid_signed_state():
    first = prepare_product(QUESTION, CATALOG, CLOCK, mode="offline")
    args = (QUESTION, CATALOG, CLOCK, first["continuation_state"])
    with pytest.raises(Problem, match="offered"):
        resume_product(*args, PARTIES["sana"]["id"], mode="offline")
    changed = {**CATALOG, "parties": [PARTIES["baig"]]}
    with pytest.raises(Problem, match="selection"):
        resume_product(QUESTION, changed, CLOCK, args[-1], PARTIES["khan"]["id"], mode="offline")


@pytest.mark.parametrize("fields", [
    {"entity": "some other customer"},
    {"sql": "something the schema cannot express"},
    {"whole_shop": "false"},
])
def test_invalid_or_ungrounded_interpretation_is_rejected(monkeypatch, fields):
    monkeypatch.setattr(gateway, "structured", lambda *args: {**BALANCE, **fields})
    with pytest.raises(Problem) as err:
        prepare_product(QUESTION, CATALOG, CLOCK, mode="groq")
    assert err.value.status == 502


@pytest.mark.parametrize(("question","plan","expected"), [
    ("What is the stock of milk in bags?", dict(operation="stock", entity="milk", period=None, unit="bags"), "clarify"),
    ("What did Sana owe yesterday?", dict(entity="Sana", period=None), "ready"),  # the words give the date
    ("Aslam ki sales?", dict(operation="clarify_measure", entity="Aslam", period=None), "clarify"),
    ("When will Sana pay?", dict(operation="unsupported", entity="Sana", period=None), "unsupported"),
    ("Sana kab paise dega?", dict(entity="Sana", period=None), "unsupported"),  # even if the model says receivable
    ("How much do we owe Noor?", dict(entity="Noor", period=None), "unsupported"),
    ("How much did Sana owe?", dict(entity="Sana", period=None), "clarify"),
    ("How many milk bottles today?", dict(operation="sold_quantity", entity="milk", unit="bottles", period="today"), "ready"),
])
def test_model_plan_scope_unit_date_and_direction(monkeypatch, question, plan, expected):
    monkeypatch.setattr(gateway,"structured", lambda *args: {**BALANCE, **plan})
    result = prepare_product(question, CATALOG, CLOCK, mode="groq")
    assert result["disposition"] == expected
    assert bool(result["sql"]) == (expected == "ready")


def test_missing_item_or_period_cannot_expand_answer_scope(monkeypatch):
    plan = dict(operation="net_sales", entity=None, unit=None, period="today", whole_shop=True)
    monkeypatch.setattr(gateway, "structured", lambda *args: plan)
    sales = prepare_product("What were net sales of milk today?", CATALOG, CLOCK, mode="groq")
    assert sales["disposition"] == "clarify" and sales["sql"] is None
    monkeypatch.setattr(gateway, "structured", lambda *args: {**BALANCE, "entity": "Sana", "period": None})
    invalid = prepare_product("What did Sana owe on 2026-02-31?", CATALOG, CLOCK, mode="groq")
    assert invalid["disposition"] == "clarify" and invalid["sql"] is None


@pytest.mark.parametrize("mode", ["offline", "groq"])
def test_measure_followup_keeps_product_and_week_and_reuses_grounded_query(monkeypatch, mode):
    question = "Milk sales last week?"
    replies = iter([
        dict(operation="clarify_measure", entity="Milk", period="last week", unit=None, whole_shop=False),
        dict(operation="net_sales", entity="Milk", period="last week", unit=None, whole_shop=False),
    ])
    monkeypatch.setattr(gateway, "structured", lambda *_: next(replies))
    first = prepare_product(question, CATALOG, CLOCK, mode=mode)
    assert first["followup_prompt"] and not first["choices"]
    resolved = reply_product(question, CATALOG, CLOCK, first["continuation_state"], "rupees", mode=mode)
    assert resolved["disposition"] == "ready"
    spec = resolved["spec"]
    assert (spec["start"], spec["end"], spec["entity"]["name"]) == ("2026-11-16", "2026-11-23", "Full Cream Milk 1 L")


def test_two_offline_replies_keep_measure_when_shopkeeper_supplies_date():
    question = "Milk sales?"
    initial = prepare_product(question, CATALOG, CLOCK, mode="offline")
    measure = reply_product(question, CATALOG, CLOCK, initial["continuation_state"], "rupees", mode="offline")
    assert measure["followup_prompt"]
    resolved = reply_product(question, CATALOG, CLOCK, measure["continuation_state"], "today", mode="offline")
    assert resolved["disposition"] == "ready" and resolved["spec"]["start"] == CLOCK.isoformat()


def test_free_text_retry_budget_and_prevent_lost_constraints(monkeypatch):
    question = "Milk sales last week?"
    outputs = iter([
        dict(operation="clarify_measure", entity="Milk", period="last week", whole_shop=False, unit=None),
        dict(operation="net_sales", entity=None, period="last week", whole_shop=True, unit=None),
    ])
    monkeypatch.setattr(gateway, "structured", lambda *_: next(outputs))
    first = prepare_product(question, CATALOG, CLOCK, mode="groq")
    with pytest.raises(Problem, match="lost a detail"):
        reply_product(question, CATALOG, CLOCK, first["continuation_state"], "rupees", mode="groq")
    with pytest.raises(Problem, match="clarification changed"):
        reply_product(question, CATALOG, CLOCK, {"turns": ["a", "b", "c"]}, "again", mode="groq")


def test_offline_missing_customer_reply_can_replace_only_the_name():
    question = "Salma se abhi kitne paise lene hain?"
    first = prepare_product(question, CATALOG, CLOCK, mode="offline")
    assert first["followup_prompt"] and not first["choices"]
    resolved = reply_product(question, CATALOG, CLOCK, first["continuation_state"], "Sana Ali", mode="offline")
    assert resolved["disposition"] == "ready"
    assert resolved["spec"]["entity"]["id"] == PARTIES["sana"]["id"]


@pytest.mark.parametrize(("question", "start", "end"), [
    ("What did Sana owe yesterday?", None, "2026-11-27"),
    ("Sana se abhi kitne paise lene hain?", None, "2026-11-28"),
])
def test_a_period_the_model_left_out_is_read_from_the_words(monkeypatch, question, start, end):
    monkeypatch.setattr(gateway, "structured", lambda *args: {**BALANCE, "entity": "Sana", "period": None})
    spec = prepare_product(question, CATALOG, CLOCK, mode="groq")["spec"]
    assert (spec["status"], spec["start"], spec["end"]) == ("ready", start, end)


@pytest.mark.parametrize(("question", "phrase"), [
    ("Aaj kitna doodh bika?", {"period": "aaj", "entity": "doodh"}),
    ("ابھی اسلم کا کتنا ادھار باقی ہے؟", {"entity": "Aslam"}),
    ("Last month kitne anday bikay?", {"period": "last month", "entity": "anday"}),
])
def test_case_and_script_differences_are_still_the_words(monkeypatch, question, phrase):
    plan = {**BALANCE, "operation": "sold_quantity", "period": None, **phrase}
    monkeypatch.setattr(gateway, "structured", lambda *args: plan)
    prepare_product(question, CATALOG, CLOCK, mode="groq")  # no "words missing from the question" refusal
