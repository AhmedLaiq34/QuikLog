"""Opening balances: the stock, tender balances and debts a shop already has when it starts."""

from decimal import Decimal
from fractions import Fraction

from qwiklog.errors import Problem
from ..balances import TENDERS
from ..review import QUANTITY, _paisa, round_paisa, valid_id
from .base import Posting, reference

FIELDS = {"kind", "stock", "tenders", "party_id", "amount_paisa", "reason", "reference_date"}


def _items(body, field, keys):
    items = body.get(field, [])
    if not isinstance(items, list) or len(items) > 100 or any(
            not isinstance(item, dict) or item.keys() - keys for item in items):
        raise Problem(422, f"Each {field} entry must be an object with {', '.join(sorted(keys))}.")
    return items


def _stock(conn, shop_id, items):
    """(issues, lines): each line a product, its quantity and what it cost in all."""
    ids = [valid_id(item.get("product_id")) for item in items]
    if None in ids:
        raise Problem(422, "Supply a valid product ID on each stock line.")
    names = {str(row["id"]): row["name"] for row in conn.execute(
        "SELECT id, name FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])", (shop_id, sorted(set(ids)))
    ).fetchall()}
    moved = {str(row["product_id"]) for row in conn.execute(
        """SELECT DISTINCT l.product_id FROM ledger_lines l
           WHERE l.shop_id = %s AND l.product_id = ANY(%s::uuid[]) AND qwiklog_is_standing(l.shop_id, l.event_id)""",
        (shop_id, sorted(set(ids)))).fetchall()}
    issues, lines = [], []
    for n, (item, product) in enumerate(zip(items, ids), 1):
        value, cost = item.get("quantity"), item.get("cost_paisa")
        quantity = Decimal(value) if isinstance(value, str) and QUANTITY.fullmatch(value) else None
        if product not in names:
            issues.append(f"Line {n}: choose a product from this shop.")
        elif product in moved:
            issues.append(f"Line {n}: {names[product]} already has stock movements, so opening stock would count "
                          "the same goods twice. Post a stock count or a correction instead.")
        if quantity is None or quantity <= 0:
            issues.append(f"Line {n}: enter a positive quantity (up to six decimal places).")
        if not _paisa(cost) or cost == 0:
            issues.append(f"Line {n}: enter what this stock cost.")
        if product in names and quantity and quantity > 0 and _paisa(cost) and cost:
            lines.append({"product_id": product, "quantity": quantity, "gross_paisa": cost, "discount_paisa": 0,
                          "net_paisa": cost, "unit_price_paisa": round_paisa(Fraction(cost) / Fraction(quantity)),
                          "stock_delta": quantity, "stock_value_delta_paisa": cost})
    return issues, lines


def _tenders(conn, shop_id, items):
    """(issues, legs) as (tender, amount) pairs."""
    issues = []
    if any(item.get("tender") not in TENDERS for item in items):
        issues.append("Choose cash, bank or wallet for each tender.")
    if len({item.get("tender") for item in items}) < len(items):
        issues.append("Each tender can appear only once.")
    if any(not _paisa(item.get("amount_paisa")) or item["amount_paisa"] == 0 for item in items):
        issues.append("Enter a positive amount for each tender.")
    if issues:
        return issues, []
    opened = {row["account"] for row in conn.execute(
        """SELECT DISTINCT j.account FROM ledger_events e
           JOIN ledger_journal j ON (j.shop_id, j.event_id) = (e.shop_id, e.id)
           WHERE e.shop_id = %s AND e.kind = 'opening' AND e.party_id IS NULL AND j.account = ANY(%s)
             AND qwiklog_is_standing(e.shop_id, e.id)""",
        (shop_id, [item["tender"] for item in items])).fetchall()}
    issues = [f"The {item['tender']} balance already has an opening amount, so a second one would count it twice. "
              "Post a correction instead." for item in items if item["tender"] in opened]
    return issues, [(item["tender"], item["amount_paisa"]) for item in items]


def _debt(conn, shop_id, body):
    """(issues, posting parts) of a customer's or supplier's opening debt: its journal and the party."""
    party, amount = valid_id(body.get("party_id")), body.get("amount_paisa")
    if body.get("party_id") is not None and party is None:
        raise Problem(422, "Supply a valid party ID.")
    if amount is not None and not _paisa(amount):
        raise Problem(422, "Enter the amount owed in whole paisa.")
    issues = []
    who = conn.execute("SELECT role FROM parties WHERE shop_id = %s AND id = %s", (shop_id, party)).fetchone()
    if party is None:
        issues.append("Choose the customer or supplier who owes or is owed.")
    elif who is None:
        issues.append("Choose a party from this shop.")
    if not amount:
        issues.append("Enter the amount owed.")
    if issues:
        return issues, None
    if who["role"] == "customer":
        return [], (amount, party, (("receivable", amount, party, None), ("opening_equity", -amount, None, None)))
    return [], (amount, party, (("opening_equity", amount, None, None), ("payable", -amount, party, None)))


def prepare(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - FIELDS:
        raise Problem(422, "The opening entry contains unsupported fields.")
    stock = _items(body, "stock", {"product_id", "quantity", "cost_paisa"})
    tender_items = _items(body, "tenders", {"tender", "amount_paisa"})
    issues, reason, reference_date = reference(conn, body)
    posting = {"kind": "opening", "reason": reason, "reference_date": reference_date}
    if body.get("party_id") is not None or body.get("amount_paisa") is not None:
        if stock or tender_items:
            issues.append("An opening debt has no stock or tender balances.")
        more, debt = _debt(conn, shop_id, body)
        issues += more
        if debt:
            amount, party, journal = debt
            posting |= {"total": amount, "due": amount, "party_id": party, "journal": journal}
    else:
        if not stock and not tender_items:
            issues.append("Enter opening stock, a tender balance or a debt.")
        more, lines = _stock(conn, shop_id, stock)
        issues += more
        more, legs = _tenders(conn, shop_id, tender_items)
        issues += more
        total = sum(line["net_paisa"] for line in lines) + sum(amount for _, amount in legs)
        journal = [("inventory", line["net_paisa"], None, None) for line in lines]
        journal += [(tender, amount, None, None) for tender, amount in legs]
        posting |= {"total": total, "lines": tuple(lines), "journal": (*journal, ("opening_equity", -total, None, None))}
    return list(dict.fromkeys(issues)), None if issues else Posting(**posting)
