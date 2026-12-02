from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest

from qwiklog.errors import Problem
from qwiklog.ledger import confirm, create_draft, edit_draft, receipt_detail, summary
from qwiklog.platform.catalog import add_product


def line(product_id, quantity, price):
    return {"product_id": product_id, "quantity": str(quantity), "unit_price_paisa": price}


def invoice(kind, lines, paid, *, party=None, discount=0):
    return {
        "kind": kind, "lines": lines, "paid_paisa": paid, "party_id": party,
        "discount_paisa": discount, "issues": [],
    }


def draft(shop, payload):
    with shop.session() as (conn, shop_id, actor_id):
        return create_draft(conn, shop_id, actor_id, "Original owner entry", payload)


def approve(shop, review, key=None):
    with shop.session() as (conn, shop_id, actor_id):
        return confirm(conn, shop_id, actor_id, review["id"], review["version"], key or str(uuid4()))


def post(shop, payload):
    return approve(shop, draft(shop, payload))


def balances(shop):
    with shop.session() as (conn, shop_id, _):
        return summary(conn, shop_id)


def quantity(snapshot, product_id):
    return next(Decimal(str(row["quantity"])) for row in snapshot["stock"]
                if str(row["product_id"]) == product_id)


def test_partial_credit_reconciles_journal_stock_and_cash(shop):
    product = shop.product_id
    post(shop, invoice("purchase", [line(product, 10, 10000)], 100000))
    post(shop, invoice("purchase", [line(product, 10, 12000)], 0, party=shop.supplier_id))
    sale = post(shop, invoice("sale", [line(product, 6, 16000)], 30000,
                              party=shop.customer_id, discount=6000))
    assert (sale["total_paisa"], sale["due_paisa"]) == (90000, 60000)
    stats = balances(shop)
    assert quantity(stats, product) == 14
    expected = {
        "cash_paisa": 30000, "inventory_paisa": 154000, "net_sales_paisa": 90000,
        "cogs_paisa": 66000, "receivable_paisa": 60000, "payable_paisa": 120000,
    }
    assert {key: stats[key] for key in expected} == expected
    with shop.session() as (conn, _, _):
        sale_event = conn.execute(
            """SELECT business_date, recorded_at AT TIME ZONE 'Asia/Karachi' AS recorded_local
               FROM ledger_events WHERE id = %s""",
            (sale["event_id"],),
        ).fetchone()
        assert sale_event["business_date"] == sale_event["recorded_local"].date()
        recent_sale = stats["recent"][0]
        assert str(recent_sale["event_id"]) == str(sale["event_id"])
        assert str(recent_sale["business_date"]) == str(sale_event["business_date"])
        assert recent_sale["kind"] == "sale" and recent_sale["total_paisa"] == 90000
        events = conn.execute("""
            SELECT event_id, SUM(delta_paisa) AS balance FROM ledger_journal GROUP BY event_id
        """).fetchall()
        assert len(events) == 4 and all(row["balance"] == 0 for row in events)
        discrepancies = conn.execute("""
            WITH movements AS (
                SELECT event_id, SUM(stock_value_delta_paisa) AS amount
                FROM ledger_lines GROUP BY event_id
            ), inventory AS (
                SELECT event_id, SUM(delta_paisa) AS amount
                FROM ledger_journal WHERE account = 'inventory' GROUP BY event_id
            )
            SELECT event_id FROM movements FULL JOIN inventory USING (event_id)
            WHERE movements.amount IS DISTINCT FROM inventory.amount
        """).fetchall()
        assert discrepancies == []
    with shop.session(readonly=True) as (conn, _, _):
        evidence = conn.execute("""
            SELECT party_id, delta_paisa FROM report_customer_entries WHERE event_id = %s
        """, (sale["event_id"],)).fetchall()
        assert all(str(row["party_id"]) == shop.customer_id for row in evidence)
        assert sum(row["delta_paisa"] for row in evidence) == 60000


def test_review_edit_version_replay_and_conflicting_key(shop):
    payload = invoice("purchase", [line(shop.product_id, 10, 10000)], None)
    initial = draft(shop, payload)
    assert initial["issues"]
    assert initial["status"] == "draft"
    assert initial["text"] == "Original owner entry"
    before = balances(shop)
    with pytest.raises(Problem):
        approve(shop, initial)
    assert balances(shop) == before
    with shop.session() as (conn, shop_id, actor_id):
        updated = edit_draft(conn, shop_id, actor_id, initial["id"], initial["version"],
                             {**payload, "paid_paisa": 100000})
    assert not updated["issues"]
    assert updated["version"] > initial["version"]
    assert updated["total_paisa"] == 100000 and updated["due_paisa"] == 0
    key = str(uuid4())
    with pytest.raises(Problem):
        approve(shop, initial, key)
    assert balances(shop) == before
    receipt = approve(shop, updated, key)
    assert str(receipt["draft_id"]) == str(updated["id"])
    assert receipt["total_paisa"] == 100000 and receipt["due_paisa"] == 0
    assert approve(shop, updated, key) == receipt
    with shop.session() as (conn, shop_id, _):
        state = conn.execute(
            "SELECT status FROM ledger_drafts WHERE shop_id = %s AND id = %s",
            (shop_id, updated["id"]),
        ).fetchone()
        assert state["status"] == "posted"
    after = balances(shop)
    assert after["cash_paisa"] == 0 and quantity(after, shop.product_id) == 10
    another = draft(shop, invoice("sale", [line(shop.product_id, 1, 15000)], 15000))
    with pytest.raises(Problem):
        approve(shop, another, key)
    assert balances(shop) == after


@pytest.mark.parametrize("failure", ["insufficient_cash", "oversell", "excess_discount"])
def test_invalid_posts_preserve_balances(shop, failure):
    post(shop, invoice("purchase", [line(shop.product_id, 1, 10000)], 10000))
    entry = {
        "insufficient_cash": invoice("purchase", [line(shop.product_id, 10, 10000)], 100000),
        "oversell": invoice("sale", [line(shop.product_id, 2, 15000)], 30000),
        "excess_discount": invoice("sale", [line(shop.product_id, 1, 10000)], 0, discount=10001),
    }[failure]
    before = balances(shop)
    with pytest.raises(Problem):
        approve(shop, draft(shop, entry))
    assert balances(shop) == before


def test_discount_allocation_and_fractional_quantities(shop):
    products = [shop.product_id]
    with shop.session() as (conn, shop_id, _):
        for name in ("Lentils", "Rice"):
            item = add_product(conn, shop_id, {
                "name": name, "unit": "kg", "sale_price_paisa": 200, "aliases": [],
            })
            products.append(str(item["id"]))
    buy = [line(p, 2, 100) for p in products]
    post(shop, invoice("purchase", buy, 600))
    # Half a base unit at 201 paisa rounds half-up to 101 paisa.
    sale_lines = [line(products[0], "0.5", 201), line(products[1], 1, 100),
                  line(products[2], 1, 99)]
    sale = post(shop, invoice("sale", sale_lines, 295, discount=5))
    assert sale["total_paisa"] == 295 and sale["due_paisa"] == 0
    with shop.session(readonly=True) as (conn, _, _):
        rows = conn.execute(
            "SELECT product_id, net_paisa FROM report_sale_lines WHERE event_id = %s",
            (sale["event_id"],),
        ).fetchall()
    # Gross 101/100/99 has discount shares 1.683/1.667/1.650; leftover paisa go to 1 and 2.
    assert {str(row["product_id"]): row["net_paisa"] for row in rows} == dict(zip(products, [99, 98, 98]))
    stats = balances(shop)
    assert stats["cogs_paisa"] == 250 and stats["inventory_paisa"] == 350
    assert quantity(stats, products[0]) == Decimal("1.5")


def test_final_issue_takes_remaining_weighted_average_cost(shop):
    product = shop.product_id
    for cost in (101, 102):
        post(shop, invoice("purchase", [line(product, 1, cost)], cost))
    sell_one = invoice("sale", [line(product, 1, 150)], 150)
    post(shop, sell_one)
    partial = balances(shop)
    assert (partial["cogs_paisa"], partial["inventory_paisa"]) == (102, 101)
    post(shop, sell_one)
    final = balances(shop)
    assert (final["cogs_paisa"], final["inventory_paisa"]) == (203, 0)


def concurrent_confirmations(shop, drafts, keys):
    ready = Barrier(2, timeout=10)

    def race(review, key):
        try:
            with shop.session() as (conn, shop_id, actor_id):
                conn.execute("SET LOCAL statement_timeout = '10s'")
                ready.wait()
                return confirm(conn, shop_id, actor_id, review["id"], review["version"], key)
        except Problem as error:
            return error

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(race, drafts, keys))


def test_concurrent_retries_receive_one_receipt(shop):
    purchase = draft(shop, invoice("purchase", [line(shop.product_id, 2, 10000)], 20000))
    key = str(uuid4())
    first, second = concurrent_confirmations(shop, [purchase, purchase], [key, key])
    assert isinstance(first, dict) and first == second
    assert str(first["draft_id"]) == str(purchase["id"])
    stats = balances(shop)
    assert [str(row["event_id"]) for row in stats["recent"] if row["kind"] != "opening"] == [str(first["event_id"])]
    assert quantity(stats, shop.product_id) == 2 and stats["cash_paisa"] == 80000


def test_competing_sales_cannot_issue_the_same_last_unit(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 1, 10000)], 10000))
    offering = invoice("sale", [line(shop.product_id, 1, 15000)], 15000)
    drafts = [draft(shop, offering), draft(shop, offering)]
    results = concurrent_confirmations(shop, drafts, [str(uuid4()), str(uuid4())])
    assert sum(isinstance(result, Problem) for result in results) == 1
    after = balances(shop)
    assert after["cash_paisa"] == 105000 and after["net_sales_paisa"] == 15000
    assert after["inventory_paisa"] == 0 and after["cogs_paisa"] == 10000
    assert len(after["recent"]) == 3


def test_shop_isolation_on_draft_confirmation_and_reporting(shop, new_shop):
    other = new_shop()
    review = draft(shop, invoice("purchase", [line(shop.product_id, 2, 100)], 200))
    with pytest.raises(Problem):
        approve(other, review)
    purchase = post(shop, invoice("purchase", [line(shop.product_id, 1, 100)], 100))
    sale = post(shop, invoice("sale", [line(shop.product_id, 1, 150)], 0, party=shop.customer_id))
    foreign_ids = (purchase["event_id"], sale["event_id"])
    with other.session(readonly=True) as (conn, _, _):
        for view in ("report_stock_moves", "report_sale_lines", "report_customer_entries"):
            rows = conn.execute(
                f"SELECT event_id FROM {view} WHERE event_id IN (%s, %s)", foreign_ids,
            ).fetchall()
            assert rows == []
    assert [row["kind"] for row in balances(other)["recent"]] == ["opening"]
    assert balances(other)["cash_paisa"] == 100000


def test_review_preserves_capture_warning_until_explicitly_cleared(shop):
    payload = invoice("purchase", [line(shop.product_id, 1, 120)], 120)
    warning = "Confirm the number of bottles in the carton."
    review = draft(shop, {**payload, "issues": [warning]})
    assert warning in review["issues"]
    with shop.session() as (conn, shop_id, actor_id):
        amended = edit_draft(
            conn, shop_id, actor_id, review["id"], review["version"],
            {field: value for field, value in payload.items() if field != "issues"},
        )
    assert warning in amended["issues"]
    with pytest.raises(Problem):
        approve(shop, amended)
    with shop.session() as (conn, shop_id, actor_id):
        resolved = edit_draft(conn, shop_id, actor_id, review["id"], amended["version"], payload)
    assert resolved["issues"] == []
    assert approve(shop, resolved)["total_paisa"] == 120


def test_repeated_product_lines_cannot_collectively_oversell(shop):
    post(shop, invoice("purchase", [line(shop.product_id, 3, 100)], 300))
    before = balances(shop)
    repeated = draft(shop, invoice("sale", [line(shop.product_id, 2, 150)] * 2, 600))
    with pytest.raises(Problem):
        approve(shop, repeated)
    assert balances(shop) == before


@pytest.mark.parametrize("foreign_reference", ["product", "party"])
def test_foreign_catalogue_ids_block_credit_purchase(shop, new_shop, foreign_reference):
    foreign = new_shop()
    product = foreign.product_id if foreign_reference == "product" else shop.product_id
    supplier = foreign.supplier_id if foreign_reference == "party" else shop.supplier_id
    before = balances(shop)
    other_before = balances(foreign)
    review = draft(shop, invoice("purchase", [line(product, 1, 600)], 0, party=supplier))
    assert review["issues"]
    with pytest.raises(Problem) as rejected:
        approve(shop, review)
    assert rejected.value.status == 422
    assert balances(shop) == before and balances(foreign) == other_before


@pytest.mark.parametrize("kind", ["purchase", "sale"])
def test_mismatched_party_role_blocks_credit(shop, kind):
    post(shop, invoice("purchase", [line(shop.product_id, 2, 100)], 200))
    wrong_party = shop.customer_id if kind == "purchase" else shop.supplier_id
    review = draft(shop, invoice(kind, [line(shop.product_id, 1, 100)], 0, party=wrong_party))
    assert review["issues"]
    before = balances(shop)
    with pytest.raises(Problem) as rejected:
        approve(shop, review)
    assert rejected.value.status == 422 and balances(shop) == before


def test_receipt_traces_original_words_and_discount_and_is_shop_scoped(shop, new_shop):
    other = new_shop()
    payload = invoice("purchase", [line(shop.product_id, "2.50", 100), line(shop.product_id, 1, 200)],
                      300, party=shop.supplier_id, discount=50)
    with shop.session() as (conn, shop_id, actor_id):
        review = create_draft(conn, shop_id, actor_id, "Owner-corrected entry", payload,
                              original_transcript="Original voice entry")
    event_id = approve(shop, review)["event_id"]
    with shop.session() as (conn, shop_id, _):
        record = receipt_detail(conn, shop_id, event_id)
        day = conn.execute("SELECT business_date FROM ledger_events WHERE id = %s", (event_id,)).fetchone()
    assert record == {
        "event_id": event_id, "business_date": day["business_date"].isoformat(),
        "kind": "purchase", "text": "Owner-corrected entry", "party_name": "Noor",
        "original_transcript": "Original voice entry",
        "total_paisa": 400, "discount_paisa": 50, "due_paisa": 100, "paid_paisa": 300,
        "reason": None, "reference_date": None, "original_event_id": None, "replaces_event_id": None,
        "reversed_by": None, "replaced_by": None, "category": None,
        "payments": [{"tender": "cash", "amount_paisa": 300}],
        "journal": [
            {"account": "cash", "delta_paisa": -300, "party_id": None, "category": None},
            {"account": "payable", "delta_paisa": -100, "party_id": shop.supplier_id, "category": None},
            {"account": "inventory", "delta_paisa": 222, "party_id": None, "category": None},
            {"account": "inventory", "delta_paisa": 178, "party_id": None, "category": None},
        ],
        "returnable": [
            {"line_no": 1, "name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "2.5", "remaining": "2.5"},
            {"line_no": 2, "name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "1", "remaining": "1"},
        ],
        "lines": [
            {"name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "2.5",
             "unit_price_paisa": 100, "discount_paisa": 28, "net_paisa": 222},
            {"name": "Full Cream Milk 1 L", "unit": "bottle", "quantity": "1",
             "unit_price_paisa": 200, "discount_paisa": 22, "net_paisa": 178},
        ],
    }
    with other.session() as (conn, shop_id, _):
        for missing in (event_id, str(uuid4()), "invalid"):
            with pytest.raises(Problem) as error:
                receipt_detail(conn, shop_id, missing)
            assert error.value.status == 404


def test_mismatched_quoted_unit_blocks_invoice_until_review(shop):
    # A milk bottle record cannot receive a case price simply by selecting it.
    item = dict(line(shop.product_id, 2, 50000), quoted_unit="case")
    payload = invoice("purchase", [item], 0, party=shop.supplier_id)
    review = draft(shop, payload)
    assert any("spoken unit is case" in issue for issue in review["issues"])
    with pytest.raises(Problem):
        approve(shop, review)
    assert quantity(balances(shop), shop.product_id) == 0
