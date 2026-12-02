"""Entry drafts: the generic path for the kinds beyond sale, purchase and settlement, and their routes.

The stored preview, its comparison, the effects and the draft types are tested here through the expense,
the simplest kind with a handler. Each kind's own rules are in its own test module."""

from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_entry, create_settlement, edit_draft, edit_entry, edit_settlement
from qwiklog.ledger import entries, posting
from test_posting import approve, balances, concurrent_confirmations, draft, invoice, line, post

UNBUILT = ("sales_return", "purchase_return", "stock_count")


def expense(amount, category="rent", **fields):
    return {"kind": "expense", "category": category, "amount_paisa": amount,
            "payments": [{"tender": "cash", "amount_paisa": amount}], **fields}


def new_entry(shop, entry):
    with shop.session() as (conn, shop_id, actor):
        return create_entry(conn, shop_id, actor, entry)


@pytest.mark.parametrize("kind", UNBUILT)
def test_a_kind_without_a_handler_answers_422_and_leaves_no_draft(shop, kind):
    assert kind not in posting.HANDLERS
    with pytest.raises(Problem) as refused, shop.session() as (conn, shop_id, actor):
        create_entry(conn, shop_id, actor, {"kind": kind})
    assert refused.value.status == 422
    with shop.session() as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM ledger_drafts WHERE text = ANY(%s)",
                            (list(entries.LABELS.values()),)).fetchone()["n"] == 0


def test_the_reversal_has_no_handler_yet(shop):
    assert "reversal" not in posting.HANDLERS
    with pytest.raises(Problem) as refused, shop.session() as (conn, shop_id, actor):
        create_entry(conn, shop_id, actor, {"kind": "reversal"})
    assert refused.value.status == 422


def test_an_entry_draft_stores_its_input_and_preview_and_effects_describe_the_posting(shop):
    entry = expense(30000, reason="June rent")
    preview = new_entry(shop, entry)
    assert (preview["kind"], preview["status"], preview["version"], preview["issues"]) == ("expense", "draft", 1, [])
    assert preview["total_paisa"] == 30000 and preview["input"] == entry
    assert preview["effects"] == {
        "stock": [], "tenders": [{"tender": "cash", "before": 100000, "change": -30000, "after": 70000}],
        "party": None, "credit_paisa": 0, "refund_paisa": 0, "dependents": []}
    with shop.session() as (conn, shop_id, _):
        stored = conn.execute("SELECT payload FROM ledger_revisions WHERE draft_id = %s", (preview["id"],)).fetchone()
    assert stored["payload"]["draft_type"] == "expense" and stored["payload"]["input"] == entry
    assert stored["payload"]["preview"]["issues"] == []
    assert stored["payload"]["preview"]["posting"]["journal"][0] == ["operating_expense", 30000, None, "rent"]

    receipt = approve(shop, preview)
    assert receipt["total_paisa"] == 30000
    assert balances(shop)["cash_paisa"] == preview["effects"]["tenders"][0]["after"]   # preview equals posting
    with shop.session() as (conn, _, _):
        event = conn.execute("SELECT kind, reason, paid_paisa FROM ledger_events WHERE id = %s",
                             (receipt["event_id"],)).fetchone()
    assert dict(event) == {"kind": "expense", "reason": "June rent", "paid_paisa": 30000}


def test_an_entry_with_issues_cannot_be_approved(shop):
    preview = new_entry(shop, expense(100001))
    assert preview["issues"] == ["The expense exceeds the cash available."]
    before = balances(shop)
    with pytest.raises(Problem) as refused:
        approve(shop, preview)
    assert refused.value.status == 422 and balances(shop) == before


def test_a_stale_preview_is_refused_until_it_is_refreshed(shop):
    preview = new_entry(shop, expense(30000))
    post(shop, invoice("purchase", [line(shop.product_id, 8, 10000)], 80000))   # 20,000 of the cash is left
    before = balances(shop)
    with pytest.raises(Problem) as stale:
        approve(shop, preview)
    assert stale.value.status == 409 and stale.value.message == "The figures changed. Refresh the preview."
    assert balances(shop) == before
    with shop.session() as (conn, shop_id, actor):
        refreshed = edit_entry(conn, shop_id, actor, preview["id"], preview["version"], expense(15000))
    assert refreshed["version"] == 2
    with pytest.raises(Problem) as old_version:
        approve(shop, preview)
    assert old_version.value.status == 409
    assert approve(shop, refreshed)["total_paisa"] == 15000


def test_the_same_entry_confirmed_twice_at_once_posts_once(shop):
    preview = new_entry(shop, expense(30000))
    results = concurrent_confirmations(shop, [preview, preview], [str(uuid4()), str(uuid4())])
    assert sum(isinstance(result, Problem) for result in results) == 1
    assert balances(shop)["cash_paisa"] == 70000


def test_confirm_replays_an_entry_by_key(shop):
    preview = new_entry(shop, expense(30000))
    key = str(uuid4())
    receipt = approve(shop, preview, key)
    assert approve(shop, preview, key) == receipt
    assert balances(shop)["cash_paisa"] == 70000


def test_an_entry_draft_of_a_kind_that_lost_its_handler_cannot_post(shop, monkeypatch):
    preview = new_entry(shop, expense(30000))
    monkeypatch.delitem(posting.HANDLERS, "expense")
    with pytest.raises(Problem) as refused:
        approve(shop, preview)
    assert refused.value.status == 422 and balances(shop)["cash_paisa"] == 100000


def test_each_editor_opens_only_drafts_of_its_own_type(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 1, 1000)], 0, party=shop.supplier_id))
    entry = new_entry(shop, expense(30000))
    merchandise = draft(shop, invoice("purchase", [line(shop.product_id, 1, 500)], 500))
    with shop.session() as (conn, shop_id, actor):
        payment = create_settlement(conn, shop_id, actor, {"party_id": shop.supplier_id, "amount_paisa": 400})
    payload = invoice("purchase", [line(shop.product_id, 1, 500)], 500)
    attempts = {
        "entry draft, merchandise editor": lambda c, s, a: edit_draft(c, s, a, entry["id"], 1, payload),
        "entry draft, settlement editor": lambda c, s, a: edit_settlement(
            c, s, a, entry["id"], 1, {"party_id": shop.supplier_id, "amount_paisa": 1}),
        "merchandise draft, entry editor": lambda c, s, a: edit_entry(c, s, a, merchandise["id"], 1, expense(1)),
        "settlement draft, entry editor": lambda c, s, a: edit_entry(c, s, a, payment["id"], 1, expense(1)),
    }
    for name, attempt in attempts.items():
        with pytest.raises(Problem) as refused, shop.session() as (conn, shop_id, actor):
            attempt(conn, shop_id, actor)
        assert refused.value.status == 409, name
    # Nothing was changed by the refusals: each draft still posts at version 1.
    assert approve(shop, entry)["total_paisa"] == 30000
    assert approve(shop, merchandise)["total_paisa"] == 500
    assert approve(shop, payment)["total_paisa"] == 400


def test_an_entry_draft_cannot_change_kind_when_edited(shop):
    entry = new_entry(shop, expense(30000))
    other = {"kind": "opening", "tenders": [{"tender": "bank", "amount_paisa": 1}]}
    with pytest.raises(Problem) as refused, shop.session() as (conn, shop_id, actor):
        edit_entry(conn, shop_id, actor, entry["id"], 1, other)
    assert refused.value.status == 409


def test_the_merchandise_draft_shows_the_stock_it_will_change(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    sale = draft(shop, invoice("sale", [line(shop.product_id, "2.5", 15000)], 37500))
    (stock,) = sale["effects"]["stock"]
    assert (stock["product_id"], stock["unit"], stock["before"], stock["change"], stock["after"]) == (
        shop.product_id, "bottle", "10", "-2.5", "7.5")
    buy = draft(shop, invoice("purchase", [line(shop.product_id, 4, 1000)], 4000))
    assert [(s["before"], s["change"], s["after"]) for s in buy["effects"]["stock"]] == [("10", "4", "14")]
    approve(shop, sale)
    stats = balances(shop)
    assert next(row["quantity"] for row in stats["stock"]) == "7.5"
    # A draft with a blocking issue shows no stock change: nothing is computed for it.
    assert draft(shop, invoice("sale", [line(shop.product_id, 99, 15000)], 0))["effects"] == {"stock": []}
