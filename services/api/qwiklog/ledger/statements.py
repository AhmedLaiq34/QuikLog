"""Party credit documents and their dated cash settlements."""

from qwiklog.errors import Problem
from .review import valid_id


def party_statement(conn, shop_id, party_id):
    party_id = valid_id(party_id)
    if party_id is None:
        raise Problem(404, "Party not found.")
    rows = conn.execute(
        """
        SELECT p.name, p.role, e.id::text AS event_id, e.kind, e.business_date::text,
               CASE WHEN e.due_paisa > 0 THEN e.due_paisa ELSE -e.paid_paisa END AS delta_paisa,
               CASE WHEN e.due_paisa > 0 THEN e.due_paisa - coalesce((
                   SELECT sum(a.amount_paisa) FROM ledger_allocations a
                   WHERE (a.shop_id, a.invoice_id) = (e.shop_id, e.id)
               ), 0) END AS outstanding_paisa
        FROM parties p
        LEFT JOIN ledger_events e ON (e.shop_id, e.party_id) = (p.shop_id, p.id)
            AND (e.due_paisa > 0 OR e.kind IN ('customer_receipt', 'supplier_payment'))
        WHERE p.shop_id = %s AND p.id = %s
        ORDER BY e.business_date, e.posting_seq
        """,
        (shop_id, party_id),
    ).fetchall()
    if not rows:
        raise Problem(404, "Party not found.")
    entries = []
    balance = 0
    for row in rows:
        if row["event_id"] is None:
            continue
        balance += row["delta_paisa"]
        outstanding = row["outstanding_paisa"]
        entries.append({
            "event_id": row["event_id"], "kind": row["kind"], "business_date": row["business_date"],
            "delta_paisa": row["delta_paisa"], "balance_paisa": balance,
            "outstanding_paisa": int(outstanding) if outstanding is not None else None,
        })
    return {"party_id": party_id, "name": rows[0]["name"], "role": rows[0]["role"],
            "balance_paisa": balance, "entries": entries}
