"""Post one reviewed revision in the caller's transaction.

Each kind has a handler module with prepare(conn, shop_id, body) -> (issues, Posting or None).
A card's preview and the confirmation call the same prepare. confirm() does no accounting: it
locks the shop, checks the key, reads the revision, asks the handler, and inserts what it returns."""

import hashlib
import json
from contextlib import contextmanager
from uuid import uuid4

from qwiklog.errors import Problem
from .. import drafts  # a module, not a name: drafts imports this package too
from ..balances import lock_shop
from ..review import valid_id
from . import expense, merchandise, opening, returns, reversal, settlement, stock_count
from .base import snapshot

HANDLERS = {
    "sale": merchandise, "purchase": merchandise,
    "customer_receipt": settlement, "supplier_payment": settlement,
    "opening": opening, "expense": expense, "stock_count": stock_count,
    "sales_return": returns, "purchase_return": returns, "reversal": reversal,
}


def _receipt(row):
    return {"event_id": str(row["id"]), "draft_id": str(row["draft_id"]),
            "total_paisa": row["total_paisa"], "due_paisa": row["due_paisa"]}


def insert_event(conn, shop_id, actor_id, draft_id, version, key, digest, posting, replaces_event_id=None):
    event_id = str(uuid4())
    event = conn.execute(
        """INSERT INTO ledger_events
           (shop_id,id,draft_id,draft_version,idempotency_key,payload_hash,actor_id,kind,
            total_paisa,due_paisa,paid_paisa,credit_paisa,party_id,original_event_id,reason,reference_date,
            replaces_event_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           RETURNING id, draft_id, total_paisa, due_paisa""",
        (shop_id, event_id, draft_id, version, key, digest, actor_id, posting.kind, posting.total,
         posting.due, posting.paid, posting.credit, posting.party_id, posting.original_event_id,
         posting.reason, posting.reference_date, replaces_event_id),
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
    if issues and handler is reversal:   # what stands in the way now is named, not "the figures changed"
        raise Problem(422, " ".join(issues))
    if issues or snapshot(posting) != stored["posting"]:
        raise Problem(409, "The figures changed. Refresh the preview.")
    return posting


def replaced_by(conn, shop_id, draft_id):
    """The entry that a draft replaces, or None for a draft that is not a replacement."""
    row = conn.execute("SELECT replaces_event_id::text AS replaces FROM ledger_drafts WHERE shop_id = %s AND id = %s",
                       (shop_id, draft_id)).fetchone()
    return row and row["replaces"]


@contextmanager
def preview_after_reversal(conn, shop_id, actor_id, event_id):
    """Inside the block the entry is reversed, as it will be once its correction posts, so that stock, tenders
    and balances are what the replacement will find. Nothing written inside is kept. Without an entry
    (an ordinary draft) the block is not changed. An entry that stands reversed already needs no help."""
    if event_id is None:
        yield
        return
    with conn.transaction(force_rollback=True):
        issues, posting = reversal.prepare(conn, shop_id, {"kind": "reversal", "original_event_id": event_id,
                                                           "reason": "Preview of the reversal"})
        if posting is not None:
            if issues:
                raise Problem(409, "The entry can no longer be reversed. " + " ".join(issues))
            draft_id = drafts.insert_draft(conn, shop_id, actor_id, "Reversal preview")
            drafts.save_revision(conn, shop_id, actor_id, draft_id, 1, {"draft_type": "reversal"})
            insert_event(conn, shop_id, actor_id, draft_id, 1, str(uuid4()), "preview", posting)
            conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE shop_id = %s AND id = %s",
                         (shop_id, draft_id))
        yield


def _post(conn, shop_id, actor_id, draft_id, version, payload, key, replaces_event_id=None):
    posting = _prepared(conn, shop_id, payload)
    if replaces_event_id and posting.kind != conn.execute(
            "SELECT kind FROM ledger_events WHERE shop_id = %s AND id = %s",
            (shop_id, replaces_event_id)).fetchone()["kind"]:
        raise Problem(422, "A replacement must be the same kind of entry as the one it replaces.")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    event = insert_event(conn, shop_id, actor_id, draft_id, version, key, digest, posting, replaces_event_id)
    conn.execute("UPDATE ledger_drafts SET status = 'posted' WHERE shop_id = %s AND id = %s",
                 (shop_id, draft_id))
    return event


def _replacement(replacement):
    """(draft id, version) of the replacement a request names, or None."""
    if replacement is None:
        return None
    if not isinstance(replacement, dict) or replacement.keys() != {"draft_id", "version"} \
            or type(replacement["version"]) is not int or replacement["version"] < 1:
        raise Problem(422, "Name the replacement draft and its version.")
    draft_id = valid_id(replacement["draft_id"])
    if draft_id is None:
        raise Problem(404, "Draft not found.")
    return draft_id, replacement["version"]


def confirm(conn, shop_id, actor_id, draft_id, version, key, replacement=None):
    """Post a reviewed draft. A reversal may be confirmed with its replacement, {draft_id, version}: the reversal
    posts first and the replacement second, with the key `<key>:replacement`, in one transaction."""
    draft_id = valid_id(draft_id)
    if draft_id is None:
        raise Problem(404, "Draft not found.")
    if type(version) is not int or version < 1:
        raise Problem(422, "Supply a positive draft version.")
    if not isinstance(key, str) or not key.strip() or len(key) > 200 or chr(0) in key:
        raise Problem(422, "Supply an idempotency key between 1 and 200 characters.")
    if key.endswith(":replacement"):   # the key a replacement is posted under; a draft's own key must not collide with it
        raise Problem(422, "The idempotency key cannot end in :replacement.")
    named = _replacement(replacement)
    if named and len(key) > 180:
        raise Problem(422, "Supply an idempotency key of up to 180 characters to post a replacement with it.")
    lock_shop(conn, shop_id)
    previous = conn.execute(
        """SELECT id, draft_id, draft_version, total_paisa, due_paisa FROM ledger_events
           WHERE shop_id = %s AND idempotency_key = %s""", (shop_id, key),
    ).fetchone()
    if previous:
        if str(previous["draft_id"]) != draft_id or previous["draft_version"] != version:
            raise Problem(409, "This confirmation key belongs to a different draft or revision.")
        second = conn.execute(
            """SELECT id, draft_id, draft_version, total_paisa, due_paisa FROM ledger_events
               WHERE shop_id = %s AND idempotency_key = %s""", (shop_id, key + ":replacement")).fetchone()
        if (second and (str(second["draft_id"]), second["draft_version"])) != named:
            raise Problem(409, "This confirmation key belongs to a different replacement.")
        return _receipt(previous) | ({"replacement": _receipt(second)} if second else {})

    with conn.transaction():   # a replacement that cannot post takes its reversal with it
        _, _, payload = drafts.lock_revision(conn, shop_id, draft_id, version)
        if replaced_by(conn, shop_id, draft_id):
            raise Problem(409, "A replacement is confirmed together with its reversal.")
        if named:
            if payload.get("draft_type") != "reversal":
                raise Problem(409, "Only a reversal is confirmed with a replacement.")
            second_id, second_version = named
            _, _, second_payload = drafts.lock_revision(conn, shop_id, second_id, second_version)
            if replaced_by(conn, shop_id, second_id) != payload["input"]["original_event_id"]:
                raise Problem(409, "That draft does not replace the entry being reversed.")
        event = _post(conn, shop_id, actor_id, draft_id, version, payload, key)
        receipt = _receipt(event)
        if named:
            second = _post(conn, shop_id, actor_id, second_id, second_version, second_payload, key + ":replacement",
                           payload["input"]["original_event_id"])
            receipt["replacement"] = _receipt(second)
    return receipt
