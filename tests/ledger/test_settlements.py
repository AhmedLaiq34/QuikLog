"""Settlement reviews, postings and statements through the ledger's public interface."""

from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_settlement, edit_draft, edit_settlement, party_statement, receipt_detail
from qwiklog.platform.catalog import add_party
from test_posting import approve, balances, concurrent_confirmations, draft, invoice, line, post, quantity


def credit_document(shop, kind, count, price, *, paid=0, party=None):
    if party is None:
        party = shop.supplier_id if kind == "purchase" else shop.customer_id
    return post(shop, invoice(kind, [line(shop.product_id, count, price)], paid, party=party))["event_id"]


def payment_input(party, amount, selected=None):
    body = {"party_id": party, "amount_paisa": amount}
    if selected is not None:
        body["invoice_id"] = selected
    return body


def review_payment(shop, party, amount, selected=None):
    with shop.session() as (conn, shop_id, actor):
        return create_settlement(conn, shop_id, actor, payment_input(party, amount, selected))


def revise_payment(shop, review, party, amount, selected=None):
    with shop.session() as (conn, shop_id, actor):
        return edit_settlement(conn, shop_id, actor, review["id"], review["version"],
                               payment_input(party, amount, selected))


def detail(shop, event):
    with shop.session() as (conn, shop_id, _):
        return receipt_detail(conn, shop_id, event)


def statement(shop, party):
    with shop.session() as (conn, shop_id, _):
        return party_statement(conn, shop_id, party)


def allocation(shop, event, amount):
    return {"invoice_id": event, "business_date": detail(shop, event)["business_date"],
            "amount_paisa": amount}


def entry(shop, event, kind, delta, balance, outstanding):
    return {"event_id": event, "kind": kind, "business_date": detail(shop, event)["business_date"],
            "delta_paisa": delta, "balance_paisa": balance, "outstanding_paisa": outstanding}


def test_credit_purchase_sale_and_two_party_settlements(shop):
    bill = credit_document(shop, "purchase", 10, 10000)
    sale = credit_document(shop, "sale", 2, 15000)
    cases = (
        (shop.customer_id, "customer", "Aslam", sale, "sale", "customer_receipt", 30000, 10000),
        (shop.supplier_id, "supplier", "Noor", bill, "purchase", "supplier_payment", 100000, 40000),
    )
    for party, role, name, document, kind, payment_kind, owed, amount in cases:
        review = review_payment(shop, party, amount)
        expected_allocation = [allocation(shop, document, amount)]
        assert review["version"] == 1 and review["status"] == "draft" and review["issues"] == []
        assert review["party_id"] == party and review["kind"] == payment_kind
        assert review["amount_paisa"] == amount and review["invoice_id"] is None
        assert review["allocations"] == expected_allocation
        remaining = owed - amount
        assert (review["balance_before_paisa"], review["balance_after_paisa"]) == (owed, remaining)

        key = str(uuid4())
        payment = approve(shop, review, key)
        assert approve(shop, review, key) == payment
        assert payment["draft_id"] == review["id"]
        event = payment["event_id"]
        receipt = detail(shop, event)
        assert receipt["kind"] == payment_kind and receipt["party_name"] == name
        assert receipt["total_paisa"] == receipt["paid_paisa"] == amount
        assert receipt["due_paisa"] == 0 and receipt["lines"] == []
        assert receipt["allocations"] == expected_allocation
        assert statement(shop, party) == {
            "party_id": party, "role": role, "name": name, "balance_paisa": remaining,
            "entries": [entry(shop, document, kind, owed, owed, remaining),
                        entry(shop, event, payment_kind, -amount, remaining, None)],
            "next": None,
        }
    stats = balances(shop)
    expected = {"cash_paisa": 70000, "receivable_paisa": 20000, "payable_paisa": 60000,
                "inventory_paisa": 80000, "net_sales_paisa": 30000, "cogs_paisa": 20000}
    assert {key: stats[key] for key in expected} == expected
    assert quantity(stats, shop.product_id) == 8
    assert [row["kind"] for row in stats["recent"]] == [
        "supplier_payment", "customer_receipt", "sale", "purchase", "opening",
    ]
    with shop.session(readonly=True) as (conn, _, _):
        evidence = conn.execute("""
            SELECT event_id::text, delta_paisa FROM report_customer_entries WHERE party_id = %s
        """, (shop.customer_id,)).fetchall()
    assert {row["event_id"]: row["delta_paisa"] for row in evidence} == {
        sale: 30000, stats["recent"][1]["event_id"]: -10000,
    }


def test_targeted_then_oldest_first_settles_credit_residuals_and_preserves_receipts(shop):
    first = credit_document(shop, "purchase", 1, 7000, paid=2000)
    second = credit_document(shop, "purchase", 1, 9000)
    party = shop.supplier_id
    targeted = review_payment(shop, party, 1000, second)
    assert targeted["invoice_id"] == second
    assert targeted["allocations"] == [allocation(shop, second, 1000)]
    key = str(uuid4())
    paid = approve(shop, targeted, key)
    original = detail(shop, paid["event_id"])

    automatic = review_payment(shop, party, 11000)
    expected = [allocation(shop, first, 5000), allocation(shop, second, 6000)]
    assert automatic["allocations"] == expected
    next_payment = approve(shop, automatic)["event_id"]
    assert detail(shop, next_payment)["allocations"] == expected
    assert approve(shop, targeted, key) == paid
    assert detail(shop, paid["event_id"]) == original
    assert statement(shop, party)["entries"] == [
        entry(shop, first, "purchase", 5000, 5000, 0),
        entry(shop, second, "purchase", 9000, 14000, 2000),
        entry(shop, paid["event_id"], "supplier_payment", -1000, 13000, None),
        entry(shop, next_payment, "supplier_payment", -11000, 2000, None),
    ]


@pytest.mark.parametrize("change", ["allocations_only", "balance_only", "cash"])
def test_confirm_rechecks_review_and_requires_new_revision(shop, change):
    first = credit_document(shop, "purchase", 1, 5000)
    second = credit_document(shop, "purchase", 1, 7000)
    party = shop.supplier_id
    review = review_payment(shop, party, 8000)
    assert review["issues"] == []
    if change == "cash":
        post(shop, invoice("purchase", [line(shop.product_id, 1, 98000)], 98000))
    else:
        if change == "allocations_only":
            # Replace 1000 of old debt with 1000 of new debt, leaving the displayed total intact.
            approve(shop, review_payment(shop, party, 1000, first))
        credit_document(shop, "purchase", 1, 1000)
    before = balances(shop)
    key = str(uuid4())
    with pytest.raises(Problem) as conflict:
        approve(shop, review, key)
    assert conflict.value.status == 409
    assert balances(shop) == before

    revised = revise_payment(shop, review, party, 2000 if change == "cash" else 8000)
    assert revised["version"] == review["version"] + 1 and revised["issues"] == []
    if change == "allocations_only":
        assert revised["balance_before_paisa"] == review["balance_before_paisa"]
        assert revised["allocations"] == [allocation(shop, first, 4000), allocation(shop, second, 4000)]
    elif change == "balance_only":
        assert revised["balance_before_paisa"] == review["balance_before_paisa"] + 1000
        assert revised["allocations"] == review["allocations"]
    with pytest.raises(Problem) as old_version:
        approve(shop, review, key)
    assert old_version.value.status == 409
    assert approve(shop, revised, key)["total_paisa"] == revised["amount_paisa"]


@pytest.mark.parametrize("reason", ["cash", "party_debt", "selected_debt"])
def test_blocked_reviews_do_not_post_and_can_be_corrected(shop, reason):
    first = credit_document(shop, "purchase", 1, 5000)
    credit_document(shop, "purchase", 1, 120000 if reason == "cash" else 7000)
    selected = first if reason == "selected_debt" else None
    amount = {"cash": 100001, "party_debt": 12001, "selected_debt": 5001}[reason]
    before = balances(shop)
    review = review_payment(shop, shop.supplier_id, amount, selected)
    assert review["issues"]
    with pytest.raises(Problem) as blocked:
        approve(shop, review)
    assert blocked.value.status == 422
    assert balances(shop) == before
    revised = revise_payment(shop, review, shop.supplier_id, 5000, selected)
    assert revised["issues"] == [] and revised["version"] > review["version"]
    assert approve(shop, revised)["total_paisa"] == 5000


def test_blocked_review_cannot_silently_become_postable(shop):
    party = shop.supplier_id
    credit_document(shop, "purchase", 1, 1000)
    blocked = review_payment(shop, party, 1200)
    assert blocked["issues"]
    credit_document(shop, "purchase", 1, 200)
    before = balances(shop)
    with pytest.raises(Problem) as error:
        approve(shop, blocked)
    assert error.value.status == 422 and balances(shop) == before
    refreshed = revise_payment(shop, blocked, party, 1200)
    assert refreshed["issues"] == []
    approve(shop, refreshed)
    assert statement(shop, party)["balance_paisa"] == 0


def test_competing_receipts_for_same_invoice_post_once(shop):
    credit_document(shop, "purchase", 1, 1000)
    sale = credit_document(shop, "sale", 1, 3000)
    reviews = [review_payment(shop, shop.customer_id, 3000, sale) for _ in range(2)]
    results = concurrent_confirmations(shop, reviews, [str(uuid4()), str(uuid4())])
    receipts = [row for row in results if isinstance(row, dict)]
    assert len(receipts) == 1
    assert [err.status for err in results if isinstance(err, Problem)] == [409]
    stats = balances(shop)
    assert stats["cash_paisa"] == 103000 and stats["receivable_paisa"] == 0
    assert len(stats["recent"]) == 4
    assert statement(shop, shop.customer_id)["entries"] == [
        entry(shop, sale, "sale", 3000, 3000, 0),
        entry(shop, receipts[0]["event_id"], "customer_receipt", -3000, 0, None),
    ]


def test_cash_only_documents_and_unposted_payments_leave_statement_empty(shop):
    credit_document(shop, "purchase", 1, 2000, paid=2000)
    credit_document(shop, "sale", 1, 3000, paid=3000)
    for party in (shop.supplier_id, shop.customer_id):
        assert review_payment(shop, party, 50)["issues"]
        result = statement(shop, party)
        assert result["entries"] == [] and result["balance_paisa"] == 0


def test_settlement_references_are_scoped_to_shop_party_and_document_kind(shop, new_shop):
    other = new_shop()
    foreign = credit_document(other, "purchase", 1, 5000)
    with shop.session() as (conn, shop_id, _):
        another_supplier = add_party(conn, shop_id, {"name": "Farah", "role": "supplier"})["id"]
    wrong_party = credit_document(shop, "purchase", 1, 5000, party=another_supplier)
    sale = credit_document(shop, "sale", 1, 8000)
    payment = approve(shop, review_payment(shop, shop.customer_id, 1000))["event_id"]
    before = balances(shop)
    for party, amount, selected in (
        (other.supplier_id, 1, None),
        (str(uuid4()), 1, None),
        (shop.supplier_id, 1, str(uuid4())),
        (shop.supplier_id, 1, foreign),
        (shop.supplier_id, 1, wrong_party),
        (shop.supplier_id, 1, sale),
        (shop.customer_id, 1, payment),
    ):
        with pytest.raises(Problem) as missing:
            review_payment(shop, party, amount, selected)
        assert missing.value.status == 404
    with pytest.raises(Problem) as missing_party:
        statement(shop, other.supplier_id)
    assert missing_party.value.status == 404
    foreign_review = review_payment(other, other.supplier_id, 1000)
    with pytest.raises(Problem) as missing_draft:
        revise_payment(shop, foreign_review, shop.supplier_id, 1000)
    assert missing_draft.value.status == 404
    with pytest.raises(Problem) as missing_confirm:
        approve(shop, foreign_review)
    assert missing_confirm.value.status == 404
    with pytest.raises(Problem) as missing_receipt:
        detail(other, payment)
    assert missing_receipt.value.status == 404
    assert balances(shop) == before
    assert statement(other, other.supplier_id)["balance_paisa"] == 5000


@pytest.mark.parametrize("invalid", [
    {"party_id": "malformed"}, {"invoice_id": "malformed"}, {"amount_paisa": True},
    {"amount_paisa": "100"}, {"amount_paisa": 1.5}, {"amount_paisa": 0}, {"amount_paisa": -1},
    {"amount_paisa": 2**63},
])
def test_malformed_settlement_input(shop, invalid):
    with pytest.raises(Problem) as rejected, shop.session() as (conn, shop_id, actor):
        create_settlement(conn, shop_id, actor, {**payment_input(shop.customer_id, 100), **invalid})
    assert rejected.value.status == 422


def test_draft_editors_preserve_draft_type(shop):
    bill = credit_document(shop, "purchase", 1, 1000)
    payment = review_payment(shop, shop.supplier_id, 400)
    payload = invoice("purchase", [line(shop.product_id, 1, 500)], 500)
    merchandise = draft(shop, payload)
    with pytest.raises(Problem), shop.session() as (conn, shop_id, actor):
        edit_draft(conn, shop_id, actor, payment["id"], payment["version"], payload)
    with pytest.raises(Problem):
        revise_payment(shop, merchandise, shop.supplier_id, 300)
    # Rejected edits must leave the original versions and contents approvable.
    actual = approve(shop, payment)
    assert detail(shop, actual["event_id"])["allocations"] == [allocation(shop, bill, 400)]
    assert approve(shop, merchandise)["total_paisa"] == 500
