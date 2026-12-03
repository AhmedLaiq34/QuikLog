"""Sales returns and supplier returns: what comes back or goes back against an earlier invoice.

Every figure is worked out by hand in the comments. The shop starts with PKR 1,000 (100,000 paisa) in cash
and one product, milk, which stands for the specification's sugar."""

from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import create_correction, create_entry, create_settlement, edit_entry
from qwiklog.platform.catalog import add_product
from test_posting import approve, balances, concurrent_confirmations, invoice, line, post

CUSTOMER = "Aslam"


def sales_return(original, *items, payments=None):
    """items: (original line number, quantity, condition)."""
    entry = {"kind": "sales_return", "original_event_id": original,
             "lines": [{"original_line_no": n, "quantity": str(q), "condition": c} for n, q, c in items]}
    return {**entry, "payments": [{"tender": t, "amount_paisa": a} for t, a in payments]} if payments else entry


def supplier_return(original, *items, payments=None):
    """items: (original line number, quantity, credit in paisa)."""
    entry = {"kind": "purchase_return", "original_event_id": original,
             "lines": [{"original_line_no": n, "quantity": str(q), "credit_paisa": c} for n, q, c in items]}
    return {**entry, "payments": [{"tender": t, "amount_paisa": a} for t, a in payments]} if payments else entry


def preview(shop, entry):
    with shop.session() as (conn, shop_id, actor):
        return create_entry(conn, shop_id, actor, entry)


def take(shop, entry):
    """The receipt of a return that is approved with no issue."""
    shown = preview(shop, entry)
    assert shown["issues"] == [], shown["issues"]
    return approve(shop, shown)


def refused(shop, entry):
    """The issues a return is shown with, once the approval of it is seen to be refused with 422."""
    shown = preview(shop, entry)
    assert shown["issues"]
    with pytest.raises(Problem) as blocked:
        approve(shop, shown)
    assert blocked.value.status == 422
    return shown["issues"]


def header(shop, receipt):
    with shop.session() as (conn, _, _):
        return conn.execute(
            """SELECT kind, total_paisa, paid_paisa, credit_paisa, due_paisa, party_id::text AS party,
                      original_event_id::text AS original FROM ledger_events WHERE id = %s""",
            (receipt["event_id"],)).fetchone()


def lines_of(shop, receipt):
    with shop.session() as (conn, _, _):
        return [tuple(row.values()) for row in conn.execute(
            """SELECT line_no, product_id::text, trim_scale(quantity)::text, unit_price_paisa, gross_paisa,
                      net_paisa, stock_delta::int AS stock, stock_value_delta_paisa, original_line_no, condition
               FROM ledger_lines WHERE event_id = %s ORDER BY line_no""", (receipt["event_id"],))]


def journal_of(shop, receipt):
    with shop.session() as (conn, _, _):
        return {row["account"]: int(row["total"]) for row in conn.execute(
            """SELECT account, sum(delta_paisa) AS total FROM ledger_journal WHERE event_id = %s
               GROUP BY account""", (receipt["event_id"],))}


def allocations_of(shop, receipt):
    with shop.session() as (conn, _, _):
        return [(str(row["invoice_id"]), row["amount_paisa"]) for row in conn.execute(
            "SELECT invoice_id, amount_paisa FROM ledger_allocations WHERE event_id = %s", (receipt["event_id"],))]


def product(shop, name, unit="kg"):
    with shop.session() as (conn, shop_id, _):
        return str(add_product(conn, shop_id, {"name": name, "unit": unit, "sale_price_paisa": 100,
                                               "aliases": []})["id"])


def reverse(shop, event_id, day=None):
    """Reverse an event through the reversal handler: the correction is previewed and approved like any
    other entry. A back-dated reversal has no handler (back-dating is out of scope for Phase 1), so a
    day, which test_reports uses to place one in its calendar, still writes the inverse rows as the
    writer; the database validates them either way."""
    if day is None:
        with shop.session() as (conn, shop_id, actor):
            shown = create_correction(conn, shop_id, actor, event_id, "Entered by mistake", False)["reversal"]
        assert shown["issues"] == [], shown["issues"]
        return approve(shop, shown)["event_id"]
    draft, reversal = uuid4(), uuid4()
    with shop.session() as (conn, shop_id, actor):
        head = conn.execute("SELECT total_paisa, due_paisa, party_id FROM ledger_events WHERE id = %s",
                            (event_id,)).fetchone()
        conn.execute("INSERT INTO ledger_drafts (shop_id,id,text,actor_id) VALUES (%s,%s,'Reversal',%s)",
                     (shop_id, draft, actor))
        conn.execute("INSERT INTO ledger_revisions (shop_id,draft_id,version,payload,actor_id) "
                     "VALUES (%s,%s,1,'{}',%s)", (shop_id, draft, actor))
        conn.execute(
            """INSERT INTO ledger_events (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,
                                          kind,party_id,total_paisa,paid_paisa,due_paisa,original_event_id,reason,
                                          business_date)
               VALUES (%s,%s,%s,1,%s,'test',%s,'reversal',%s,%s,0,0,%s,'Entered by mistake',%s::date)""",
            (shop_id, reversal, draft, str(reversal), actor, head["party_id"], head["total_paisa"], event_id, day))
        conn.execute(
            """INSERT INTO ledger_lines (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                   discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa,original_line_no)
               SELECT shop_id, %s, line_no, product_id, quantity, unit_price_paisa, gross_paisa, discount_paisa,
                      net_paisa, -stock_delta, -stock_value_delta_paisa, line_no
               FROM ledger_lines WHERE event_id = %s""", (reversal, event_id))
        conn.execute(
            """INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,party_id,category)
               SELECT shop_id, %s, line_no, account, -delta_paisa, party_id, category
               FROM ledger_journal WHERE event_id = %s""", (reversal, event_id))
        conn.execute(
            """INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa)
               SELECT shop_id, %s, invoice_id, -amount_paisa FROM ledger_allocations WHERE event_id = %s""",
            (reversal, event_id))
        if head["due_paisa"]:
            conn.execute("INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa) "
                         "VALUES (%s,%s,%s,%s)", (shop_id, reversal, event_id, head["due_paisa"]))
        conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE (shop_id,id) = (%s,%s)", (shop_id, draft))
    return str(reversal)


def test_the_sugar_fixture_and_its_refund_branch(shop):
    """Events 1 to 5 of the specification's fixture in paisa, with PKR 1,000 less opening cash (so the cash
    column is 100,000 lower) and without the count and the cleaning, which come from other kinds."""
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    post(shop, invoice("purchase", [line(milk, 10, 12000)], 0, party=shop.supplier_id))
    sale = post(shop, invoice("sale", [line(milk, 6, 16000)], 30000, party=shop.customer_id,
                              discount=6000))["event_id"]
    stats = balances(shop)
    assert (stats["cash_paisa"], stats["inventory_paisa"], stats["receivable_paisa"]) == (30000, 154000, 60000)

    # Event 4: two resalable packets back. Net 90,000 * 2/6 = 30,000; issued cost 66,000 * 2/6 = 22,000.
    first = preview(shop, sales_return(sale, (1, 2, "resalable")))
    assert first["issues"] == [] and first["total_paisa"] == 30000
    assert first["effects"] == {
        "stock": [{"product_id": milk, "name": "Full Cream Milk 1 L", "unit": "bottle",
                   "before": "14", "change": "2", "after": "16"}],
        "tenders": [], "party": {"id": shop.customer_id, "name": CUSTOMER, "before": 60000, "change": -30000,
                                 "after": 30000},
        "credit_paisa": 30000, "refund_paisa": 0, "dependents": []}
    receipt = approve(shop, first)
    assert (receipt["total_paisa"], receipt["due_paisa"]) == (30000, 0)
    assert dict(header(shop, receipt)) == {
        "kind": "sales_return", "total_paisa": 30000, "paid_paisa": 0, "credit_paisa": 30000, "due_paisa": 0,
        "party": shop.customer_id, "original": sale}
    assert journal_of(shop, receipt) == {"sales_returns": 30000, "receivable": -30000, "inventory": 22000,
                                         "cogs": -22000}
    assert allocations_of(shop, receipt) == [(sale, 30000)]
    assert lines_of(shop, receipt) == [(1, milk, "2", 16000, 30000, 30000, 2, 22000, 1, "resalable")]
    stats = balances(shop)
    assert (stats["receivable_paisa"], stats["inventory_paisa"], stats["net_sales_paisa"], stats["cogs_paisa"]) == (
        30000, 176000, 60000, 44000)         # specification: due 300, stock 1,760, net sales 600, cogs 440

    # Event 5: Aslam pays 25,000 against the invoice, which leaves 5,000 outstanding on it.
    with shop.session() as (conn, shop_id, actor):
        payment = create_settlement(conn, shop_id, actor, {"party_id": shop.customer_id, "amount_paisa": 25000,
                                                            "invoice_id": sale})
    approve(shop, payment)
    assert balances(shop)["cash_paisa"] == 55000

    # Refund branch: one more packet is worth 90,000 * 3/6 - 30,000 = 15,000 and restores 33,000 - 22,000 = 11,000.
    # The 5,000 still owed is cleared first, and 10,000 is refunded.
    one_more = sales_return(sale, (1, 1, "resalable"))
    assert preview(shop, one_more)["issues"] == ["Choose how the 10000 paisa refund is paid."]
    wrong = preview(shop, {**one_more, "payments": [{"tender": "cash", "amount_paisa": 9000}]})
    assert wrong["issues"] == ["The payments must add up to the amount paid."]
    assert (wrong["effects"]["credit_paisa"], wrong["effects"]["refund_paisa"]) == (5000, 10000)
    with pytest.raises(Problem) as mismatch:
        approve(shop, wrong)
    assert mismatch.value.status == 422

    refund = preview(shop, {**one_more, "payments": [{"tender": "cash", "amount_paisa": 10000}]})
    assert refund["issues"] == [] and refund["total_paisa"] == 15000
    assert refund["effects"]["tenders"] == [{"tender": "cash", "before": 55000, "change": -10000, "after": 45000}]
    assert refund["effects"]["party"]["change"] == -5000 and refund["effects"]["party"]["after"] == 0
    assert (refund["effects"]["credit_paisa"], refund["effects"]["refund_paisa"]) == (5000, 10000)
    key = str(uuid4())
    receipt = approve(shop, refund, key)
    after = balances(shop)
    assert (after["cash_paisa"], after["receivable_paisa"], after["inventory_paisa"]) == (45000, 0, 187000)
    assert approve(shop, refund, key) == receipt           # a duplicate submission is the same receipt
    assert balances(shop) == after
    assert dict(header(shop, receipt))["credit_paisa"] == 5000 and dict(header(shop, receipt))["paid_paisa"] == 10000
    assert journal_of(shop, receipt) == {"sales_returns": 15000, "receivable": -5000, "cash": -10000,
                                         "inventory": 11000, "cogs": -11000}

    # Four more exceed the three still returnable (6 - 2 - 1 = 3), and nothing changes.
    over = preview(shop, sales_return(sale, (1, 4, "resalable")))
    assert over["total_paisa"] is None and len(over["issues"]) == 1 and "3" in over["issues"][0]
    with pytest.raises(Problem):
        approve(shop, over)
    assert balances(shop) == after


def test_several_partial_returns_recover_the_exact_totals_with_awkward_rounding(shop):
    """7 units with net 1,000 and issued cost 333. Cumulative entitlements after 1, 3, 4 and 7 units:
    net 143, 429, 571, 1,000 and cost 48, 143, 190, 333 (1000/7 = 142.857, 3000/7 = 428.57, 4000/7 = 571.43)."""
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 5, 47)], 235))        # 5 at 47
    post(shop, invoice("purchase", [line(milk, 2, 49)], 98))         # 2 at 49: 7 units worth 333
    sale = post(shop, invoice("sale", [line(milk, 7, 143)], 1000, discount=1))["event_id"]   # gross 1,001, net 1,000
    assert balances(shop)["cogs_paisa"] == 333
    nets, costs = [], []
    for quantity, refund in ((1, 143), (2, 286), (1, 142), (3, 429)):
        receipt = take(shop, sales_return(sale, (1, quantity, "resalable"), payments=[("cash", refund)]))
        nets.append(header(shop, receipt)["total_paisa"])
        costs.append(journal_of(shop, receipt)["inventory"])
    assert nets == [143, 286, 142, 429] and sum(nets) == 1000
    assert costs == [48, 95, 47, 143] and sum(costs) == 333
    stats = balances(shop)
    assert (stats["net_sales_paisa"], stats["cogs_paisa"], stats["inventory_paisa"]) == (0, 0, 333)
    assert any(row["quantity"] == "7" for row in stats["stock"])
    # The whole quantity is back: one more unit is refused.
    assert "0" in refused(shop, sales_return(sale, (1, 1, "resalable")))[0]


def test_damaged_and_resalable_from_one_line_in_one_return(shop):
    """6 of 10 bottles sold at 15,000 (net 90,000, cost 6 * 10,000). Two resalable then one damaged:
    net 30,000 then 15,000; cost 20,000 then 10,000; the damaged unit's cost is written off at once."""
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 6, 15000)], 90000, party=shop.customer_id))["event_id"]
    assert balances(shop)["cash_paisa"] == 90000
    entry = sales_return(sale, (1, 2, "resalable"), (1, 1, "damaged"), payments=[("cash", 25000), ("bank", 0)])
    assert any("positive" in issue for issue in preview(shop, entry)["issues"])
    entry = sales_return(sale, (1, 2, "resalable"), (1, 1, "damaged"), payments=[("cash", 45000)])
    shown = preview(shop, entry)
    assert shown["issues"] == [] and shown["total_paisa"] == 45000
    assert [(s["before"], s["change"], s["after"]) for s in shown["effects"]["stock"]] == [("4", "2", "6")]
    receipt = approve(shop, shown)
    assert lines_of(shop, receipt) == [
        (1, milk, "2", 15000, 30000, 30000, 2, 20000, 1, "resalable"),
        (2, milk, "1", 15000, 15000, 15000, 1, 10000, 1, "damaged"),
        (3, milk, "1", 0, 0, 0, -1, -10000, 1, "damaged")]       # the write-off follows its return line
    assert journal_of(shop, receipt) == {"sales_returns": 45000, "cash": -45000, "inventory": 20000,
                                         "cogs": -30000, "damage": 10000}
    assert (header(shop, receipt)["credit_paisa"], header(shop, receipt)["paid_paisa"]) == (0, 45000)
    stats = balances(shop)
    assert (stats["cash_paisa"], stats["inventory_paisa"], stats["net_sales_paisa"], stats["cogs_paisa"]) == (
        45000, 60000, 45000, 30000)
    assert any(row["quantity"] == "6" for row in stats["stock"])


def test_refund_tenders_that_do_not_match_or_are_not_there_are_issues(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 60000, party=shop.customer_id))["event_id"]
    base = sales_return(sale, (1, 2, "resalable"))
    assert preview(shop, base)["issues"] == ["Choose how the 30000 paisa refund is paid."]
    for payments, expected in (
        ([("cash", 29999)], "The payments must add up to the amount paid."),
        ([("cash", 30001)], "The payments must add up to the amount paid."),
        ([("cash", 15000), ("cash", 15000)], "Each way of paying can appear only once."),
        ([("cheque", 30000)], "Choose cash, bank or wallet for each payment."),
        ([("cash", 30000), ("bank", 0)], "Enter a positive whole-paisa amount for each payment."),
    ):
        assert expected in refused(shop, {**base, "payments": [{"tender": t, "amount_paisa": a} for t, a in payments]})
    # More than the tender holds: the shop has 60,000 in cash, and none in the bank.
    assert refused(shop, sales_return(sale, (1, 2, "resalable"), payments=[("bank", 30000)])) == [
        "The refund exceeds the bank available."]
    assert balances(shop)["cash_paisa"] == 60000


def test_a_return_that_the_debt_alone_covers_takes_no_refund_tenders(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 0, party=shop.customer_id))["event_id"]
    assert refused(shop, sales_return(sale, (1, 2, "resalable"), payments=[("cash", 1000)])) == [
        "The payments must add up to the amount paid."]
    receipt = take(shop, sales_return(sale, (1, 2, "resalable")))      # 30,000 of the 60,000 owed
    assert (header(shop, receipt)["paid_paisa"], header(shop, receipt)["credit_paisa"]) == (0, 30000)
    stats = balances(shop)
    assert (stats["receivable_paisa"], stats["cash_paisa"]) == (30000, 0)


def test_more_than_entitled_and_other_malformed_lines_are_issues_with_nothing_posted(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 6, 15000)], 90000))["event_id"]
    before = balances(shop)
    cash = [("cash", 15000)]
    cases = {
        "more than sold": (sales_return(sale, (1, 7, "resalable"), payments=[("cash", 105000)]), "6"),
        "two lines add up to more than sold": (sales_return(sale, (1, 4, "resalable"), (1, 3, "damaged"),
                                                            payments=[("cash", 105000)]), "2"),
        "a line the sale does not have": (sales_return(sale, (2, 1, "resalable"), payments=cash), "line 2"),
        "zero": (sales_return(sale, (1, 0, "resalable"), payments=cash), "quantity"),
        "not a number": (sales_return(sale, (1, "1/2", "resalable"), payments=cash), "quantity"),
        "no lines": (sales_return(sale), "at least one"),
        "unknown condition": (sales_return(sale, (1, 1, "broken"), payments=cash), "resalable or damaged"),
    }
    for name, (entry, word) in cases.items():
        shown = preview(shop, entry)
        assert shown["issues"] and word in " ".join(shown["issues"]), name
        assert shown["total_paisa"] is None, name
        with pytest.raises(Problem) as blocked:
            approve(shop, shown)
        assert blocked.value.status == 422, name
    assert balances(shop) == before
    # An earlier return counts: after returning 4, three more is too many, two is not.
    take(shop, sales_return(sale, (1, 4, "resalable"), payments=[("cash", 60000)]))
    assert "2" in refused(shop, sales_return(sale, (1, 3, "resalable"), payments=[("cash", 45000)]))[0]
    take(shop, sales_return(sale, (1, 2, "resalable"), payments=[("cash", 30000)]))


def test_unknown_and_malformed_inputs_are_refused_not_posted(shop):
    bought = post(shop, invoice("purchase", [line(shop.product_id, 1, 100)], 100))["event_id"]
    for entry in (
        {"kind": "sales_return", "original_event_id": str(uuid4()), "lines": []},
        {"kind": "sales_return", "original_event_id": "nonsense", "lines": []},
        {"kind": "sales_return", "original_event_id": bought, "lines": [{"original_line_no": 1}]},
        {"kind": "sales_return", "original_event_id": bought, "lines": [], "shop_id": str(uuid4())},
        {"kind": "purchase_return", "original_event_id": bought, "lines": "x"},
    ):
        with pytest.raises(Problem) as refusal, shop.session() as (conn, shop_id, actor):
            create_entry(conn, shop_id, actor, entry)
        assert refusal.value.status in (404, 422), entry
    # The wrong kind of original is an issue: a sales return needs a sale, a supplier return a purchase.
    assert "sale" in preview(shop, sales_return(bought, (1, 1, "resalable")))["issues"][0]
    sold = post(shop, invoice("sale", [line(shop.product_id, 1, 150)], 150))["event_id"]
    assert "purchase" in preview(shop, supplier_return(sold, (1, 1, 100)))["issues"][0]


def test_an_anonymous_cash_sale_is_refunded_in_cash_with_no_party(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    shown = preview(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)]))
    assert shown["issues"] == [] and shown["effects"]["party"] is None
    assert (shown["effects"]["credit_paisa"], shown["effects"]["refund_paisa"]) == (0, 15000)
    receipt = approve(shop, shown)
    record = dict(header(shop, receipt))
    assert record["party"] is None and (record["paid_paisa"], record["credit_paisa"]) == (15000, 0)
    assert allocations_of(shop, receipt) == []
    assert journal_of(shop, receipt) == {"sales_returns": 15000, "cash": -15000, "inventory": 10000, "cogs": -10000}
    assert balances(shop)["cash_paisa"] == 15000


def test_a_discounted_multi_line_invoice_returns_each_line_at_its_own_share(shop):
    """Gross 45,000 (milk) and 40,000 (lentils), discount 1,000. Shares 529.41 and 470.59: floors 529 and 470,
    the spare paisa goes to the larger remainder, lentils. Nets 44,471 and 39,529; costs 30,000 and 10,000.
    One milk back is 44,471/3 = 14,823.67 -> 14,824; one lentils is 39,529/2 = 19,764.5 -> 19,765 (half up)."""
    milk, lentils = shop.product_id, product(shop, "Lentils")
    post(shop, invoice("purchase", [line(milk, 5, 10000), line(lentils, 4, 5000)], 70000))
    sale = post(shop, invoice("sale", [line(milk, 3, 15000), line(lentils, 2, 20000)], 50000,
                              party=shop.customer_id, discount=1000))
    assert sale["total_paisa"] == 84000 and sale["due_paisa"] == 34000
    sale = sale["event_id"]
    entry = sales_return(sale, (1, 1, "resalable"), (2, 1, "resalable"))
    assert preview(shop, entry)["issues"] == ["Choose how the 589 paisa refund is paid."]
    shown = preview(shop, {**entry, "payments": [{"tender": "cash", "amount_paisa": 589}]})
    assert shown["issues"] == [] and shown["total_paisa"] == 14824 + 19765
    assert (shown["effects"]["credit_paisa"], shown["effects"]["refund_paisa"]) == (34000, 589)
    receipt = approve(shop, shown)
    assert lines_of(shop, receipt) == [
        (1, milk, "1", 15000, 14824, 14824, 1, 10000, 1, "resalable"),
        (2, lentils, "1", 20000, 19765, 19765, 1, 5000, 2, "resalable")]
    assert journal_of(shop, receipt) == {"sales_returns": 34589, "receivable": -34000, "cash": -589,
                                         "inventory": 15000, "cogs": -15000}
    stats = balances(shop)
    assert (stats["receivable_paisa"], stats["net_sales_paisa"], stats["cogs_paisa"]) == (0, 49411, 25000)
    # The rest of each line follows from the cumulative figures: 44,471 - 14,824 and 39,529 - 19,765.
    receipt = take(shop, sales_return(sale, (1, 2, "resalable"), (2, 1, "resalable"),
                                      payments=[("cash", 29647 + 19764)]))
    assert [row[5] for row in lines_of(shop, receipt)] == [29647, 19764]
    assert balances(shop)["net_sales_paisa"] == 0


def test_a_supplier_return_charges_the_moving_average_and_posts_the_variance_both_ways(shop):
    """10 bought at 10,000 and paid, then 10 at 12,000 on credit: 20 on hand worth 220,000, average 11,000."""
    milk = shop.product_id
    paid_bill = post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000, party=shop.supplier_id))["event_id"]
    credit_bill = post(shop, invoice("purchase", [line(milk, 10, 12000)], 0, party=shop.supplier_id))["event_id"]
    assert balances(shop)["payable_paisa"] == 120000

    # Two back for 24,000 (their price): carrying cost 22,000, so the shop gains 2,000. All of it is credit.
    gain = preview(shop, supplier_return(credit_bill, (1, 2, 24000)))
    assert gain["issues"] == [] and gain["total_paisa"] == 24000
    assert gain["effects"] == {
        "stock": [{"product_id": milk, "name": "Full Cream Milk 1 L", "unit": "bottle",
                   "before": "20", "change": "-2", "after": "18"}],
        "tenders": [], "party": {"id": shop.supplier_id, "name": "Noor", "before": 120000, "change": -24000,
                                 "after": 96000},
        "credit_paisa": 24000, "refund_paisa": 0, "dependents": []}
    receipt = approve(shop, gain)
    assert journal_of(shop, receipt) == {"payable": 24000, "inventory": -22000, "purchase_return_variance": -2000}
    assert lines_of(shop, receipt) == [(1, milk, "2", 12000, 24000, 24000, -2, -22000, 1, None)]
    assert allocations_of(shop, receipt) == [(credit_bill, 24000)]
    assert dict(header(shop, receipt))["credit_paisa"] == 24000 and dict(header(shop, receipt))["paid_paisa"] == 0
    stats = balances(shop)
    assert (stats["payable_paisa"], stats["inventory_paisa"], stats["cash_paisa"]) == (96000, 198000, 0)

    # One back from the paid bill for 10,000: nothing is owed on it, so the 10,000 is received in cash, and the
    # carrying cost is 11,000 (198,000 / 18), so the shop loses 1,000.
    cash_back = supplier_return(paid_bill, (1, 1, 10000))
    assert preview(shop, cash_back)["issues"] == ["Choose how the 10000 paisa is received."]
    shown = preview(shop, {**cash_back, "payments": [{"tender": "wallet", "amount_paisa": 10000}]})
    assert shown["issues"] == [] and shown["effects"]["tenders"] == [
        {"tender": "wallet", "before": 0, "change": 10000, "after": 10000}]
    assert (shown["effects"]["credit_paisa"], shown["effects"]["refund_paisa"]) == (0, 10000)
    receipt = approve(shop, shown)
    assert journal_of(shop, receipt) == {"wallet": 10000, "inventory": -11000, "purchase_return_variance": 1000}
    assert allocations_of(shop, receipt) == []

    # One back from the credit bill for only 8,000: a loss of 3,000, and credit covers all of it.
    receipt = take(shop, supplier_return(credit_bill, (1, 1, 8000)))
    assert journal_of(shop, receipt) == {"payable": 8000, "inventory": -11000, "purchase_return_variance": 3000}
    stats = balances(shop)
    assert (stats["payable_paisa"], stats["inventory_paisa"], stats["wallet_paisa"]) == (88000, 176000, 10000)
    assert any(row["quantity"] == "16" for row in stats["stock"])

    # The credit on a line is at most what is left of its net cost (D7): 120,000 - 24,000 - 8,000 = 88,000.
    assert "88000" in refused(shop, supplier_return(credit_bill, (1, 1, 88001)))[0]
    assert preview(shop, supplier_return(credit_bill, (1, 1, 88000)))["issues"] == []
    # When the credit covers the whole return, a tender given for it is an issue.
    big = preview(shop, supplier_return(credit_bill, (1, 1, 88000), payments=[("cash", 1)]))
    assert big["issues"] == ["The payments must add up to the amount paid."]


def test_a_supplier_return_larger_than_what_is_on_hand_or_was_received_is_refused(shop):
    milk = shop.product_id
    purchase = post(shop, invoice("purchase", [line(milk, 3, 10000)], 30000, party=shop.supplier_id))["event_id"]
    post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))
    before = balances(shop)
    assert refused(shop, supplier_return(purchase, (1, 3, 30000), payments=[("cash", 30000)])) == [
        "Line 1 exceeds the quantity currently in stock."]
    assert "3" in refused(shop, supplier_return(purchase, (1, 4, 1000), payments=[("cash", 1000)]))[0]
    assert balances(shop) == before
    take(shop, supplier_return(purchase, (1, 1, 10000), payments=[("cash", 10000)]))      # the one left on hand


def test_two_lines_of_one_supplier_return_see_the_stock_the_first_left(shop):
    milk = shop.product_id
    purchase = post(shop, invoice("purchase", [line(milk, 3, 10000)], 30000, party=shop.supplier_id))["event_id"]
    # 3 were received, so 2 then 2 is too many by the second line.
    assert "Line 2" in refused(shop, supplier_return(purchase, (1, 2, 20000), (1, 2, 10000),
                                                     payments=[("cash", 30000)]))[0]


def test_a_refund_cannot_exceed_its_tender_and_a_credit_only_supplier_return_moves_no_money(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 60000, party=shop.customer_id))["event_id"]
    # Spend the cash on something else: nothing is left to refund from.
    post(shop, invoice("purchase", [line(milk, 6, 10000)], 60000))
    assert balances(shop)["cash_paisa"] == 0
    assert refused(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)])) == [
        "The refund exceeds the cash available."]
    purchase = post(shop, invoice("purchase", [line(milk, 3, 10000)], 0, party=shop.supplier_id))["event_id"]
    take(shop, supplier_return(purchase, (1, 1, 10000)))          # all credit against the unpaid bill
    assert balances(shop)["cash_paisa"] == 0


def test_two_competing_returns_for_the_last_unit_post_once(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    take(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)]))
    last = sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)])
    first, second = preview(shop, last), preview(shop, last)
    assert first["issues"] == second["issues"] == []
    results = concurrent_confirmations(shop, [first, second], [str(uuid4()), str(uuid4())])
    problems = [result for result in results if isinstance(result, Problem)]
    assert len(problems) == 1 and problems[0].status == 409
    stats = balances(shop)
    assert stats["cash_paisa"] == 0 and stats["net_sales_paisa"] == 0
    assert stats["inventory_paisa"] == 100000 and any(row["quantity"] == "10" for row in stats["stock"])
    with shop.session() as (conn, _, _):
        assert conn.execute("SELECT count(*) AS n FROM ledger_events WHERE kind = 'sales_return'").fetchone()["n"] == 2


def test_a_reversed_return_frees_its_quantity(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 2, 15000)], 30000))["event_id"]
    returned = take(shop, sales_return(sale, (1, 2, "resalable"), payments=[("cash", 30000)]))
    assert "0" in refused(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)]))[0]
    reverse(shop, returned["event_id"])                      # the whole return is undone: both units are out again
    again = take(shop, sales_return(sale, (1, 2, "resalable"), payments=[("cash", 30000)]))
    assert header(shop, again)["total_paisa"] == 30000
    stats = balances(shop)
    assert (stats["cash_paisa"], stats["net_sales_paisa"], stats["inventory_paisa"]) == (0, 0, 100000)


def test_a_return_against_a_reversed_sale_is_refused(shop):
    lentils = product(shop, "Lentils")
    post(shop, invoice("purchase", [line(lentils, 4, 5000)], 20000))
    sale = post(shop, invoice("sale", [line(lentils, 2, 20000)], 40000))["event_id"]
    waiting = preview(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 20000)]))
    assert waiting["issues"] == []
    reverse(shop, sale)
    assert "reversed" in refused(shop, sales_return(sale, (1, 1, "resalable"), payments=[("cash", 20000)]))[0]
    with pytest.raises(Problem) as stale:                    # a card made before the reversal cannot post either
        approve(shop, waiting)
    assert stale.value.status == 409
    assert balances(shop)["cash_paisa"] == 100000 - 20000


def test_editing_a_return_draft_recomputes_its_preview(shop):
    milk = shop.product_id
    post(shop, invoice("purchase", [line(milk, 10, 10000)], 100000))
    sale = post(shop, invoice("sale", [line(milk, 4, 15000)], 60000, party=shop.customer_id))["event_id"]
    first = preview(shop, sales_return(sale, (1, 1, "resalable")))
    assert first["issues"] and first["version"] == 1
    fixed = sales_return(sale, (1, 1, "resalable"), payments=[("cash", 15000)])
    with shop.session() as (conn, shop_id, actor):
        second = edit_entry(conn, shop_id, actor, first["id"], 1, fixed)
    assert second["version"] == 2 and second["issues"] == [] and second["total_paisa"] == 15000
    assert approve(shop, second)["total_paisa"] == 15000


def test_a_supplier_line_with_no_credit_is_booked_as_a_loss_only_with_a_reason(shop):
    """2 bought at 10,000 on credit, 1 sent back for nothing: its 10,000 carrying value is a loss."""
    bill = post(shop, invoice("purchase", [line(shop.product_id, 2, 10000)], 0, party=shop.supplier_id))["event_id"]
    free = supplier_return(bill, (1, 1, 0))
    assert refused(shop, free) == ["Line 1: with no supplier credit the goods are booked as a loss. Give the reason."]
    take(shop, {**free, "reason": "Supplier will not pay for a broken bottle"})
    assert (balances(shop)["payable_paisa"], balances(shop)["inventory_paisa"]) == (20000, 10000)
