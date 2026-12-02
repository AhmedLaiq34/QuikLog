"""Draft, preview and edit the kinds that have no card of their own: openings, expenses, returns, counts."""

from qwiklog.errors import Problem
from .balances import TENDERS, available, lock_shop
from .drafts import insert_draft, lock_revision, save_revision
from .posting import HANDLERS
from .posting import stock_count
from .posting.base import snapshot, stock_effects

ENTRY_KINDS = ("opening", "expense", "sales_return", "purchase_return", "stock_count")
LABELS = {"opening": "Opening balances", "expense": "Expense", "sales_return": "Sales return",
          "purchase_return": "Supplier return", "stock_count": "Stock count"}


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
    issues, posting = _handler(entry).prepare(conn, shop_id, entry)
    save_revision(conn, shop_id, actor_id, draft_id, version, {
        "draft_type": entry["kind"], "input": entry, "preview": {"issues": issues, "posting": snapshot(posting)}})
    return {"id": draft_id, "version": version, "kind": entry["kind"], "status": "draft", "input": entry,
            "issues": issues, "total_paisa": posting.total if posting else None,
            "effects": effects(conn, shop_id, posting, entry)}


def create_entry(conn, shop_id, actor_id, entry):
    _handler(entry)
    lock_shop(conn, shop_id)
    note = entry.get("note")
    draft_id = insert_draft(conn, shop_id, actor_id,
                            note.strip() if isinstance(note, str) and note.strip() else LABELS[entry["kind"]])
    return _save(conn, shop_id, actor_id, draft_id, 1, entry)


def edit_entry(conn, shop_id, actor_id, draft_id, version, entry):
    _handler(entry)
    lock_shop(conn, shop_id)
    draft_id, _, _ = lock_revision(conn, shop_id, draft_id, version, draft_type=entry["kind"])
    return _save(conn, shop_id, actor_id, draft_id, version + 1, entry)
