"""A damaged return counts as returned, and product sales agree with the shop's net sales (Phase 4 step 6).

This settles the question of build plan section 1: the damaged return's write-off line has net_paisa 0 and
is left out of ask.sale_lines, so for the shop and for the product, minus the journal's sales and
sales_returns equals SUM(net_paisa) of ask.sale_lines. Returned goods count as returned whether resalable or
damaged."""

from decimal import Decimal

import pytest

from helpers import as_ask_reader
from test_corrections import reverse
from test_posting import invoice, line, post
from test_returns import product, sales_return, take

KG = 10_000                                     # Rs 100 a kg: 10 kg for Rs 1,000


def figures(shop, product_id):
    with as_ask_reader(shop.token) as conn:
        journal = conn.execute(
            "SELECT -COALESCE(SUM(delta_paisa), 0) AS net FROM ask.journal "
            "WHERE account IN ('sales', 'sales_returns')").fetchone()["net"]
        rows = conn.execute(
            "SELECT effect, SUM(quantity) AS quantity, SUM(net_paisa) AS net FROM ask.sale_lines "
            "WHERE product_id = %s GROUP BY effect", (product_id,)).fetchall()
        shop_net = conn.execute("SELECT COALESCE(SUM(net_paisa), 0) AS net FROM ask.sale_lines").fetchone()["net"]
        written_off = conn.execute(
            "SELECT net_paisa FROM ask.entry_lines WHERE kind = 'sales_return' AND stock_delta < 0").fetchall()
    by_effect = {row["effect"]: (row["quantity"], row["net"]) for row in rows}
    return journal, shop_net, by_effect, [row["net_paisa"] for row in written_off]


def sell_ten(shop):
    sugar = product(shop, "Sugar", "kg")
    post(shop, invoice("purchase", [line(sugar, 20, 8000)], 0, party=shop.supplier_id))
    sale = post(shop, invoice("sale", [line(sugar, 10, KG)], 10 * KG))["event_id"]
    return sugar, sale


@pytest.mark.parametrize("condition", ["damaged", "resalable"])
def test_damaged_return_agrees(shop, condition):
    sugar, sale = sell_ten(shop)
    returned = take(shop, sales_return(sale, (1, 1, condition), payments=[("cash", KG)]))["event_id"]

    journal, shop_net, by_effect, written_off = figures(shop, sugar)
    assert journal == shop_net == 9 * KG
    assert by_effect == {"sold": (Decimal(10), 10 * KG), "returned": (Decimal(-1), -KG)}
    assert sum(q for q, _ in by_effect.values()) == 9
    assert written_off == ([0] if condition == "damaged" else [])

    # Reversing the return gives the returned kilogram back to the sales: + on the reversal of a return.
    reverse(shop, returned)
    journal, shop_net, by_effect, _ = figures(shop, sugar)
    assert journal == shop_net == 10 * KG
    assert by_effect == {"sold": (Decimal(10), 10 * KG), "returned": (Decimal(0), 0)}

    # Reversing the sale itself: - on the reversal of a sale, and nothing is left.
    reverse(shop, sale)
    journal, shop_net, by_effect, _ = figures(shop, sugar)
    assert journal == shop_net == 0
    assert by_effect == {"sold": (Decimal(0), 0), "returned": (Decimal(0), 0)}
