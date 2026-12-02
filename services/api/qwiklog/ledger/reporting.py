"""Read stock, journal balances and recent receipts from one database snapshot."""

from qwiklog.errors import Problem
from .balances import TENDERS
from .review import valid_id


def summary(conn, shop_id):
    row = conn.execute(
        """
        WITH accounts AS (
            SELECT coalesce(sum(delta_paisa) FILTER (WHERE account = 'cash'), 0) AS cash,
                   coalesce(sum(delta_paisa) FILTER (WHERE account = 'bank'), 0) AS bank,
                   coalesce(sum(delta_paisa) FILTER (WHERE account = 'wallet'), 0) AS wallet,
                   -coalesce(sum(delta_paisa) FILTER (WHERE account IN ('sales', 'sales_returns')), 0) AS sales,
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
        SELECT a.cash AS cash_paisa, a.bank AS bank_paisa, a.wallet AS wallet_paisa, a.sales AS net_sales_paisa,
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
    """Trace a posted event to its source words, invoice lines, payments and journal."""
    event_id = valid_id(event_id)
    if event_id is None:
        raise Problem(404, "Receipt not found.")
    event = conn.execute(
        """
        SELECT e.id::text AS event_id, e.kind, e.business_date::text, e.total_paisa,
               e.due_paisa, e.paid_paisa, d.text, d.original_transcript, party.name AS party_name,
               e.reason, e.reference_date::text, e.original_event_id::text, e.replaces_event_id::text,
               (SELECT r.id::text FROM ledger_events r
                WHERE (r.shop_id, r.original_event_id) = (e.shop_id, e.id) AND r.kind = 'reversal') AS reversed_by,
               (SELECT r.id::text FROM ledger_events r
                WHERE (r.shop_id, r.replaces_event_id) = (e.shop_id, e.id)) AS replaced_by
        FROM ledger_events e
        JOIN ledger_drafts d ON (d.shop_id, d.id) = (e.shop_id, e.draft_id)
        LEFT JOIN parties party ON (party.shop_id, party.id) = (e.shop_id, e.party_id)
        WHERE e.shop_id = %s AND e.id = %s
        """,
        (shop_id, event_id),
    ).fetchone()
    if event is None:
        raise Problem(404, "Receipt not found.")
    journal = conn.execute(
        """
        SELECT account, delta_paisa, party_id::text, category FROM ledger_journal
        WHERE shop_id = %s AND event_id = %s ORDER BY line_no
        """,
        (shop_id, event_id),
    ).fetchall()
    event["payments"] = [{"tender": row["account"], "amount_paisa": abs(row["delta_paisa"])}
                         for row in journal if row["account"] in TENDERS]
    event["category"] = next((row["category"] for row in journal if row["category"]), None)
    event["journal"] = journal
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
    event["returnable"] = _returnable(conn, shop_id, event_id) if (
        event["kind"] in ("sale", "purchase") and not event["reversed_by"]) else []
    record = {**event, "discount_paisa": sum(line["discount_paisa"] for line in lines), "lines": lines}
    if allocations or event["kind"] in ("customer_receipt", "supplier_payment"):
        record["allocations"] = allocations
    return record


def _returnable(conn, shop_id, event_id):
    """For each line of a sale or purchase, how much standing returns have left to return."""
    return conn.execute(
        """
        SELECT l.line_no, p.name, p.unit, trim_scale(l.quantity)::text AS quantity,
               trim_scale(l.quantity - coalesce(r.returned, 0))::text AS remaining
        FROM ledger_lines l
        JOIN products p ON (p.shop_id, p.id) = (l.shop_id, l.product_id)
        LEFT JOIN LATERAL (
            SELECT sum(rl.quantity) AS returned
            FROM ledger_events re
            JOIN ledger_lines rl ON (rl.shop_id, rl.event_id) = (re.shop_id, re.id)
            WHERE (re.shop_id, re.original_event_id) = (l.shop_id, l.event_id)
              AND re.kind IN ('sales_return', 'purchase_return') AND rl.original_line_no = l.line_no
              AND (re.kind = 'purchase_return' OR rl.stock_delta > 0)   -- not a damaged write-off line
              AND NOT EXISTS (SELECT 1 FROM ledger_events x
                              WHERE (x.shop_id, x.original_event_id) = (re.shop_id, re.id) AND x.kind = 'reversal')
        ) r ON true
        WHERE l.shop_id = %s AND l.event_id = %s ORDER BY l.line_no
        """,
        (shop_id, event_id),
    ).fetchall()
