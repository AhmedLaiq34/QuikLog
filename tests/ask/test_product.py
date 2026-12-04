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


def interpreted(monkeypatch, *plans):
    """The model answers with these plans in turn; the last one repeats."""
    queue = list(plans)
    monkeypatch.setattr(gateway, "structured", lambda *_, **__: queue.pop(0) if len(queue) > 1 else queue[0])


def test_resolve_ambiguous_name_then_return_evidence_without_second_call(monkeypatch):
    calls = []
    def provider(role, instruction, question, schema, check=None):
        calls.append(question)
        return BALANCE
    monkeypatch.setattr(gateway, "structured", provider)
    first = prepare_product(QUESTION, CATALOG, CLOCK)
    assert first["disposition"] == "clarify" and first["sql"] is None
    assert {c["name"] for c in first["choices"]} == {"Aslam Khan", "Aslam Baig"}
    second = resume_product(QUESTION, CATALOG, CLOCK, first["continuation_state"], PARTIES["khan"]["id"])
    assert calls == [QUESTION]
    fixture = Fixture(BASE)
    try:
        result = run_prepared(fixture, SHOP_ID, second)
        assert result["status"] == "answered" and result["value"] == 115000 and len(result["evidence"]) == 2
    finally:
        fixture.close()


def test_resume_rechecks_current_candidates_even_for_valid_signed_state(monkeypatch):
    interpreted(monkeypatch, BALANCE)
    first = prepare_product(QUESTION, CATALOG, CLOCK)
    args = (QUESTION, CATALOG, CLOCK, first["continuation_state"])
    with pytest.raises(Problem, match="offered"):
        resume_product(*args, PARTIES["sana"]["id"])
    changed = {**CATALOG, "parties": [PARTIES["baig"]]}
    with pytest.raises(Problem, match="selection"):
        resume_product(QUESTION, changed, CLOCK, args[-1], PARTIES["khan"]["id"])


@pytest.mark.parametrize("fields", [
    {"entity": "some other customer"},
    {"sql": "something the schema cannot express"},
    {"whole_shop": "false"},
])
def test_invalid_or_ungrounded_interpretation_is_rejected(monkeypatch, fields):
    monkeypatch.setattr(gateway, "structured", lambda *args, **_: {**BALANCE, **fields})
    with pytest.raises(Problem) as err:
        prepare_product(QUESTION, CATALOG, CLOCK)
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
    monkeypatch.setattr(gateway,"structured", lambda *args, **_: {**BALANCE, **plan})
    result = prepare_product(question, CATALOG, CLOCK)
    assert result["disposition"] == expected
    assert bool(result["sql"]) == (expected == "ready")


def test_missing_item_or_period_cannot_expand_answer_scope(monkeypatch):
    plan = dict(operation="net_sales", entity=None, unit=None, period="today", whole_shop=True)
    monkeypatch.setattr(gateway, "structured", lambda *args, **_: plan)
    sales = prepare_product("What were net sales of milk today?", CATALOG, CLOCK)
    assert sales["disposition"] == "clarify" and sales["sql"] is None
    monkeypatch.setattr(gateway, "structured", lambda *args, **_: {**BALANCE, "entity": "Sana", "period": None})
    invalid = prepare_product("What did Sana owe on 2026-02-31?", CATALOG, CLOCK)
    assert invalid["disposition"] == "clarify" and invalid["sql"] is None


def test_measure_followup_keeps_product_and_week(monkeypatch):
    question = "Milk sales last week?"
    interpreted(monkeypatch,
                dict(operation="clarify_measure", entity="Milk", period="last week", unit=None, whole_shop=False),
                dict(operation="net_sales", entity="Milk", period="last week", unit=None, whole_shop=False))
    first = prepare_product(question, CATALOG, CLOCK)
    assert first["followup_prompt"] and not first["choices"]
    resolved = reply_product(question, CATALOG, CLOCK, first["continuation_state"], "rupees")
    assert resolved["disposition"] == "ready"
    spec = resolved["spec"]
    assert (spec["start"], spec["end"], spec["entity"]["name"]) == ("2026-11-16", "2026-11-23", "Full Cream Milk 1 L")


def test_two_replies_keep_the_measure_when_the_shopkeeper_supplies_a_date(monkeypatch):
    question = "Milk sales?"
    sales = dict(operation="net_sales", entity="Milk", period=None, unit=None, whole_shop=False)
    interpreted(monkeypatch, {**sales, "operation": "clarify_measure"}, sales, {**sales, "period": "today"})
    initial = prepare_product(question, CATALOG, CLOCK)
    measure = reply_product(question, CATALOG, CLOCK, initial["continuation_state"], "rupees")
    assert measure["followup_prompt"]
    resolved = reply_product(question, CATALOG, CLOCK, measure["continuation_state"], "today")
    assert resolved["disposition"] == "ready" and resolved["spec"]["start"] == CLOCK.isoformat()


def test_free_text_retry_budget_and_prevent_lost_constraints(monkeypatch):
    question = "Milk sales last week?"
    outputs = iter([
        dict(operation="clarify_measure", entity="Milk", period="last week", whole_shop=False, unit=None),
        dict(operation="net_sales", entity=None, period="last week", whole_shop=True, unit=None),
    ])
    monkeypatch.setattr(gateway, "structured", lambda *_, **__: next(outputs))
    first = prepare_product(question, CATALOG, CLOCK)
    with pytest.raises(Problem, match="lost a detail"):
        reply_product(question, CATALOG, CLOCK, first["continuation_state"], "rupees")
    with pytest.raises(Problem, match="clarification changed"):
        reply_product(question, CATALOG, CLOCK, {"turns": ["a", "b", "c"]}, "again")


def test_a_missing_customer_reply_can_replace_only_the_name(monkeypatch):
    question = "Salma se abhi kitne paise lene hain?"
    interpreted(monkeypatch, {**BALANCE, "entity": "Salma"}, {**BALANCE, "entity": "Sana Ali"})
    first = prepare_product(question, CATALOG, CLOCK)
    assert first["followup_prompt"] and not first["choices"]
    resolved = reply_product(question, CATALOG, CLOCK, first["continuation_state"], "Sana Ali")
    assert resolved["disposition"] == "ready"
    assert resolved["spec"]["entity"]["id"] == PARTIES["sana"]["id"]


@pytest.mark.parametrize(("question", "start", "end"), [
    ("What did Sana owe yesterday?", None, "2026-11-27"),
    ("Sana se abhi kitne paise lene hain?", None, "2026-11-28"),
])
def test_a_period_the_model_left_out_is_read_from_the_words(monkeypatch, question, start, end):
    monkeypatch.setattr(gateway, "structured", lambda *args, **_: {**BALANCE, "entity": "Sana", "period": None})
    spec = prepare_product(question, CATALOG, CLOCK)["spec"]
    assert (spec["status"], spec["start"], spec["end"]) == ("ready", start, end)


@pytest.mark.parametrize(("question", "phrase"), [
    ("Aaj kitna doodh bika?", {"period": "aaj", "entity": "doodh"}),
    ("ابھی اسلم کا کتنا ادھار باقی ہے؟", {"entity": "Aslam"}),
    ("Last month kitne anday bikay?", {"period": "last month", "entity": "anday"}),
])
def test_case_and_script_differences_are_still_the_words(monkeypatch, question, phrase):
    plan = {**BALANCE, "operation": "sold_quantity", "period": None, **phrase}
    monkeypatch.setattr(gateway, "structured", lambda *args, **_: plan)
    prepare_product(question, CATALOG, CLOCK)  # no "words missing from the question" refusal
