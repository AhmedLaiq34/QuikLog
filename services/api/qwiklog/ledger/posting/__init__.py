"""Post one reviewed revision in the caller's transaction.

Each kind has a handler module with prepare(conn, shop_id, body) -> (issues, Posting or None).
A card's preview and the confirmation call the same prepare. confirm() does no accounting: it
locks the shop, checks the key, reads the revision, asks the handler, and inserts what it returns."""

import hashlib
import json
from uuid import uuid4

from qwiklog.errors import Problem
from .. import drafts  # a module, not a name: drafts imports this package too
from ..balances import lock_shop
from ..review import valid_id
from . import expense, merchandise, opening, returns, settlement, stock_count
from .base import snapshot

HANDLERS = {
    "sale": merchandise, "purchase": merchandise,
    "customer_receipt": settlement, "supplier_payment": settlement,
    "opening": opening, "expense": expense, "stock_count": stock_count,
    "sales_return": returns, "purchase_return": returns,
}


def _receipt(row):
    return {"event_id": str(row["id"]), "draft_id": str(row["draft_id"]),
            "total_paisa": row["total_paisa"], "due_paisa": row["due_paisa"]}


def insert_event(conn, shop_id, actor_id, draft_id, version, key, digest, posting):
    event_id = str(uuid4())
    event = conn.execute(
        """INSERT INTO ledger_events
           (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,
            total_paisa,due_paisa,paid_paisa,credit_paisa,party_id,original_event_id,reason,reference_date)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           RETURNING id, draft_id, total_paisa, due_paisa""",
        (shop_id, event_id, draft_id, version, key, digest, actor_id, posting.kind, posting.total,
         posting.due, posting.paid, posting.credit, posting.party_id, posting.original_event_id,
         posting.reason, posting.reference_date),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO ledger_allocations (shop_id,event_id,invoice_id,amount_paisa)
               VALUES (%s,%s,%s,%s)""",
            [(shop_id, event_id, invoice_id, amount) for invoice_id, amount in posting.allocations],
        )
        cursor.executemany(
            """INSERT INTO ledger_lines
               (shop_id,event_id,line_no,product_id,quantity,unit_price_paisa,gross_paisa,
                discount_paisa,net_paisa,stock_delta,stock_value_delta_paisa,
                original_line_no,condition,counted_quantity,expected_quantity)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            [(shop_id, event_id, n, line["product_id"], line["quantity"], line["unit_price_paisa"],
              line["gross_paisa"], line["discount_paisa"], line["net_paisa"], line["stock_delta"],
              line["stock_value_delta_paisa"], line.get("original_line_no"), line.get("condition"),
              line.get("counted_quantity"), line.get("expected_quantity"))
             for n, line in enumerate(posting.lines, 1)],
        )
        cursor.executemany(
            """INSERT INTO ledger_journal (shop_id,event_id,line_no,account,delta_paisa,party_id,category)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            [(shop_id, event_id, n, *entry) for n, entry in enumerate(posting.journal, 1)],
        )
    return event


def _prepared(conn, shop_id, payload):
    """The posting of a stored revision, or the refusal that stops it."""
    draft_type = payload.get("draft_type")
    if draft_type == "settlement":
        return settlement.check(conn, shop_id, payload)
    if draft_type is None:
        issues, posting = merchandise.prepare(conn, shop_id, payload)
        if issues:
            raise Problem(422, " ".join(issues))
        return posting
    handler = HANDLERS.get(draft_type)
    if handler is None:
        raise Problem(422, "This kind of entry cannot be posted yet.")
    stored = payload["preview"]
    if stored["issues"]:
        raise Problem(422, " ".join(stored["issues"]))
    issues, posting = handler.prepare(conn, shop_id, payload["input"])
    if issues or snapshot(posting) != stored["posting"]:
        raise Problem(409, "The figures changed. Refresh the preview.")
    return posting


def confirm(conn, shop_id, actor_id, draft_id, version, key):
    draft_id = valid_id(draft_id)
    if draft_id is None:
        raise Problem(404, "Draft not found.")
    if type(version) is not int or version < 1:
        raise Problem(422, "Supply a positive draft version.")
    if not isinstance(key, str) or not key.strip() or len(key) > 200 or chr(0) in key:
        raise Problem(422, "Supply an idempotency key between 1 and 200 characters.")
    lock_shop(conn, shop_id)
    previous = conn.execute(
        """SELECT id, draft_id, draft_version, total_paisa, due_paisa FROM ledger_events
           WHERE shop_id = %s AND idempotency_key = %s""", (shop_id, key),
    ).fetchone()
    if previous:
        if str(previous["draft_id"]) != draft_id or previous["draft_version"] != version:
            raise Problem(409, "This confirmation key belongs to a different draft or revision.")
        return _receipt(previous)

    _, _, payload = drafts.lock_revision(conn, shop_id, draft_id, version)
    posting = _prepared(conn, shop_id, payload)
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    event = insert_event(conn, shop_id, actor_id, draft_id, version, key, digest, posting)
    conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE shop_id = %s AND id = %s",
                 (shop_id, draft_id))
    return _receipt(event)
