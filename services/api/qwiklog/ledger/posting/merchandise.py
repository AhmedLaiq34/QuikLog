"""Sale and purchase: the invoice, its tender legs, the party's balance and the stock it moves."""

from ..balances import available
from ..review import inspect_payload, valid_id
from .base import Posting, issue_cost, reference, stock_on_hand, tenders


def prepare(conn, shop_id, body):
    issues, lines, total, due, legs = inspect_payload(conn, shop_id, body)
    more, reason, reference_date = reference(conn, body)
    issues += more
    kind = body.get("kind")
    if total is None or due is None or legs is None or kind not in ("sale", "purchase"):
        return list(dict.fromkeys(issues)), None
    sale = kind == "sale"
    party = valid_id(body.get("party_id"))
    if sale:
        cost_issues, values = issue_cost(stock_on_hand(conn, shop_id, [line["product_id"] for line in lines]), lines)
        issues += cost_issues
        if cost_issues:
            return list(dict.fromkeys(issues)), None
    else:
        values = [line["net_paisa"] for line in lines]
        held = available(conn, shop_id)
        issues += [f"The purchase payment exceeds the {tender} available." for tender, amount in legs
                   if amount > held[tender]]
    journal = tenders(legs, 1 if sale else -1)
    if sale:
        journal.append(("sales", -total, None, None))
    if due:
        journal.append(("receivable" if sale else "payable", due if sale else -due, party, None))
    for value in values:
        journal.append(("inventory", value, None, None))
        if sale:
            journal.append(("cogs", -value, None, None))
    posting = Posting(
        kind=kind, total=total, paid=total - due, due=due, party_id=party,
        lines=tuple({**line, "stock_delta": -line["quantity"] if sale else line["quantity"],
                     "stock_value_delta_paisa": value} for line, value in zip(lines, values)),
        journal=tuple(entry for entry in journal if entry[1]), reason=reason, reference_date=reference_date)
    return list(dict.fromkeys(issues)), posting
