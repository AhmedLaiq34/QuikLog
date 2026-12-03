"""Receipts and supplier payments: one tender leg against the party's open documents."""

from qwiklog.errors import Problem
from ..balances import TENDERS, available
from ..review import MAX_PAISA, valid_id
from ..statements import statement_entries
from .base import Posting, tenders

INPUT_FIELDS = {"party_id", "amount_paisa", "invoice_id", "tender"}


def payment_preview(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - INPUT_FIELDS:
        raise Problem(422, "Supply the party, amount, tender and optional invoice.")
    amount = body.get("amount_paisa")
    if type(amount) is not int or not 0 < amount <= MAX_PAISA:
        raise Problem(422, "Enter a positive amount in whole paisa.")
    # Fallback (docs/Phase 1 Docs/002-ledger.md): no tender means cash, as for drafts saved before tenders.
    tender = body.get("tender", "cash")
    if tender not in TENDERS:
        raise Problem(422, "Choose cash, bank or wallet.")
    party_id = valid_id(body.get("party_id"))
    if party_id is None:
        raise Problem(422, "Supply a valid party ID.")
    invoice_id = valid_id(body.get("invoice_id"))
    if body.get("invoice_id") is not None and invoice_id is None:
        raise Problem(422, "Supply a valid invoice ID or omit it for oldest-first payment.")
    _, role, entries = statement_entries(conn, shop_id, party_id)
    balance = entries[-1]["balance_paisa"] if entries else 0
    documents = [entry for entry in entries if entry["outstanding_paisa"] is not None]
    if invoice_id is not None:
        documents = [doc for doc in documents if doc["event_id"] == invoice_id]
        if not documents:
            raise Problem(404, "Credit document not found for this party.")

    remaining = amount
    allocations = []
    for doc in documents:
        applied = min(remaining, doc["outstanding_paisa"])
        if applied > 0:
            allocations.append({"invoice_id": doc["event_id"], "business_date": doc["business_date"],
                                "amount_paisa": applied})
            remaining -= applied
        if remaining == 0:
            break

    issues = []
    if remaining:
        issues.append("The amount exceeds the outstanding debt on the selected documents. "
                      "Reduce the amount or change the invoice selection.")
    kind = "customer_receipt" if role == "customer" else "supplier_payment"
    if kind == "supplier_payment" and amount > available(conn, shop_id)[tender]:
        issues.append(f"The supplier payment exceeds the {tender} available. Reduce the amount or refresh "
                      f"the preview after recording {tender} received.")
    return {
        "kind": kind, "party_id": party_id, "amount_paisa": amount, "invoice_id": invoice_id, "tender": tender,
        "balance_before_paisa": balance, "balance_after_paisa": balance if issues else balance - amount,
        "allocations": allocations, "issues": issues,
    }


def posting_of(preview):
    receipt = preview["kind"] == "customer_receipt"
    amount, party = preview["amount_paisa"], preview["party_id"]
    control = ("receivable", -amount, party, None) if receipt else ("payable", amount, party, None)
    return Posting(
        kind=preview["kind"], total=amount, paid=amount, party_id=party,
        journal=(*tenders([(preview["tender"], amount)], 1 if receipt else -1), control),
        allocations=tuple((a["invoice_id"], a["amount_paisa"]) for a in preview["allocations"]))


def prepare(conn, shop_id, body):
    shown = payment_preview(conn, shop_id, body)
    return shown["issues"], None if shown["issues"] else posting_of(shown)


def check(conn, shop_id, payload):
    """The posting for a stored review, if nothing it showed has changed since."""
    if payload["issues"]:
        raise Problem(422, " ".join(payload["issues"]))
    payload = {"tender": "cash", **payload}  # a draft saved before tenders existed
    current = payment_preview(conn, shop_id, {key: payload[key] for key in INPUT_FIELDS})
    if any(current[field] != payload[field] for field in current):
        details = " ".join(current["issues"]) or "The party balance or invoice allocations changed."
        raise Problem(409, f"{details} Refresh the payment preview and confirm the new revision.")
    return posting_of(current)
