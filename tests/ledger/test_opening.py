"""Opening balances: stock, tenders and the debts a shop already has, and settling one of them."""

from decimal import Decimal
from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_entry, create_settlement, edit_entry, party_statement, receipt_detail
from qwiklog.platform.catalog import add_product
from test_entries import new_entry
from test_posting import approve, balances, invoice, line, post, quantity


def opening(**fields):
    return {"kind": "opening", **fields}


def stocked(product_id, count, cost):
    return {"product_id": product_id, "quantity": str(count), "cost_paisa": cost}


def put(*tenders):
    return [{"tender": tender, "amount_paisa": amount} for tender, amount in tenders]


def detail(shop, receipt):
    with shop.session() as (conn, shop_id, _):
        return receipt_detail(conn, shop_id, receipt["event_id"])


def refused(shop, review, status):
    before = balances(shop)
    with pytest.raises(Problem) as problem:
        approve(shop, review)
    assert problem.value.status == status
    assert balances(shop) == before


def new_product(shop, name):
    with shop.session() as (conn, shop_id, _):
        return add_product(conn, shop_id, {"name": name, "unit": "kg", "sale_price_paisa": 20000})["id"]


def test_opening_stock_and_tenders_post_together_and_the_card_shows_them(shop):
    review = new_entry(shop, opening(stock=[stocked(shop.product_id, 10, 100001)],
                                     tenders=put(("bank", 50000), ("wallet", 2500))))
    assert review["issues"] == [] and review["total_paisa"] == 152501
    effects = review["effects"]
    assert [(s["name"], s["before"], s["change"], s["after"]) for s in effects["stock"]] == [
        ("Full Cream Milk 1 L", "0", "10", "10")]
    assert effects["tenders"] == [{"tender": "bank", "before": 0, "change": 50000, "after": 50000},
                                  {"tender": "wallet", "before": 0, "change": 2500, "after": 2500}]
    assert effects["party"] is None

    receipt = approve(shop, review)
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (152501, 0)
    stats = balances(shop)
    assert (stats["cash_paisa"], stats["bank_paisa"], stats["wallet_paisa"]) == (100000, 50000, 2500)
    assert stats["inventory_paisa"] == 100001 and quantity(stats, shop.product_id) == 10
    record = detail(shop, receipt)
    assert record["kind"] == "opening" and record["paid_paisa"] == 0
    assert [(row["account"], row["delta_paisa"]) for row in record["journal"]] == [
        ("inventory", 100001), ("bank", 50000), ("wallet", 2500), ("opening_equity", -152501)]
    assert [(row["quantity"], row["unit_price_paisa"], row["net_paisa"]) for row in record["lines"]] == [
        ("10", 10000, 100001)]
    # The opening cost is the moving-average cost: selling 2 of 10 issues 2/10 of 100001, rounded.
    post(shop, invoice("sale", [line(shop.product_id, 2, 15000)], 30000))
    assert balances(shop)["cogs_paisa"] == 20000


@pytest.mark.parametrize("count, cost, unit_price", [(3, 1000, 333), (3, 5, 2), (2, 5, 3), (4, 1, 0)])
def test_the_unit_price_of_an_opening_line_is_cost_over_quantity_rounded_half_up(shop, count, cost, unit_price):
    receipt = approve(shop, new_entry(shop, opening(stock=[stocked(shop.product_id, count, cost)])))
    assert detail(shop, receipt)["lines"][0]["unit_price_paisa"] == unit_price
    assert detail(shop, receipt)["lines"][0]["net_paisa"] == cost


def test_several_products_in_one_opening(shop):
    rice = new_product(shop, "Rice")
    receipt = approve(shop, new_entry(shop, opening(stock=[stocked(shop.product_id, "2.5", 5000),
                                                           stocked(rice, 40, 80000)])))
    stats = balances(shop)
    assert quantity(stats, shop.product_id) == Decimal("2.5") and quantity(stats, rice) == 40
    assert stats["inventory_paisa"] == 85000 and receipt["total_paisa"] == 85000


@pytest.mark.parametrize("stock, message", [
    ([{"product_id": None, "quantity": "5"}], "Line 1: enter what this stock cost."),
    ([{"product_id": None, "quantity": "5", "cost_paisa": 0}], "Line 1: enter what this stock cost."),
    ([{"product_id": None, "quantity": "0", "cost_paisa": 100}], "Line 1: enter a positive quantity"),
    ([{"product_id": None, "quantity": "1.2345678", "cost_paisa": 100}], "Line 1: enter a positive quantity"),
    ([{"product_id": str(uuid4()), "quantity": "5", "cost_paisa": 100}], "Line 1: choose a product from this shop."),
])
def test_a_stock_line_that_is_incomplete_blocks_approval_and_is_not_a_refusal(shop, stock, message):
    stock = [{**item, "product_id": item["product_id"] or shop.product_id} for item in stock]
    review = new_entry(shop, opening(stock=stock))
    assert len(review["issues"]) == 1 and review["issues"][0].startswith(message)
    assert review["effects"]["stock"] == [] and review["total_paisa"] is None
    refused(shop, review, 422)


def test_other_issues_an_opening_can_have(shop):
    cases = {
        "nothing at all": (opening(), "Enter opening stock, a tender balance or a debt."),
        "zero tender": (opening(tenders=put(("bank", 0))), "Enter a positive amount for each tender."),
        "duplicate tender": (opening(tenders=put(("bank", 5), ("bank", 6))), "Each tender can appear only once."),
        "unknown tender": (opening(tenders=put(("cheque", 5))), "Choose cash, bank or wallet for each tender."),
        "stock with a debt": (opening(stock=[stocked(shop.product_id, 1, 5)], party_id=shop.customer_id,
                                      amount_paisa=5), "An opening debt has no stock or tender balances."),
        "no amount": (opening(party_id=shop.customer_id), "Enter the amount owed."),
        "amount alone": (opening(amount_paisa=5), "Choose the customer or supplier who owes or is owed."),
        "zero amount": (opening(party_id=shop.customer_id, amount_paisa=0), "Enter the amount owed."),
        "unknown party": (opening(party_id=str(uuid4()), amount_paisa=5), "Choose a party from this shop."),
        "date without a reason": (opening(tenders=put(("bank", 5)), reference_date="2020-01-01"),
                                  "Give the reason for the earlier date."),
    }
    for name, (entry, message) in cases.items():
        review = new_entry(shop, entry)
        assert message in review["issues"], name
        refused(shop, review, 422)


def test_stock_for_a_product_that_already_moved_is_refused_with_a_pointer(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 1, 1000)], 1000))
    review = new_entry(shop, opening(stock=[stocked(shop.product_id, 5, 5000)]))
    assert review["issues"] == ["Line 1: Full Cream Milk 1 L already has stock movements, so opening stock "
                                "would count the same goods twice. Post a stock count or a correction instead."]
    refused(shop, review, 422)


def test_a_product_opened_once_cannot_be_opened_again(shop):
    approve(shop, new_entry(shop, opening(stock=[stocked(shop.product_id, 5, 5000)])))
    again = new_entry(shop, opening(stock=[stocked(shop.product_id, 5, 5000)]))
    assert again["issues"] and "stock count" in again["issues"][0]


def test_a_tender_that_has_an_opening_amount_is_refused_with_a_pointer(shop):
    review = new_entry(shop, opening(tenders=put(("cash", 500), ("bank", 700))))   # the shop opened with cash
    assert review["issues"] == ["The cash balance already has an opening amount, so a second one would "
                                "count it twice. Post a correction instead."]
    refused(shop, review, 422)
    approve(shop, new_entry(shop, opening(tenders=put(("bank", 700)))))
    second = new_entry(shop, opening(tenders=put(("bank", 100), ("wallet", 100))))
    assert second["issues"] == ["The bank balance already has an opening amount, so a second one would "
                                "count it twice. Post a correction instead."]


def test_a_product_that_moves_after_the_preview_stops_the_approval(shop):
    review = new_entry(shop, opening(stock=[stocked(shop.product_id, 5, 5000)]))
    post(shop, invoice("purchase", [line(shop.product_id, 1, 1000)], 1000))
    refused(shop, review, 409)


def test_a_customer_debt_is_an_opening_document_and_a_supplier_debt_too(shop):
    review = new_entry(shop, opening(party_id=shop.customer_id, amount_paisa=60000))
    assert review["issues"] == [] and review["total_paisa"] == 60000
    assert review["effects"] == {"stock": [], "tenders": [], "credit_paisa": 0, "refund_paisa": 0, "dependents": [],
                                 "party": {"id": shop.customer_id, "name": "Aslam", "before": 0,
                                           "change": 60000, "after": 60000}}
    receipt = approve(shop, review)
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (60000, 60000)
    assert [(row["account"], row["delta_paisa"], row["party_id"]) for row in detail(shop, receipt)["journal"]] == [
        ("receivable", 60000, shop.customer_id), ("opening_equity", -60000, None)]

    owed = new_entry(shop, opening(party_id=shop.supplier_id, amount_paisa=45000))
    assert owed["effects"]["party"] == {"id": shop.supplier_id, "name": "Noor", "before": 0,
                                        "change": 45000, "after": 45000}
    receipt = approve(shop, owed)
    assert [(row["account"], row["delta_paisa"]) for row in detail(shop, receipt)["journal"]] == [
        ("opening_equity", 45000), ("payable", -45000)]
    stats = balances(shop)
    assert (stats["receivable_paisa"], stats["payable_paisa"], stats["cash_paisa"]) == (60000, 45000, 100000)
    with shop.session() as (conn, shop_id, _):
        books = {row["account"]: int(row["total"]) for row in conn.execute(
            "SELECT account, sum(delta_paisa) AS total FROM ledger_journal WHERE shop_id = %s GROUP BY account",
            (shop_id,)).fetchall()}
    assert books["opening_equity"] == -100000 - 60000 + 45000


def test_an_opening_debt_is_settled_by_a_payment_that_allocates_to_it(shop):
    debt = approve(shop, new_entry(shop, opening(party_id=shop.customer_id, amount_paisa=60000)))
    owed = approve(shop, new_entry(shop, opening(party_id=shop.supplier_id, amount_paisa=45000)))
    with shop.session() as (conn, shop_id, actor):
        receipt = create_settlement(conn, shop_id, actor, {"party_id": shop.customer_id, "amount_paisa": 25000})
        payment = create_settlement(conn, shop_id, actor, {"party_id": shop.supplier_id, "amount_paisa": 45000,
                                                           "tender": "cash"})
    assert [(a["invoice_id"], a["amount_paisa"]) for a in receipt["allocations"]] == [(debt["event_id"], 25000)]
    assert receipt["balance_before_paisa"] == 60000 and receipt["balance_after_paisa"] == 35000
    approve(shop, receipt)
    approve(shop, payment)
    with shop.session() as (conn, shop_id, _):
        statement = party_statement(conn, shop_id, shop.customer_id)
        paid = party_statement(conn, shop_id, shop.supplier_id)
        allocations = conn.execute("SELECT invoice_id::text, amount_paisa FROM ledger_allocations").fetchall()
    assert [(e["kind"], e["delta_paisa"], e["balance_paisa"], e["outstanding_paisa"]) for e in statement["entries"]] == [
        ("opening", 60000, 60000, 35000), ("customer_receipt", -25000, 35000, None)]
    assert [(e["kind"], e["balance_paisa"], e["outstanding_paisa"]) for e in paid["entries"]] == [
        ("opening", 45000, 0), ("supplier_payment", 0, None)]
    assert sorted((row["invoice_id"], row["amount_paisa"]) for row in allocations) == sorted(
        [(debt["event_id"], 25000), (owed["event_id"], 45000)])
    stats = balances(shop)
    assert (stats["receivable_paisa"], stats["payable_paisa"], stats["cash_paisa"]) == (35000, 0, 100000 + 25000 - 45000)
    with shop.session() as (conn, shop_id, actor):                            # only 35,000 is still owed
        over = create_settlement(conn, shop_id, actor, {"party_id": shop.customer_id, "amount_paisa": 35001})
    assert over["issues"]
    refused(shop, over, 422)


def test_an_edited_opening_is_a_new_version_and_the_old_one_cannot_post(shop):
    first = new_entry(shop, opening(tenders=put(("bank", 100))))
    with shop.session() as (conn, shop_id, actor):
        second = edit_entry(conn, shop_id, actor, first["id"], 1, opening(tenders=put(("bank", 200))))
    refused(shop, first, 409)
    assert approve(shop, second)["total_paisa"] == 200


def test_the_reason_and_the_earlier_date_are_kept_on_the_event(shop):
    review = new_entry(shop, opening(tenders=put(("wallet", 900)), reason="Found in the old register",
                                     reference_date="2026-01-05"))
    assert review["issues"] == []
    record = detail(shop, approve(shop, review))
    assert (record["reason"], record["reference_date"]) == ("Found in the old register", "2026-01-05")


def test_the_draft_text_is_a_fixed_label(shop):
    review = new_entry(shop, opening(tenders=put(("bank", 100))))
    with shop.session() as (conn, shop_id, _):
        text = conn.execute("SELECT text FROM ledger_drafts WHERE id = %s", (review["id"],)).fetchone()["text"]
    assert text == "Opening balances"


def test_malformed_input_is_refused(shop):
    for body in (opening(stock="all"), opening(tenders=[5]), opening(stock=[stocked(shop.product_id, 1, 1)], extra=1),
                 opening(stock=[{"product_id": "x", "quantity": "1", "cost_paisa": 1}]),
                 opening(party_id="x", amount_paisa=1), opening(party_id=shop.customer_id, amount_paisa=-1)):
        with pytest.raises(Problem) as problem, shop.session() as (conn, shop_id, actor):
            create_entry(conn, shop_id, actor, body)
        assert problem.value.status == 422, body
    with shop.session() as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM ledger_drafts WHERE text = 'Opening balances'"
                            ).fetchone()["n"] == 0

