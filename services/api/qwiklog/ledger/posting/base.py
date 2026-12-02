"""What the posting handlers share: the Posting itself, stock on hand and its issue cost, tender legs."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction

from qwiklog.errors import Problem
from ..review import MAX_PAISA, _text, round_paisa


@dataclass(frozen=True)
class Posting:
    kind: str
    total: int
    paid: int = 0
    due: int = 0
    credit: int = 0
    party_id: str | None = None
    lines: tuple[dict, ...] = ()               # ledger_lines columns
    journal: tuple[tuple, ...] = ()            # (account, delta_paisa, party_id, category)
    allocations: tuple[tuple[str, int], ...] = ()
    original_event_id: str | None = None
    reason: str | None = None
    reference_date: date | None = None


def stock_on_hand(conn, shop_id, product_ids):
    """{product_id: (quantity, value_paisa)} from the stock movements of the given products."""
    rows = conn.execute(
        """SELECT product_id, SUM(stock_delta) AS quantity, SUM(stock_value_delta_paisa) AS value
           FROM ledger_lines WHERE shop_id = %s AND product_id = ANY(%s::uuid[])
           GROUP BY product_id""", (shop_id, sorted(set(product_ids))),
    ).fetchall()
    return {str(row["product_id"]): (Fraction(row["quantity"]), int(row["value"])) for row in rows}


def issue_cost(on_hand, lines):
    """The moving-average cost of issuing each line in order: (issues, values), values negative.

    Each line sees the stock the lines before it left. The last unit takes all the value that remains."""
    balances = dict(on_hand)
    issues, values = [], []
    for n, line in enumerate(lines, 1):
        pid = line["product_id"]
        held, value = balances.get(pid, (0, 0))
        quantity = Fraction(line["quantity"])
        if held < quantity:
            issues.append(f"Line {n} exceeds the quantity currently in stock.")
            continue
        cost = round_paisa(value * quantity / held)
        if cost > MAX_PAISA:
            issues.append(f"The stock value issued on line {n} exceeds the supported amount.")
            continue
        values.append(-cost)
        balances[pid] = (held - quantity, value - cost)
    return issues, values


def tenders(legs, sign):
    """Journal entries for tender legs: sign is +1 where the shop receives, -1 where it pays."""
    return [(tender, sign * amount, None, None) for tender, amount in legs]


def reference(conn, body):
    """The reason and the earlier date an entry may carry: (issues, reason, reference_date).

    An earlier date is a late discovery posted today. It needs a reason and cannot be after today."""
    reason, given = body.get("reason"), body.get("reference_date")
    if reason is not None and not _text(reason, 500):
        raise Problem(422, "Enter the reason in up to 500 characters.")
    if given is None:
        return [], reason, None
    try:
        earlier = date.fromisoformat(given)
    except (TypeError, ValueError):
        raise Problem(422, "Enter the earlier date as year-month-day.") from None
    today = conn.execute("SELECT (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date AS today").fetchone()["today"]
    issues = []
    if earlier > today:
        issues.append("The earlier date cannot be after today.")
    if reason is None:
        issues.append("Give the reason for the earlier date.")
    return issues, reason, earlier


def _plain(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (Decimal, Fraction)):
        return str(value)
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def snapshot(posting):
    """The posting as plain JSON values, for the stored preview and for comparing it with now."""
    if posting is None:
        return None
    return _plain({field: getattr(posting, field) for field in posting.__dataclass_fields__})


def quantity_text(value):
    """An exact quantity as a plain decimal string: 2.5, 100, 0."""
    if isinstance(value, Fraction):
        value = Decimal(value.numerator) / Decimal(value.denominator)
    return format(Decimal(value).normalize(), "f")


def stock_effects(conn, shop_id, posting):
    """What the posting does to each product's stock: before, change and after, in line order."""
    if posting is None:
        return []
    change = {}
    for line in posting.lines:
        change[line["product_id"]] = change.get(line["product_id"], 0) + Fraction(line["stock_delta"])
    held = stock_on_hand(conn, shop_id, change)
    names = {str(row["id"]): row for row in conn.execute(
        "SELECT id, name, unit FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])",
        (shop_id, sorted(change))).fetchall()}
    return [{"product_id": pid, "name": names[pid]["name"], "unit": names[pid]["unit"],
             "before": quantity_text(held.get(pid, (0, 0))[0]), "change": quantity_text(delta),
             "after": quantity_text(held.get(pid, (0, 0))[0] + delta)}
            for pid, delta in change.items() if pid in names]  # another shop's product is an issue, not an effect
