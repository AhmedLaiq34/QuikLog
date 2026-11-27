"""Review exact applications of one cash payment to a party's credit documents."""

from qwiklog.errors import Problem
from .balances import available_cash, lock_shop
from .drafts import insert_draft, lock_revision, save_revision
from .review import MAX_PAISA, valid_id
from .statements import party_statement

INPUT_FIELDS = {"party_id", "amount_paisa", "invoice_id"}


def _preview(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - INPUT_FIELDS:
        raise Problem(422, "Supply the party, cash amount and optional invoice.")
    amount = body.get("amount_paisa")
    if type(amount) is not int or not 0 < amount <= MAX_PAISA:
        raise Problem(422, "Enter a positive cash amount in whole paisa.")
    party_id = valid_id(body.get("party_id"))
    if party_id is None:
        raise Problem(422, "Supply a valid party ID.")
    invoice_id = valid_id(body.get("invoice_id"))
    if body.get("invoice_id") is not None and invoice_id is None:
        raise Problem(422, "Supply a valid invoice ID or omit it for oldest-first payment.")
    statement = party_statement(conn, shop_id, party_id)
    balance = statement["balance_paisa"]
    documents = [entry for entry in statement["entries"] if entry["outstanding_paisa"] is not None]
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
    kind = "customer_receipt" if statement["role"] == "customer" else "supplier_payment"
    if kind == "supplier_payment" and amount > available_cash(conn, shop_id):
        issues.append("The supplier payment exceeds the cash available. Reduce the amount or refresh "
                      "the preview after recording cash received.")
    return {
        "kind": kind, "party_id": party_id, "amount_paisa": amount, "invoice_id": invoice_id,
        "balance_before_paisa": balance, "balance_after_paisa": balance if issues else balance - amount,
        "allocations": allocations, "issues": issues,
    }


def validate_settlement(conn, shop_id, payload):
    if payload["issues"]:
        raise Problem(422, " ".join(payload["issues"]))
    body = {key: payload[key] for key in INPUT_FIELDS}
    current = _preview(conn, shop_id, body)
    if any(current[field] != payload[field] for field in current):
        details = " ".join(current["issues"]) or "The party balance or invoice allocations changed."
        raise Problem(409, f"{details} Refresh the payment preview and confirm the new revision.")


def _save_preview(conn, shop_id, actor_id, draft_id, version, preview):
    save_revision(conn, shop_id, actor_id, draft_id, version, {"draft_type": "settlement", **preview})
    return {"id": draft_id, "version": version, **preview, "status": "draft"}


def create_settlement(conn, shop_id, actor_id, body):
    lock_shop(conn, shop_id)
    preview = _preview(conn, shop_id, body)
    draft_id = insert_draft(conn, shop_id, actor_id, "Cash settlement")
    return _save_preview(conn, shop_id, actor_id, draft_id, 1, preview)


def edit_settlement(conn, shop_id, actor_id, draft_id, version, body):
    lock_shop(conn, shop_id)
    draft_id, _, _ = lock_revision(conn, shop_id, draft_id, version, settlement=True)
    preview = _preview(conn, shop_id, body)
    return _save_preview(conn, shop_id, actor_id, draft_id, version + 1, preview)
