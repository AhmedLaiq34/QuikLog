"""Reversal: the exact inverse of a standing entry, with its reason.

The journal, the lines and the allocations are the original's with the opposite sign (ADR 002, 3.2, 3.3
and 3.5): a document is closed by a positive allocation of its full due amount to itself, and whatever
the original allocated is reopened by negative copies. Later entries that depend on the original stand
in the way until they are corrected themselves, newest first. The database checks the same rules."""

from fractions import Fraction

from qwiklog.errors import Problem
from ..balances import TENDERS, available
from ..review import _text, valid_id
from .base import Posting, stock_on_hand

FIELDS = {"kind", "original_event_id", "reason"}


def dependents(conn, shop_id, event_id):
    """The later standing entries that stop an entry being reversed, newest first."""
    return [{"event_id": row["event_id"], "kind": row["kind"], "business_date": row["business_date"]}
            for row in conn.execute(
                """SELECT event_id::text AS event_id, kind, business_date::text AS business_date
                   FROM qwiklog_dependents(%s, %s, NULL) ORDER BY posting_seq DESC""", (shop_id, event_id))]


def _original(conn, shop_id, original_id):
    """The entry to reverse with its lines, journal and allocations, or None if there is no such entry."""
    event = conn.execute(
        """SELECT e.id::text AS id, e.kind, e.total_paisa, e.due_paisa, e.party_id::text AS party_id,
                  EXISTS (SELECT 1 FROM ledger_events r
                          WHERE (r.shop_id, r.original_event_id) = (e.shop_id, e.id) AND r.kind = 'reversal') AS reversed
           FROM ledger_events e WHERE e.shop_id = %s AND e.id = %s""", (shop_id, original_id)).fetchone()
    if event is None:
        return None
    event["lines"] = conn.execute(
        """SELECT line_no, product_id::text AS product_id, quantity, unit_price_paisa, gross_paisa, discount_paisa,
                  net_paisa, stock_delta, stock_value_delta_paisa
           FROM ledger_lines WHERE shop_id = %s AND event_id = %s ORDER BY line_no""", (shop_id, original_id)).fetchall()
    event["journal"] = conn.execute(
        """SELECT account, delta_paisa, party_id::text AS party_id, category FROM ledger_journal
           WHERE shop_id = %s AND event_id = %s ORDER BY line_no""", (shop_id, original_id)).fetchall()
    event["allocations"] = conn.execute(
        """SELECT invoice_id::text AS invoice_id, amount_paisa FROM ledger_allocations
           WHERE shop_id = %s AND event_id = %s ORDER BY invoice_id""", (shop_id, original_id)).fetchall()
    return event


def _stock_issues(conn, shop_id, lines):
    """One sentence for each product whose stock or stock value the reversal would take below zero."""
    change = {}
    for line in lines:
        held = change.setdefault(line["product_id"], [Fraction(0), 0])
        held[0] += Fraction(line["stock_delta"])
        held[1] += line["stock_value_delta_paisa"]
    on_hand = stock_on_hand(conn, shop_id, change)
    names = {str(row["id"]): row["name"] for row in conn.execute(
        "SELECT id, name FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])", (shop_id, sorted(change)))}
    issues = []
    for product, (quantity, value) in change.items():
        held_quantity, held_value = on_hand.get(product, (Fraction(0), 0))
        if held_quantity + quantity < 0 or held_value + value < 0 or (held_quantity + quantity == 0 and held_value + value):
            issues.append(f"Reversing this entry would leave {names[product]} with stock below zero.")
    return issues


def prepare(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - FIELDS:
        raise Problem(422, "A correction needs the entry to reverse and the reason.")
    reason = body.get("reason")
    if reason is not None and (not isinstance(reason, str) or len(reason) > 500):
        raise Problem(422, "Enter the reason in up to 500 characters.")
    original_id = valid_id(body.get("original_event_id"))
    original = _original(conn, shop_id, original_id) if original_id else None
    if original is None:
        raise Problem(404, "The entry to correct was not found.")
    if original["kind"] == "reversal":
        return ["A reversal cannot be reversed. Enter the entry again instead."], None
    if original["reversed"]:
        return ["This entry was already reversed."], None
    posting = Posting(
        kind="reversal", total=original["total_paisa"], party_id=original["party_id"], original_event_id=original_id,
        reason=reason if _text(reason, 500) else None,
        lines=tuple({"product_id": line["product_id"], "quantity": line["quantity"],
                     "unit_price_paisa": line["unit_price_paisa"], "gross_paisa": line["gross_paisa"],
                     "discount_paisa": line["discount_paisa"], "net_paisa": line["net_paisa"],
                     "stock_delta": -line["stock_delta"], "stock_value_delta_paisa": -line["stock_value_delta_paisa"],
                     "original_line_no": line["line_no"]} for line in original["lines"]),
        journal=tuple((entry["account"], -entry["delta_paisa"], entry["party_id"], entry["category"])
                      for entry in original["journal"]),
        allocations=(*((entry["invoice_id"], -entry["amount_paisa"]) for entry in original["allocations"]),
                     *(((original_id, original["due_paisa"]),) if original["due_paisa"] else ())))
    issues = [] if posting.reason else ["Give the reason for the correction."]
    later = dependents(conn, shop_id, original_id)
    if later:
        named = ", ".join(f"{row['kind'].replace('_', ' ')} of {row['business_date']}" for row in later)
        issues.append(f"Later entries depend on this one: {named}. Correct them first, newest first.")
    held = available(conn, shop_id)
    for tender in TENDERS:
        change = sum(delta for account, delta, _, _ in posting.journal if account == tender)
        if held[tender] + change < 0:
            issues.append(f"Reversing this entry would take the {tender} below zero: {held[tender]} paisa is available.")
    issues += _stock_issues(conn, shop_id, posting.lines)
    return issues, posting
