"""Draft, preview and edit the kinds that have no card of their own: openings, expenses, returns, counts,
and the corrections that reverse an entry and prepare its replacement."""

from qwiklog.errors import Problem
from .balances import TENDERS, available, lock_shop
from .drafts import create_draft, insert_draft, lock_revision, save_revision
from .posting import HANDLERS, preview_after_reversal, replaced_by, reversal
from .posting import stock_count
from .posting.base import snapshot, stock_effects
from .review import valid_id
from .settlements import create_settlement

ENTRY_KINDS = ("opening", "expense", "sales_return", "purchase_return", "stock_count")
LABELS = {"opening": "Opening balances", "expense": "Expense", "sales_return": "Sales return",
          "purchase_return": "Supplier return", "stock_count": "Stock count", "reversal": "Reversal"}


def effects(conn, shop_id, posting, entry=None):
    """What approving the posting would change: stock, tenders and the party's balance.

    A count's stock rows come from what was counted, so that a surplus whose value is still to be typed
    shows its stock change and the average on offer, though there is no posting yet."""
    counting = entry is not None and entry.get("kind") == "stock_count"
    if posting is None:
        return {"stock": stock_count.stock_effects(conn, shop_id, entry) if counting else [], "tenders": [],
                "party": None, "credit_paisa": 0, "refund_paisa": 0, "dependents": []}
    held = available(conn, shop_id)
    changes = {tender: sum(delta for account, delta, _, _ in posting.journal if account == tender)
               for tender in TENDERS}
    party = None
    if posting.party_id:
        who = conn.execute("SELECT name, role FROM parties WHERE shop_id = %s AND id = %s",
                           (shop_id, posting.party_id)).fetchone()
        sign = 1 if who["role"] == "customer" else -1
        before = sign * int(conn.execute(
            """SELECT coalesce(sum(delta_paisa), 0) AS balance FROM ledger_journal
               WHERE shop_id = %s AND party_id = %s AND account IN ('receivable', 'payable')""",
            (shop_id, posting.party_id)).fetchone()["balance"])
        change = sign * sum(delta for account, delta, party_id, _ in posting.journal
                            if party_id and account in ("receivable", "payable"))
        party = {"id": posting.party_id, "name": who["name"], "before": before, "change": change,
                 "after": before + change}
    return {
        "stock": stock_count.stock_effects(conn, shop_id, entry) if counting else stock_effects(conn, shop_id, posting),
        "tenders": [{"tender": tender, "before": held[tender], "change": change, "after": held[tender] + change}
                    for tender, change in changes.items() if change],
        "party": party, "credit_paisa": posting.credit,
        "refund_paisa": posting.paid if posting.kind in ("sales_return", "purchase_return") else 0,
        "dependents": [],
    }


def _handler(entry):
    kind = entry.get("kind") if isinstance(entry, dict) else None
    if kind not in ENTRY_KINDS or kind not in HANDLERS:
        raise Problem(422, "This kind of entry cannot be recorded yet.")
    return HANDLERS[kind]


def _save(conn, shop_id, actor_id, draft_id, version, entry):
    with preview_after_reversal(conn, shop_id, actor_id, replaced_by(conn, shop_id, draft_id)):
        issues, posting = _handler(entry).prepare(conn, shop_id, entry)
        shown = effects(conn, shop_id, posting, entry)
    save_revision(conn, shop_id, actor_id, draft_id, version, {
        "draft_type": entry["kind"], "input": entry, "preview": {"issues": issues, "posting": snapshot(posting)}})
    return {"id": draft_id, "version": version, "kind": entry["kind"], "status": "draft", "input": entry,
            "issues": issues, "total_paisa": posting.total if posting else None, "effects": shown}


def create_entry(conn, shop_id, actor_id, entry, replaces_event_id=None):
    _handler(entry)
    lock_shop(conn, shop_id)
    note = entry.get("note")
    draft_id = insert_draft(conn, shop_id, actor_id,
                            note.strip() if isinstance(note, str) and note.strip() else LABELS[entry["kind"]],
                            replaces_event_id=replaces_event_id)
    return _save(conn, shop_id, actor_id, draft_id, 1, entry)


def edit_entry(conn, shop_id, actor_id, draft_id, version, entry):
    _handler(entry)
    lock_shop(conn, shop_id)
    draft_id, _, _ = lock_revision(conn, shop_id, draft_id, version, draft_type=entry["kind"])
    return _save(conn, shop_id, actor_id, draft_id, version + 1, entry)


def _replacement(conn, shop_id, actor_id, original_id):
    """A draft of the original's kind, filled in from the revision that was approved, and marked as its replacement."""
    was = conn.execute(
        """SELECT e.kind, d.text, r.payload FROM ledger_events e
           JOIN ledger_drafts d ON (d.shop_id, d.id) = (e.shop_id, e.draft_id)
           JOIN ledger_revisions r ON (r.shop_id, r.draft_id, r.version) = (e.shop_id, e.draft_id, e.draft_version)
           WHERE e.shop_id = %s AND e.id = %s""", (shop_id, original_id)).fetchone()
    payload = was["payload"]
    if was["kind"] in ("sale", "purchase"):
        return create_draft(conn, shop_id, actor_id, was["text"], {**payload, "issues": []},
                            replaces_event_id=original_id)
    if was["kind"] in ("customer_receipt", "supplier_payment"):
        keys = ("party_id", "amount_paisa", "invoice_id", "tender")
        return create_settlement(conn, shop_id, actor_id, {key: payload[key] for key in keys if key in payload},
                                 replaces_event_id=original_id)
    return create_entry(conn, shop_id, actor_id, payload["input"], replaces_event_id=original_id)


def create_correction(conn, shop_id, actor_id, event_id, reason, replace):
    """Draft the reversal of an entry and, when asked, the draft that replaces it.

    The reversal preview names what stands in the way: later entries that depend on this one, or a tender
    or stock that would go below zero. With such issues no replacement is drafted, because there is no
    reversal to preview it against. Both drafts are confirmed by one request on the reversal."""
    lock_shop(conn, shop_id)
    entry = {"kind": "reversal", "original_event_id": valid_id(event_id), "reason": reason}
    issues, posting = reversal.prepare(conn, shop_id, entry)
    draft_id = insert_draft(conn, shop_id, actor_id, LABELS["reversal"])
    save_revision(conn, shop_id, actor_id, draft_id, 1, {
        "draft_type": "reversal", "input": entry, "preview": {"issues": issues, "posting": snapshot(posting)}})
    shown = effects(conn, shop_id, posting)
    shown["dependents"] = reversal.dependents(conn, shop_id, entry["original_event_id"]) if posting else []
    preview = {"id": draft_id, "version": 1, "kind": "reversal", "status": "draft", "input": entry, "issues": issues,
               "total_paisa": posting.total if posting else None, "effects": shown}
    return {"reversal": preview,
            "replacement": _replacement(conn, shop_id, actor_id, entry["original_event_id"])
            if replace and posting and not issues else None}
