"""Cash, bank and wallet: split payments on sales and purchases, tenders on receipts and payments."""

from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_settlement, edit_settlement, receipt_detail
from qwiklog.ledger.drafts import insert_draft, save_revision
from test_posting import approve, balances, concurrent_confirmations, draft, invoice, line, post


def paid(payload, *payments):
    return {**payload, "payments": [{"tender": tender, "amount_paisa": amount} for tender, amount in payments]}


def tenders_of(shop):
    stats = balances(shop)
    return stats["cash_paisa"], stats["bank_paisa"], stats["wallet_paisa"]


def detail(shop, receipt):
    with shop.session() as (conn, shop_id, _):
        return receipt_detail(conn, shop_id, receipt["event_id"])


@pytest.fixture
def stocked(shop):
    """Ten bottles bought for PKR 1,000 in cash: the shop holds 0 cash, 10 bottles."""
    post(shop, invoice("purchase", [line(shop.product_id, 10, 10000)], 100000))
    return shop


def test_a_sale_split_across_three_tenders_and_credit(stocked):
    sale = invoice("sale", [line(stocked.product_id, 4, 15000)], 45000, party=stocked.customer_id)
    receipt = post(stocked, paid(sale, ("cash", 10000), ("bank", 20000), ("wallet", 15000)))
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (60000, 15000)
    assert tenders_of(stocked) == (10000, 20000, 15000)
    record = detail(stocked, receipt)
    assert record["payments"] == [{"tender": "cash", "amount_paisa": 10000},
                                  {"tender": "bank", "amount_paisa": 20000},
                                  {"tender": "wallet", "amount_paisa": 15000}]
    assert record["paid_paisa"] == 45000 and record["due_paisa"] == 15000


def test_a_purchase_split_across_tenders(stocked):
    post(stocked, paid(invoice("sale", [line(stocked.product_id, 6, 15000)], 90000), ("bank", 50000),
                       ("wallet", 30000), ("cash", 10000)))
    assert tenders_of(stocked) == (10000, 50000, 30000)
    buy = invoice("purchase", [line(stocked.product_id, 5, 10000)], 45000, party=stocked.supplier_id)
    receipt = post(stocked, paid(buy, ("cash", 5000), ("bank", 20000), ("wallet", 20000)))
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (50000, 5000)
    assert tenders_of(stocked) == (5000, 30000, 10000)
    assert balances(stocked)["payable_paisa"] == 5000


def test_no_payments_list_means_all_cash_and_gives_the_same_books(stocked):
    plain = post(stocked, invoice("sale", [line(stocked.product_id, 1, 15000)], 15000))
    listed = post(stocked, paid(invoice("sale", [line(stocked.product_id, 1, 15000)], 15000), ("cash", 15000)))
    assert detail(stocked, plain)["payments"] == detail(stocked, listed)["payments"] == [
        {"tender": "cash", "amount_paisa": 15000}]
    assert tenders_of(stocked) == (30000, 0, 0)


@pytest.mark.parametrize("payments", [
    [("cash", 5000), ("bank", 4000)],                    # adds up to less than paid
    [("cash", 5000), ("bank", 6000)],                    # adds up to more
    [("cash", 5000), ("cash", 4000), ("bank", 1000)],    # a tender twice
    [("cash", 10000), ("bank", 0)],                      # a zero leg
    [("cheque", 10000)],                                 # a tender the shop does not have
    [],                                                  # paid, but not with anything
])
@pytest.mark.parametrize("kind", ["sale", "purchase"])
def test_payments_that_do_not_describe_the_amount_paid_block_approval(stocked, kind, payments):
    entry = paid(invoice(kind, [line(stocked.product_id, 1, 15000)], 10000, party=stocked.customer_id
                         if kind == "sale" else stocked.supplier_id), *payments)
    review = draft(stocked, entry)
    assert review["issues"]
    before = balances(stocked)
    with pytest.raises(Problem) as refused:
        approve(stocked, review)
    assert refused.value.status == 422 and balances(stocked) == before


def test_a_total_filled_in_by_the_reading_cannot_be_split_without_being_entered_again(stocked):
    entry = {**paid(invoice("sale", [line(stocked.product_id, 1, 15000)], 15000), ("cash", 15000)),
             "paid_source": "total"}
    assert any("filled in" in issue for issue in draft(stocked, entry)["issues"])


@pytest.mark.parametrize("bad", [{"payments": "cash"}, {"payments": [{"tender": "cash"}]},
                                 {"payments": [{"tender": "cash", "amount_paisa": 1, "note": "x"}]},
                                 {"payments": ["cash"]}])
def test_malformed_payments_are_refused_outright(stocked, bad):
    with pytest.raises(Problem) as refused:
        draft(stocked, {**invoice("sale", [line(stocked.product_id, 1, 15000)], 15000), **bad})
    assert refused.value.status == 422


def test_a_purchase_cannot_take_a_tender_below_zero_while_cash_is_enough(stocked):
    post(stocked, invoice("sale", [line(stocked.product_id, 2, 15000)], 30000))
    before = balances(stocked)
    assert tenders_of(stocked) == (30000, 0, 0)
    entry = paid(invoice("purchase", [line(stocked.product_id, 1, 10000)], 10000), ("bank", 10000))
    review = draft(stocked, entry)
    assert any("bank" in issue for issue in review["issues"])
    with pytest.raises(Problem) as refused:
        approve(stocked, review)
    assert refused.value.status == 422 and balances(stocked) == before
    # The same purchase paid from the cash that is there.
    assert approve(stocked, draft(stocked, paid(entry, ("cash", 10000))))["total_paisa"] == 10000


def test_a_receipt_goes_into_the_tender_it_names(stocked):
    post(stocked, invoice("sale", [line(stocked.product_id, 4, 15000)], 0, party=stocked.customer_id))
    for amount, tender in ((10000, "bank"), (5000, "wallet"), (3000, "cash")):
        with stocked.session() as (conn, shop_id, actor):
            review = create_settlement(conn, shop_id, actor, {
                "party_id": stocked.customer_id, "amount_paisa": amount, "tender": tender})
        assert review["tender"] == tender
        receipt = approve(stocked, review)
        assert detail(stocked, receipt)["payments"] == [{"tender": tender, "amount_paisa": amount}]
    assert tenders_of(stocked) == (3000, 10000, 5000)
    assert balances(stocked)["receivable_paisa"] == 60000 - 18000


def test_a_supplier_payment_comes_out_of_the_tender_it_names(stocked):
    post(stocked, paid(invoice("sale", [line(stocked.product_id, 6, 15000)], 90000), ("bank", 50000),
                       ("wallet", 40000)))
    post(stocked, invoice("purchase", [line(stocked.product_id, 5, 10000)], 0, party=stocked.supplier_id))
    with stocked.session() as (conn, shop_id, actor):
        review = create_settlement(conn, shop_id, actor, {
            "party_id": stocked.supplier_id, "amount_paisa": 45000, "tender": "wallet"})
    assert any("wallet" in issue for issue in review["issues"])      # 40000 is in the wallet
    with pytest.raises(Problem) as refused:
        approve(stocked, review)
    assert refused.value.status == 422
    with stocked.session() as (conn, shop_id, actor):
        review = edit_settlement(conn, shop_id, actor, review["id"], review["version"], {
            "party_id": stocked.supplier_id, "amount_paisa": 45000, "tender": "bank"})
    assert review["issues"] == []
    approve(stocked, review)
    assert tenders_of(stocked) == (0, 5000, 40000) and balances(stocked)["payable_paisa"] == 5000


def test_an_unknown_tender_on_a_settlement_is_refused(stocked):
    with pytest.raises(Problem) as refused, stocked.session() as (conn, shop_id, actor):
        create_settlement(conn, shop_id, actor, {
            "party_id": stocked.customer_id, "amount_paisa": 100, "tender": "cheque"})
    assert refused.value.status == 422


def test_a_settlement_draft_saved_before_tenders_existed_is_paid_in_cash(stocked):
    post(stocked, invoice("sale", [line(stocked.product_id, 2, 15000)], 0, party=stocked.customer_id))
    with stocked.session() as (conn, shop_id, actor):
        review = create_settlement(conn, shop_id, actor, {"party_id": stocked.customer_id, "amount_paisa": 7000})
        old = {key: value for key, value in review.items() if key not in ("id", "version", "status", "tender")}
        draft_id = insert_draft(conn, shop_id, actor, "Cash settlement")
        save_revision(conn, shop_id, actor, draft_id, 1, {"draft_type": "settlement", **old})
    receipt = approve(stocked, {"id": draft_id, "version": 1})
    assert detail(stocked, receipt)["payments"] == [{"tender": "cash", "amount_paisa": 7000}]
    assert tenders_of(stocked) == (7000, 0, 0)


def test_competing_purchases_cannot_both_spend_the_same_bank_money(stocked):
    post(stocked, paid(invoice("sale", [line(stocked.product_id, 4, 15000)], 60000), ("bank", 60000)))
    buy = paid(invoice("purchase", [line(stocked.product_id, 1, 40000)], 40000), ("bank", 40000))
    results = concurrent_confirmations(stocked, [draft(stocked, buy), draft(stocked, buy)], [str(uuid4()), str(uuid4())])
    assert sum(isinstance(result, Problem) for result in results) == 1
    assert tenders_of(stocked) == (0, 20000, 0)
