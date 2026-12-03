"""Sales returns and supplier returns: goods coming back, or going back, against an earlier invoice.

What a line may return is the cumulative rounded share of the original line (ADR 002, return
entitlements), so several partial returns recover its quantity, net and cost exactly. The value of the
return reduces what is still owed on the invoice first; only the rest moves through tenders."""

from decimal import Decimal
from fractions import Fraction

from qwiklog.errors import Problem
from ..balances import available
from ..review import MAX_PAISA, _positive_quantity, payments, round_paisa, valid_id
from .base import Posting, issue_cost, quantity_text, reference, stock_on_hand, tenders

INPUT_FIELDS = {"kind", "original_event_id", "lines", "payments", "reason", "reference_date"}
LINE_FIELDS = {"sales_return": {"original_line_no", "quantity", "condition"},
               "purchase_return": {"original_line_no", "quantity", "credit_paisa"}}
ORIGINAL = {"sales_return": ("sale", "sales return"), "purchase_return": ("purchase", "supplier return")}


def _original(conn, shop_id, body, kind):
    """The invoice the return names, its lines, and what standing returns have already taken from each."""
    if not isinstance(body, dict) or body.keys() - INPUT_FIELDS or not isinstance(body.get("lines"), list) \
            or len(body["lines"]) > 100:
        raise Problem(422, "Supply the original entry and the lines to return.")
    for n, item in enumerate(body["lines"], 1):
        if not isinstance(item, dict) or item.keys() != LINE_FIELDS[kind] or type(item["original_line_no"]) is not int:
            raise Problem(422, f"Line {n} must contain {', '.join(sorted(LINE_FIELDS[kind]))}.")
    original_id = valid_id(body.get("original_event_id"))
    original = conn.execute(
        """SELECT e.id::text AS id, e.kind, e.party_id::text AS party_id, e.due_paisa,
                  EXISTS (SELECT 1 FROM ledger_events r
                          WHERE (r.shop_id, r.original_event_id) = (e.shop_id, e.id) AND r.kind = 'reversal') AS reversed,
                  e.due_paisa - coalesce((SELECT sum(a.amount_paisa) FROM ledger_allocations a
                                          WHERE (a.shop_id, a.invoice_id) = (e.shop_id, e.id)), 0) AS outstanding
           FROM ledger_events e WHERE e.shop_id = %s AND e.id = %s""", (shop_id, original_id),
    ).fetchone() if original_id else None
    if original is None:
        raise Problem(404, "The original entry was not found.")
    lines = {row["line_no"]: row for row in conn.execute(
        """SELECT line_no, product_id::text AS product_id, quantity, unit_price_paisa, net_paisa,
                  -stock_value_delta_paisa AS cost_paisa FROM ledger_lines
           WHERE shop_id = %s AND event_id = %s""", (shop_id, original["id"])).fetchall()}
    # What each line has already sent back, by returns that still stand. A write-off line is no second return.
    done = {row["original_line_no"]: {"quantity": Fraction(row["quantity"]), "net": int(row["net"]),
                                      "cost": int(row["cost"])} for row in conn.execute(
        """SELECT rl.original_line_no, sum(rl.quantity) AS quantity, sum(rl.net_paisa) AS net,
                  sum(rl.stock_value_delta_paisa) AS cost
           FROM ledger_events re JOIN ledger_lines rl ON (rl.shop_id, rl.event_id) = (re.shop_id, re.id)
           WHERE re.shop_id = %s AND re.original_event_id = %s AND re.kind = %s
             AND (re.kind = 'purchase_return' OR rl.stock_delta > 0)
             AND NOT EXISTS (SELECT 1 FROM ledger_events x
                             WHERE (x.shop_id, x.original_event_id) = (re.shop_id, re.id) AND x.kind = 'reversal')
           GROUP BY rl.original_line_no""", (shop_id, original["id"], kind)).fetchall()}
    return original, lines, {no: done.get(no, {"quantity": Fraction(0), "net": 0, "cost": 0}) for no in lines}


def _take(n, item, lines, done):
    """(issue, original line, quantity) for a request line: the line it names and how much of it may go."""
    original = lines.get(item["original_line_no"])
    if original is None:
        return f"Line {n}: the original has no line {item['original_line_no']}.", None, None
    if not _positive_quantity(item["quantity"]):
        return f"Line {n}: enter a quantity above zero, up to six decimal places.", None, None
    quantity = Decimal(item["quantity"])
    left = Fraction(original["quantity"]) - done[original["line_no"]]["quantity"]
    if Fraction(quantity) > left:
        return f"Line {n}: only {quantity_text(left)} can still be returned from line {original['line_no']}.", None, None
    return None, original, quantity


def _legs(conn, shop_id, body, kind, money):
    """(issues, tender legs) for the money that moves through tenders. Nothing is assumed: with none given,
    and money to move, the owner is asked how."""
    given = body.get("payments") or []
    if not given and money:
        what = "refund is paid" if kind == "sales_return" else "is received"
        return [f"Choose how the {money} paisa {what}."], []
    issues, legs = payments(given, money, None)
    legs = legs or []
    if kind == "sales_return":
        held = available(conn, shop_id)
        issues += [f"The refund exceeds the {tender} available." for tender, amount in legs if amount > held[tender]]
    return issues, legs


def prepare(conn, shop_id, body):
    kind = body.get("kind") if isinstance(body, dict) else None
    if kind not in LINE_FIELDS:
        raise Problem(422, "Choose a sales return or a supplier return.")
    original, lines, done = _original(conn, shop_id, body, kind)
    needed, noun = ORIGINAL[kind]
    issues, reason, reference_date = reference(conn, body)
    if original["kind"] != needed:
        issues.append(f"A {noun} needs a {needed} to return against.")
    elif original["reversed"]:
        issues.append(f"This {needed} was reversed, so nothing can be returned against it.")
    if not body["lines"]:
        issues.append("Add at least one line to return.")
    if issues:
        return list(dict.fromkeys(issues)), None
    sale = kind == "sales_return"
    items, values = [], []
    for n, item in enumerate(body["lines"], 1):
        issue, original_line, quantity = _take(n, item, lines, done)
        if issue is None and sale and item["condition"] not in ("resalable", "damaged"):
            issue = f"Line {n}: choose resalable or damaged."
        if issue is None and not sale and not (type(item["credit_paisa"]) is int
                                               and 0 <= item["credit_paisa"] <= MAX_PAISA):
            issue = f"Line {n}: enter the supplier's credit in whole paisa."
        if issue is None and not sale:
            remaining = original_line["net_paisa"] - done[original_line["line_no"]]["net"]
            if item["credit_paisa"] > remaining:
                issue = f"Line {n}: the credit cannot exceed the {remaining} paisa left of this line's cost."
        if issue:
            issues.append(issue)
            continue
        if not sale and item["credit_paisa"] == 0 and reason is None:
            issues.append(f"Line {n}: with no supplier credit the goods are booked as a loss. Give the reason.")
        state = done[original_line["line_no"]]
        cumulative = state["quantity"] + Fraction(quantity)
        if sale:
            net = round_paisa(Fraction(original_line["net_paisa"]) * cumulative / Fraction(original_line["quantity"])) \
                - state["net"]
            cost = round_paisa(Fraction(original_line["cost_paisa"]) * cumulative / Fraction(original_line["quantity"])) \
                - state["cost"]
            state["cost"] += cost
        else:
            net = item["credit_paisa"]
        state["quantity"], state["net"] = cumulative, state["net"] + net
        items.append({"product_id": original_line["product_id"], "quantity": quantity,
                      "unit_price_paisa": original_line["unit_price_paisa"], "gross_paisa": net, "discount_paisa": 0,
                      "net_paisa": net, "original_line_no": original_line["line_no"], "cost": cost if sale else None,
                      "condition": item["condition"] if sale else None})
    if issues:
        return list(dict.fromkeys(issues)), None
    if not sale:
        more, values = issue_cost(stock_on_hand(conn, shop_id, [i["product_id"] for i in items]), items)
        if more:
            return list(dict.fromkeys(more)), None
    total = sum(i["net_paisa"] for i in items)
    credit = min(total, int(original["outstanding"]))
    legs_issues, legs = _legs(conn, shop_id, body, kind, total - credit)
    party = original["party_id"]
    journal = [("sales_returns", total, None, None)] if sale else []
    if credit:
        journal.append(("receivable" if sale else "payable", -credit if sale else credit, party, None))
    journal += tenders(legs, -1 if sale else 1)
    posted = []
    for item, value in zip(items, values or [None] * len(items)):
        cost, condition = item.pop("cost"), item["condition"]
        if sale:
            posted.append({**item, "stock_delta": item["quantity"], "stock_value_delta_paisa": cost})
            journal += [("inventory", cost, None, None), ("cogs", -cost, None, None)]
            if condition == "damaged":    # written off at once: the same cost leaves again, as damage
                posted.append({**item, "unit_price_paisa": 0, "gross_paisa": 0, "net_paisa": 0,
                               "stock_delta": -item["quantity"], "stock_value_delta_paisa": -cost})
                journal += [("damage", cost, None, None), ("inventory", -cost, None, None)]
        else:
            posted.append({**item, "stock_delta": -item["quantity"], "stock_value_delta_paisa": value})
            journal.append(("inventory", value, None, None))
    if not sale:
        journal.append(("purchase_return_variance", -sum(values) - total, None, None))
    return list(dict.fromkeys(legs_issues)), Posting(
        kind=kind, total=total, paid=total - credit, credit=credit, party_id=party, lines=tuple(posted),
        journal=tuple(entry for entry in journal if entry[1]),
        allocations=((original["id"], credit),) if credit else (), original_event_id=original["id"],
        reason=reason, reference_date=reference_date)
