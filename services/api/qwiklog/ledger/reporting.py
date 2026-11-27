"""Read stock, journal balances and recent receipts from one database snapshot."""

from qwiklog.errors import Problem
from .review import valid_id


def summary(conn, shop_id):
    row = conn.execute(
        """
        WITH accounts AS (
            SELECT coalesce(sum(delta_paisa) FILTER (WHERE account = 'cash'), 0) AS cash,
                   -coalesce(sum(delta_paisa) FILTER (WHERE account = 'sales'), 0) AS sales,
                   coalesce(sum(delta_paisa) FILTER (WHERE account = 'cogs'), 0) AS cogs,
                   coalesce(sum(delta_paisa) FILTER (WHERE account = 'inventory'), 0) AS inventory,
                   coalesce(sum(delta_paisa) FILTER (WHERE account = 'receivable'), 0) AS receivable,
                   -coalesce(sum(delta_paisa) FILTER (WHERE account = 'payable'), 0) AS payable
            FROM ledger_journal WHERE shop_id = %(shop)s
        ), movements AS (
            SELECT product_id, sum(stock_delta) AS quantity
            FROM ledger_lines WHERE shop_id = %(shop)s GROUP BY product_id
        ), stock_rows AS (
            SELECT p.id AS product_id, p.name, p.unit,
                   trim_scale(coalesce(m.quantity, 0))::text AS quantity
            FROM products p LEFT JOIN movements m ON m.product_id = p.id
            WHERE p.shop_id = %(shop)s
        ), recent_rows AS (
            SELECT id AS event_id, kind, total_paisa, business_date, posting_seq
            FROM ledger_events WHERE shop_id = %(shop)s ORDER BY posting_seq DESC LIMIT 20
        )
        SELECT s.opening_cash_paisa + a.cash AS cash_paisa, a.sales AS net_sales_paisa,
               a.cogs AS cogs_paisa, a.inventory AS inventory_paisa,
               a.receivable AS receivable_paisa, a.payable AS payable_paisa,
               coalesce((SELECT jsonb_agg(to_jsonb(r) ORDER BY r.name, r.product_id)
                         FROM stock_rows r), '[]'::jsonb) AS stock,
               coalesce((SELECT jsonb_agg(to_jsonb(r) - 'posting_seq' ORDER BY r.posting_seq DESC)
                         FROM recent_rows r), '[]'::jsonb) AS recent
        FROM shops s CROSS JOIN accounts a WHERE s.id = %(shop)s
        """,
        {"shop": shop_id},
    ).fetchone()
    if row is None:
        raise Problem(404, "Shop not found.")
    # PostgreSQL sums bigint amounts as arbitrary-precision numeric.
    return {key: int(value) if key.endswith("_paisa") else value for key, value in row.items()}


def receipt_detail(conn, shop_id, event_id):
    """Trace a posted event to its source words, invoice lines and payment."""
    event_id = valid_id(event_id)
    if event_id is None:
        raise Problem(404, "Receipt not found.")
    event = conn.execute(
        """
        SELECT e.id::text AS event_id, e.kind, e.business_date::text, e.total_paisa,
               e.due_paisa, e.paid_paisa, d.text, d.original_transcript, party.name AS party_name
        FROM ledger_events e
        JOIN ledger_drafts d ON (d.shop_id, d.id) = (e.shop_id, e.draft_id)
        LEFT JOIN parties party ON (party.shop_id, party.id) = (e.shop_id, e.party_id)
        WHERE e.shop_id = %s AND e.id = %s
        """,
        (shop_id, event_id),
    ).fetchone()
    if event is None:
        raise Problem(404, "Receipt not found.")
    if event["kind"] in ("customer_receipt", "supplier_payment"):
        allocations = conn.execute(
            """
            SELECT a.invoice_id::text, invoice.business_date::text, a.amount_paisa
            FROM ledger_allocations a
            JOIN ledger_events invoice ON (invoice.shop_id, invoice.id) = (a.shop_id, a.invoice_id)
            WHERE a.shop_id = %s AND a.event_id = %s
            ORDER BY invoice.business_date, invoice.posting_seq
            """,
            (shop_id, event_id),
        ).fetchall()
        return {**event, "discount_paisa": 0, "lines": [], "allocations": allocations}
    lines = conn.execute(
        """
        SELECT p.name, trim_scale(l.quantity)::text AS quantity, p.unit, l.unit_price_paisa,
               l.discount_paisa, l.net_paisa
        FROM ledger_lines l
        JOIN products p ON (p.shop_id, p.id) = (l.shop_id, l.product_id)
        WHERE l.shop_id = %s AND l.event_id = %s ORDER BY l.line_no
        """,
        (shop_id, event_id),
    ).fetchall()
    return {**event, "discount_paisa": sum(line["discount_paisa"] for line in lines), "lines": lines}
