"""Stock counts: the books are brought to what the shelf holds.

A shortage leaves stock at the moving-average cost and goes to shrinkage. A surplus is valued by the owner
and goes to count gain; the average is offered on the card and never filled in. The expected quantity of a
line is the product's quantity before the count, so a movement after the preview makes the preview stale."""

from decimal import Decimal
from fractions import Fraction

from qwiklog.errors import Problem
from ..review import QUANTITY, _paisa, round_paisa, valid_id
from .base import Posting, issue_cost, quantity_text, reference, stock_on_hand

FIELDS = {"kind", "reason", "lines", "reference_date"}
LINE_FIELDS = {"product_id", "counted_quantity", "value_paisa"}


def _decimal(value):
    return Decimal(quantity_text(value))


def _shelf(conn, shop_id, body):
    """(issues, rows): the lines that name a product of this shop once, with a usable counted quantity.

    Each row holds the product, what the books held, its value, what was counted and the value the owner gave."""
    raw = body.get("lines")
    if not isinstance(raw, list) or len(raw) > 100 or any(
            not isinstance(item, dict) or item.keys() - LINE_FIELDS for item in raw):
        raise Problem(422, "A count needs a list of lines with product, counted quantity and value.")
    ids = [valid_id(item.get("product_id")) for item in raw]
    if None in ids:
        raise Problem(422, "Supply a valid product ID on each line.")
    if any(not isinstance(item.get("counted_quantity"), str) for item in raw) or any(
            item.get("value_paisa") is not None and not _paisa(item["value_paisa"]) for item in raw):
        raise Problem(422, "Give each counted quantity as text and each value in whole paisa.")
    issues = [] if raw else ["Add at least one counted product."]
    known = {str(row["id"]) for row in conn.execute(
        "SELECT id FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])", (shop_id, sorted(set(ids)))).fetchall()}
    on_hand = stock_on_hand(conn, shop_id, ids)
    rows, seen = [], set()
    for n, (item, product) in enumerate(zip(raw, ids), 1):
        if product not in known:
            issues.append(f"Line {n}: choose a product from this shop.")
        elif product in seen:
            issues.append(f"Line {n}: this product is already counted above.")
        elif not QUANTITY.fullmatch(item["counted_quantity"]):
            issues.append(f"Line {n}: enter the counted quantity, zero or more, up to six decimal places.")
        else:
            held, value = on_hand.get(product, (Fraction(0), 0))
            rows.append({"n": n, "product_id": product, "held": held, "value": value,
                         "counted": Fraction(Decimal(item["counted_quantity"])), "given": item.get("value_paisa")})
        seen.add(product)
    return issues, rows


def stock_effects(conn, shop_id, body):
    """What the card shows for each product that differs: before, change and after. A surplus also
    carries the moving-average value of the extra units when the product has one."""
    _, rows = _shelf(conn, shop_id, body)
    names = {str(row["id"]): row for row in conn.execute(
        "SELECT id, name, unit FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])",
        (shop_id, [row["product_id"] for row in rows])).fetchall()}
    effects = []
    for row in rows:
        change = row["counted"] - row["held"]
        if change == 0:
            continue
        effect = {"product_id": row["product_id"], "name": names[row["product_id"]]["name"],
                  "unit": names[row["product_id"]]["unit"], "before": quantity_text(row["held"]),
                  "change": quantity_text(change), "after": quantity_text(row["counted"])}
        if change > 0 and row["held"] > 0 and row["value"] > 0:
            effect["average_value_paisa"] = round_paisa(row["value"] * change / row["held"])
        effects.append(effect)
    return effects


def prepare(conn, shop_id, body):
    if not isinstance(body, dict) or body.keys() - FIELDS:
        raise Problem(422, "The count contains unsupported fields.")
    issues, reason, reference_date = reference(conn, body)
    if reason is None:
        issues.append("Give the reason for the count.")
    more, rows = _shelf(conn, shop_id, body)
    issues += more
    shortages = [row for row in rows if row["counted"] < row["held"]]
    more, costs = issue_cost({row["product_id"]: (row["held"], row["value"]) for row in rows},
                             [{"product_id": row["product_id"], "quantity": row["held"] - row["counted"]}
                              for row in shortages])
    issues += more
    costs = iter(costs)
    lines, journal, total = [], [], 0
    for row in rows:
        change = row["counted"] - row["held"]
        if change <= 0 and row["given"] is not None:
            issues.append(f"Line {row['n']}: only a surplus takes a value.")
        if change == 0:
            continue
        if change < 0:
            value = next(costs, 0)
            journal += [("shrinkage", -value, None, None), ("inventory", value, None, None)]
        else:
            value = row["given"] or 0
            if not value:
                issues.append(f"Line {row['n']}: enter the value of the {quantity_text(change)} extra units.")
            journal += [("inventory", value, None, None), ("count_gain", -value, None, None)]
        total += abs(value)
        lines.append({"product_id": row["product_id"], "quantity": _decimal(abs(change)), "unit_price_paisa": 0,
                      "gross_paisa": 0, "discount_paisa": 0, "net_paisa": 0, "stock_delta": _decimal(change),
                      "stock_value_delta_paisa": value, "counted_quantity": _decimal(row["counted"]),
                      "expected_quantity": _decimal(row["held"])})
    if not issues and not lines:
        issues.append("Nothing differs from the books, so there is nothing to post.")
    if issues:
        return list(dict.fromkeys(issues)), None
    return [], Posting(kind="stock_count", total=total, lines=tuple(lines),
                       journal=tuple(entry for entry in journal if entry[1]),
                       reason=reason, reference_date=reference_date)
