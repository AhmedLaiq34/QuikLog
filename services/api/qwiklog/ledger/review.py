"""Recompute the figures on a review card from its exact base-unit inputs."""

import re
from decimal import Decimal
from fractions import Fraction
from uuid import UUID

from qwiklog.capture.vocab import base_unit
from qwiklog.errors import Problem
from .balances import TENDERS

MAX_PAISA = 2**63 - 1
QUANTITY = re.compile(r"(?:[0-9]{1,12}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})")
FIELDS = {"kind", "lines", "party_id", "paid_paisa", "discount_paisa", "issues", "paid_source", "spoken_paid",
          "spoken_discount", "party_choices", "payments", "reason", "reference_date"}
LINE_FIELDS = {"product_id", "quantity", "unit_price_paisa", "quoted_unit", "price_source", "spoken_price",
               "spoken_quantity", "choices", "role_note"}


def valid_id(value):
    if isinstance(value, UUID):
        return str(value)
    if not isinstance(value, str):
        return None
    try:
        return str(UUID(value))
    except ValueError:
        return None


def _paisa(value):
    return type(value) is int and 0 <= value <= MAX_PAISA


def _text(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _positive_quantity(value):
    return isinstance(value, str) and bool(QUANTITY.fullmatch(value)) and Decimal(value) > 0


def _check_spoken(value, where):
    """An amount said in words, with the number reader's suggestion and the review's if it differs.
    Shown on the card, never posted."""
    if value is None:
        return
    if (not isinstance(value, dict) or not {"words", "paisa"} <= value.keys() <= {"words", "paisa", "other_paisa",
                                                                                  "reason"}
            or not _text(value["words"], 4000)
            or not (value["paisa"] is None or (_paisa(value["paisa"]) and value["paisa"] > 0))
            or ("other_paisa" in value and not (_paisa(value["other_paisa"]) and value["other_paisa"] > 0))
            or ("reason" in value and not _text(value["reason"], 300))):
        raise Problem(422, f"{where}: the amount said in words is not recognised.")


def _check_spoken_quantity(value, where):
    """A quantity said in words on which the readings did not agree. Shown on the card, never posted."""
    if value is None:
        return
    if (not isinstance(value, dict) or not {"words", "value"} <= value.keys() <= {"words", "value", "other", "reason"}
            or not _text(value["words"], 4000)
            or not (value["value"] is None or _positive_quantity(value["value"]))
            or ("other" in value and not _positive_quantity(value["other"]))
            or ("reason" in value and not _text(value["reason"], 300))):
        raise Problem(422, f"{where}: the quantity said in words is not recognised.")


def _check_choices(value, where):
    """Records offered where the model could not choose. Shown on the card, never posted."""
    if value is not None and (not isinstance(value, list) or len(value) > 8
                              or any(not isinstance(item, str) or not valid_id(item) for item in value)):
        raise Problem(422, f"{where}: the offered records are not recognised.")


def round_paisa(exact: Fraction) -> int:
    """Round a nonnegative fractional paisa amount half up."""
    return (2 * exact.numerator + exact.denominator) // (2 * exact.denominator)


def payments(value, paid, source):
    """The tender legs of a sale or purchase, as (tender, amount) pairs, or None with the issues.

    Fallback (docs/Phase 1 Docs/002-ledger.md): with no list, everything paid is cash. The entry graph
    reports cash only, and drafts saved before tenders existed have no list."""
    if value is None:
        return [], ([("cash", paid)] if paid else [])
    if not isinstance(value, list) or len(value) > 10 or any(
            not isinstance(item, dict) or item.keys() != {"tender", "amount_paisa"} for item in value):
        raise Problem(422, "Each payment needs a tender and an amount.")
    issues = []
    if source is not None:
        issues.append("The amount paid was filled in from an earlier total. Enter how much was paid and how.")
    if any(item["tender"] not in TENDERS for item in value):
        issues.append("Choose cash, bank or wallet for each payment.")
    if len({item["tender"] for item in value}) < len(value):
        issues.append("Each way of paying can appear only once.")
    if any(not (_paisa(item["amount_paisa"]) and item["amount_paisa"] > 0) for item in value):
        issues.append("Enter a positive whole-paisa amount for each payment.")
    elif _paisa(paid) and sum(item["amount_paisa"] for item in value) != paid:
        issues.append("The payments must add up to the amount paid.")
    if issues:
        return issues, None
    return [], [(item["tender"], item["amount_paisa"]) for item in value]


def _allocate(lines, gross, discount):
    if not gross:
        return
    shares = [divmod(line["gross_paisa"] * discount, gross) for line in lines]
    extra = discount - sum(whole for whole, _ in shares)
    # Line numbers are stable within an immutable revision.
    priority = sorted(range(len(lines)), key=lambda i: (-shares[i][1], i))
    bonus = set(priority[:extra])
    for i, line in enumerate(lines):
        line["discount_paisa"] = shares[i][0] + (i in bonus)
        line["net_paisa"] = line["gross_paisa"] - line["discount_paisa"]


def inspect_payload(conn, shop_id, payload):
    """Return blockers, priced lines, the totals and the tender legs. Unavailable ones are None."""
    if not isinstance(payload, dict):
        raise Problem(422, "The draft payload must be an object.")
    if payload.keys() - FIELDS:
        raise Problem(422, "The draft contains unsupported fields.")
    if payload.get("paid_source") not in (None, "total"):
        raise Problem(422, "The cash source is not recognised.")
    _check_spoken(payload.get("spoken_paid"), "Cash")
    _check_spoken(payload.get("spoken_discount"), "Discount")
    _check_choices(payload.get("party_choices"), "Customer or supplier")
    supplied = payload.get("issues", [])
    if not isinstance(supplied, list) or any(not isinstance(x, str) or not x.strip() for x in supplied):
        raise Problem(422, "Draft issues must be a list of messages.")
    issues = list(supplied)
    kind = payload.get("kind")
    if kind not in ("sale", "purchase"):
        issues.append("Choose sale or purchase.")

    raw = payload.get("lines")
    if not isinstance(raw, list) or not raw:
        issues.append("Add at least one product line.")
        raw = []
    if len(raw) > 100:
        raise Problem(422, "A draft can contain up to 100 product lines.")
    ids = {pid for line in raw if isinstance(line, dict) and (pid := valid_id(line.get("product_id")))}
    products = {}
    if ids:
        products = {
            str(row["id"]): row["unit"] for row in conn.execute(
                "SELECT id, unit FROM products WHERE shop_id = %s AND id = ANY(%s::uuid[])",
                (shop_id, sorted(ids)),
            ).fetchall()
        }
    lines = []
    for n, line in enumerate(raw, 1):
        if not isinstance(line, dict) or line.keys() - LINE_FIELDS:
            raise Problem(422, f"Line {n} must contain product, quantity and unit price fields.")
        product = valid_id(line.get("product_id"))
        _check_spoken(line.get("spoken_price"), f"Line {n}")
        _check_spoken_quantity(line.get("spoken_quantity"), f"Line {n}")
        _check_choices(line.get("choices"), f"Line {n}")
        if line.get("role_note") is not None and not _text(line["role_note"], 300):
            raise Problem(422, f"Line {n}: the note about the amount is not recognised.")
        if line.get("price_source") not in (None, "catalogue"):
            raise Problem(422, f"Line {n}: the price source is not recognised.")
        if line.get("price_source") and kind == "purchase":
            issues.append(f"Line {n}: the price is the catalogue sale price. Enter what you paid.")
        unit = line.get("quoted_unit")
        if unit is not None and (not isinstance(unit, str) or not unit.strip() or len(unit) > 160):
            raise Problem(422, f"Line {n}: the quoted unit must be short text.")
        if unit and product in products and base_unit(products[product]) != base_unit(unit):
            issues.append(f"Line {n}: the spoken unit is {unit}. Re-enter quantity and price in {products[product]}.")
        if product not in products:
            issues.append(f"Line {n}: choose a product from this shop.")
        value = line.get("quantity")
        quantity = Decimal(value) if isinstance(value, str) and QUANTITY.fullmatch(value) else None
        price = line.get("unit_price_paisa")
        if quantity is None or quantity <= 0:
            issues.append(f"Line {n}: enter a positive base-unit quantity (up to six decimal places).")
        if not _paisa(price):
            issues.append(f"Line {n}: enter a nonnegative whole-paisa unit price.")
        if quantity is not None and quantity > 0 and _paisa(price):
            gross = round_paisa(Fraction(quantity) * price)
            lines.append({"product_id": product, "quantity": quantity, "unit_price_paisa": price,
                          "gross_paisa": gross, "discount_paisa": 0, "net_paisa": gross})

    gross = sum(line["gross_paisa"] for line in lines)
    discount = payload.get("discount_paisa", 0)
    total = None
    if not _paisa(discount):
        issues.append("Enter a nonnegative whole-paisa invoice discount.")
    elif raw and len(lines) == len(raw):
        if gross > MAX_PAISA:
            issues.append("The invoice exceeds the supported amount.")
        elif discount > gross:
            issues.append("The discount exceeds the gross invoice amount.")
        else:
            total = gross - discount
            _allocate(lines, gross, discount)

    paid = payload.get("paid_paisa")
    due = None
    legs = None
    if _paisa(paid):
        pay_issues, legs = payments(payload.get("payments"), paid, payload.get("paid_source"))
        issues.extend(pay_issues)
    if not _paisa(paid):
        direction = "pay" if kind == "purchase" else "receive" if kind == "sale" else "exchange"
        issues.append(f"How much cash did you {direction}? Enter zero if the whole amount is on credit.")
    elif total is not None:
        if payload.get("paid_source") == "total" and paid != total:
            issues.append("The cash was filled in from an earlier total. Enter the cash amount.")
        if paid > total:
            issues.append("Cash paid exceeds the discounted invoice amount.")
        else:
            due = total - paid

    party = payload.get("party_id")
    if party is not None:
        pid = valid_id(party)
        row = conn.execute(
            "SELECT role FROM parties WHERE shop_id = %s AND id = %s", (shop_id, pid)
        ).fetchone() if pid else None
        if not row:
            issues.append("Choose a party from this shop.")
        elif kind in ("sale", "purchase") and row["role"] != ("customer" if kind == "sale" else "supplier"):
            issues.append("Choose a customer for a sale or a supplier for a purchase.")
    elif due:
        issues.append("Choose the customer or supplier who owes or is owed the remaining balance.")
    return list(dict.fromkeys(issues)), lines, total, due, legs
