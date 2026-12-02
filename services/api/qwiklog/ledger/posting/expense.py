"""Expenses: money spent on the business, paid now from one or more tenders."""

from qwiklog.errors import Problem
from ..balances import available
from ..review import MAX_PAISA, _paisa, _text, payments
from .base import Posting, reference, tenders

CATEGORIES = ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other")
FIELDS = {"kind", "category", "amount_paisa", "payments", "note", "reason", "reference_date"}


def prepare(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - FIELDS:
        raise Problem(422, "The expense contains unsupported fields.")
    category, amount, note = body.get("category"), body.get("amount_paisa"), body.get("note")
    if category not in CATEGORIES:
        raise Problem(422, "Choose an expense category from the list.")
    if amount is not None and not (_paisa(amount) and amount <= MAX_PAISA):
        raise Problem(422, "Enter the amount in whole paisa.")
    if note is not None and not isinstance(note, str):
        raise Problem(422, "The note must be text.")
    issues, reason, reference_date = reference(conn, body)
    if not amount:
        issues.append("Enter the amount spent.")
    if category == "other" and not (note and _text(note, 160)):
        issues.append("Add a note saying what this expense was for.")
    legs = None
    if body.get("payments") is None:
        issues.append("Choose how it was paid.")
    elif amount:
        more, legs = payments(body["payments"], amount, None)
        issues += more
        held = available(conn, shop_id)
        issues += [f"The expense exceeds the {tender} available." for tender, paid in legs or [] if paid > held[tender]]
    if issues or not legs:
        return list(dict.fromkeys(issues)), None
    return [], Posting(
        kind="expense", total=amount, paid=amount, reason=reason, reference_date=reference_date,
        journal=(("operating_expense", amount, None, category), *tenders(legs, -1)))
