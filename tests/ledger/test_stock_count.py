"""Stock counts: the books are brought to what the shelf holds. A shortage costs the moving average,
a surplus is valued by the owner, and the expected quantity is what the books held before the count."""

from decimal import Decimal
from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_entry, edit_entry, receipt_detail
from qwiklog.platform.catalog import add_product
from test_entries import new_entry
from test_posting import approve, balances, invoice, line, post, quantity


def counted(product_id, count, value=None):
    return {"product_id": product_id, "counted_quantity": str(count), **({} if value is None else {"value_paisa": value})}


def stock_count(*lines, **fields):
    return {"kind": "stock_count", "reason": "Shelf count", "lines": list(lines), **fields}


def opening_stock(shop, product_id, count, cost):
    approve(shop, new_entry(shop, {"kind": "opening", "stock": [
        {"product_id": product_id, "quantity": str(count), "cost_paisa": cost}]}))


def new_product(shop, name):
    with shop.session() as (conn, shop_id, _):
        return add_product(conn, shop_id, {"name": name, "unit": "kg", "sale_price_paisa": 20000})["id"]


def detail(shop, receipt):
    with shop.session() as (conn, shop_id, _):
        return receipt_detail(conn, shop_id, receipt["event_id"])


def events(shop):
    with shop.session() as (conn, _, _):
        return conn.execute("SELECT count(*) AS n FROM ledger_events WHERE kind = 'stock_count'").fetchone()["n"]


def refused(shop, review, status):
    before = balances(shop)
    with pytest.raises(Problem) as problem:
        approve(shop, review)
    assert problem.value.status == status
    assert balances(shop) == before and events(shop) == 0


@pytest.fixture
def ten(shop):
    """Ten bottles opened at PKR 1,000 in all: 10,000 paisa a bottle."""
    opening_stock(shop, shop.product_id, 10, 100000)
    return shop


def test_a_shortage_takes_the_moving_average_cost_out_of_stock_into_shrinkage(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 7)))
    assert review["issues"] == [] and review["total_paisa"] == 30000
    assert review["effects"] == {
        "stock": [{"product_id": ten.product_id, "name": "Full Cream Milk 1 L", "unit": "bottle",
                   "before": "10", "change": "-3", "after": "7"}],
        "tenders": [], "party": None, "credit_paisa": 0, "refund_paisa": 0, "dependents": []}
    receipt = approve(ten, review)
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (30000, 0)
    stats = balances(ten)
    assert quantity(stats, ten.product_id) == 7 and stats["inventory_paisa"] == 70000
    record = detail(ten, receipt)
    assert record["kind"] == "stock_count" and record["reason"] == "Shelf count" and record["paid_paisa"] == 0
    assert [(row["account"], row["delta_paisa"]) for row in record["journal"]] == [("shrinkage", 30000),
                                                                                    ("inventory", -30000)]
    with ten.session() as (conn, _, _):
        stored = conn.execute(
            """SELECT l.quantity, l.counted_quantity, l.expected_quantity, l.stock_delta, l.stock_value_delta_paisa,
                      l.unit_price_paisa, l.gross_paisa, l.net_paisa
               FROM ledger_lines l WHERE l.event_id = %s""", (receipt["event_id"],)).fetchone()
    assert dict(stored) == {"quantity": Decimal("3"), "counted_quantity": Decimal("7"),
                            "expected_quantity": Decimal("10"), "stock_delta": Decimal("-3"),
                            "stock_value_delta_paisa": -30000, "unit_price_paisa": 0, "gross_paisa": 0, "net_paisa": 0}


def test_the_moving_average_of_a_shortage_is_rounded_and_zero_takes_the_rest(shop):
    opening_stock(shop, shop.product_id, 3, 1000)
    approve(shop, new_entry(shop, stock_count(counted(shop.product_id, 2))))      # one of three: 333.33 -> 333
    assert balances(shop)["inventory_paisa"] == 667
    review = new_entry(shop, stock_count(counted(shop.product_id, 0)))              # all that is left: 667
    assert review["total_paisa"] == 667
    approve(shop, review)
    stats = balances(shop)
    assert quantity(stats, shop.product_id) == 0 and stats["inventory_paisa"] == 0


def test_a_fractional_count(shop):
    opening_stock(shop, shop.product_id, "2.5", 5000)
    review = new_entry(shop, stock_count(counted(shop.product_id, "2.25")))
    assert (review["effects"]["stock"][0]["change"], review["total_paisa"]) == ("-0.25", 500)
    approve(shop, review)
    assert quantity(balances(shop), shop.product_id) == Decimal("2.25")


def test_a_surplus_is_valued_by_the_owner_and_the_card_only_offers_the_moving_average(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 12)))
    assert review["issues"] == ["Line 1: enter the value of the 2 extra units."]
    assert review["total_paisa"] is None and review["input"] == stock_count(counted(ten.product_id, 12))
    (row,) = review["effects"]["stock"]
    assert (row["before"], row["change"], row["after"], row["average_value_paisa"]) == ("10", "2", "12", 20000)
    refused(ten, review, 422)

    review = new_entry(ten, stock_count(counted(ten.product_id, 12, 25000)))     # not the offered 20,000
    assert review["issues"] == [] and review["total_paisa"] == 25000
    assert review["effects"]["stock"][0]["average_value_paisa"] == 20000
    receipt = approve(ten, review)
    stats = balances(ten)
    assert quantity(stats, ten.product_id) == 12 and stats["inventory_paisa"] == 125000
    assert [(row["account"], row["delta_paisa"]) for row in detail(ten, receipt)["journal"]] == [
        ("inventory", 25000), ("count_gain", -25000)]


def test_the_average_on_offer_is_the_total_for_the_surplus_and_is_what_value_paisa_means(shop):
    opening_stock(shop, shop.product_id, 3, 1000)                  # 333.33 a unit
    review = new_entry(shop, stock_count(counted(shop.product_id, 5)))
    offered = review["effects"]["stock"][0]["average_value_paisa"]
    assert offered == 667                                         # 1000 x 2 / 3 rounded half up: not per unit (333)
    tapped = new_entry(shop, stock_count(counted(shop.product_id, 5, offered)))
    assert tapped["issues"] == [] and tapped["total_paisa"] == 667
    approve(shop, tapped)
    assert balances(shop)["inventory_paisa"] == 1667


def test_a_surplus_of_a_product_with_no_stock_offers_no_average(shop):
    rice = new_product(shop, "Rice")
    review = new_entry(shop, stock_count(counted(rice, 5)))
    (row,) = review["effects"]["stock"]
    assert (row["before"], row["after"], row.get("average_value_paisa")) == ("0", "5", None)
    assert review["issues"] == ["Line 1: enter the value of the 5 extra units."]
    assert approve(shop, new_entry(shop, stock_count(counted(rice, 5, 4000))))["total_paisa"] == 4000
    assert balances(shop)["inventory_paisa"] == 4000
    assert new_entry(shop, stock_count(counted(rice, 6)))["effects"]["stock"][0]["average_value_paisa"] == 800


def test_several_products_in_one_count_post_one_event(ten):
    rice = new_product(ten, "Rice")
    sugar = new_product(ten, "Sugar")
    opening_stock(ten, rice, 4, 8000)
    review = new_entry(ten, stock_count(counted(ten.product_id, 9), counted(rice, 5, 3000),
                                        counted(sugar, 0)))                       # sugar matches, no line
    assert review["issues"] == [] and review["total_paisa"] == 13000
    assert [(s["name"], s["change"]) for s in review["effects"]["stock"]] == [
        ("Full Cream Milk 1 L", "-1"), ("Rice", "1")]
    receipt = approve(ten, review)
    assert events(ten) == 1
    record = detail(ten, receipt)
    assert [(row["name"], row["quantity"]) for row in record["lines"]] == [("Full Cream Milk 1 L", "1"), ("Rice", "1")]
    stats = balances(ten)
    assert quantity(stats, ten.product_id) == 9 and quantity(stats, rice) == 5 and quantity(stats, sugar) == 0
    assert stats["inventory_paisa"] == 90000 + 8000 + 3000


def test_nothing_differing_is_an_issue_and_nothing_posts(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 10)))
    assert review["issues"] == ["Nothing differs from the books, so there is nothing to post."]
    assert review["total_paisa"] is None and review["effects"]["stock"] == []
    refused(ten, review, 422)


def test_a_sale_between_the_preview_and_the_approval_makes_it_stale(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 7)))
    post(ten, invoice("sale", [line(ten.product_id, 1, 15000)], 15000))            # the books now expect 9
    refused(ten, review, 409)
    with ten.session() as (conn, shop_id, actor):
        refreshed = edit_entry(conn, shop_id, actor, review["id"], 1, stock_count(counted(ten.product_id, 7)))
    assert refreshed["total_paisa"] == 20000 and refreshed["effects"]["stock"][0]["before"] == "9"
    approve(ten, refreshed)
    assert quantity(balances(ten), ten.product_id) == 7


def test_a_sale_that_makes_the_count_agree_with_the_books_stops_the_approval(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 8)))
    post(ten, invoice("sale", [line(ten.product_id, 2, 15000)], 30000))
    refused(ten, review, 409)


def test_a_count_needs_a_reason(ten):
    body = {"kind": "stock_count", "lines": [counted(ten.product_id, 7)]}
    review = new_entry(ten, body)
    assert review["issues"] == ["Give the reason for the count."]
    refused(ten, review, 422)
    for blank in ("", "   "):
        with pytest.raises(Problem) as problem, ten.session() as (conn, shop_id, actor):
            create_entry(conn, shop_id, actor, {**body, "reason": blank})
        assert problem.value.status == 422


def test_each_product_is_counted_once(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 7), counted(ten.product_id, 6)))
    assert review["issues"] == ["Line 2: this product is already counted above."]
    refused(ten, review, 422)


EXTRA = "Line 1: enter the value of the 2 extra units."
QUANTITY = "Line 1: enter the counted quantity, zero or more, up to six decimal places."


@pytest.mark.parametrize("lines, message", [
    (lambda milk: [], "Add at least one counted product."),
    (lambda milk: [counted(str(uuid4()), 3, 1)], "Line 1: choose a product from this shop."),
    (lambda milk: [counted(milk, -1)], QUANTITY),
    (lambda milk: [counted(milk, "lots")], QUANTITY),
    (lambda milk: [counted(milk, "1.2345678")], QUANTITY),
    (lambda milk: [counted(milk, 12, 0)], EXTRA),
    (lambda milk: [counted(milk, 7, 100)], "Line 1: only a surplus takes a value."),
    (lambda milk: [counted(milk, 10, 100)], "Line 1: only a surplus takes a value."),
])
def test_a_count_that_is_incomplete_blocks_approval(ten, lines, message):
    review = new_entry(ten, stock_count(*lines(ten.product_id)))
    assert review["issues"] == [message]
    refused(ten, review, 422)


def test_the_expected_quantity_is_what_the_books_held_before_this_event(ten):
    post(ten, invoice("sale", [line(ten.product_id, 4, 15000)], 60000))
    receipt = approve(ten, new_entry(ten, stock_count(counted(ten.product_id, 5))))
    with ten.session() as (conn, _, _):
        row = conn.execute("SELECT expected_quantity, counted_quantity, stock_delta FROM ledger_lines "
                           "WHERE event_id = %s", (receipt["event_id"],)).fetchone()
    assert (row["expected_quantity"], row["counted_quantity"], row["stock_delta"]) == (6, 5, -1)
    assert receipt["total_paisa"] == 10000      # one bottle at the average, 60,000 over 6 bottles


def test_the_count_is_replayed_by_key_and_its_draft_has_a_fixed_label(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 7)))
    key = str(uuid4())
    receipt = approve(ten, review, key)
    assert approve(ten, review, key) == receipt
    assert events(ten) == 1 and balances(ten)["inventory_paisa"] == 70000
    with ten.session() as (conn, _, _):
        assert conn.execute("SELECT text FROM ledger_drafts WHERE id = %s", (review["id"],)).fetchone()["text"] == "Stock count"


def test_the_earlier_date_and_its_reason_are_kept_on_the_event(ten):
    review = new_entry(ten, stock_count(counted(ten.product_id, 7), reference_date="2026-01-05"))
    record = detail(ten, approve(ten, review))
    assert (record["reason"], record["reference_date"]) == ("Shelf count", "2026-01-05")


def test_malformed_counts_are_refused(ten):
    for body in (stock_count(counted(ten.product_id, 7), extra=1), {**stock_count(), "lines": "all"},
                 stock_count({"product_id": "x", "counted_quantity": "1"}), stock_count({"product_id": ten.product_id,
                                                                                          "counted_quantity": "1", "extra": 1}),
                 stock_count({"product_id": ten.product_id, "counted_quantity": 1}),
                 stock_count({"product_id": ten.product_id, "counted_quantity": "1", "value_paisa": -1})):
        with pytest.raises(Problem) as problem, ten.session() as (conn, shop_id, actor):
            create_entry(conn, shop_id, actor, body)
        assert problem.value.status == 422, body
