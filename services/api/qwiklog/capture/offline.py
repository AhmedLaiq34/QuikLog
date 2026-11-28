"""Bounded single-line capture grammar. The caller stores the original transcript."""

import re
from decimal import Decimal
from fractions import Fraction

from .vocab import base_unit, candidates, normalize


_WORD_NUMBERS = {
    "one": "1", "two": "2", "ten": "10", "ek": "1", "aik": "1", "do": "2",
    "das": "10", "aadha": "0.5", "ایک": "1", "دو": "2", "دس": "10",
    "آدھا": "0.5", "ڈیڑھ": "1.5", "ڈیڑھ سو": "150",
}
_WORD_PATTERN = "|".join(re.escape(word) for word in sorted(_WORD_NUMBERS, key=len, reverse=True))
_QUANTITY = rf"(?:[0-9]{{1,12}}(?:\.[0-9]{{1,6}})?|{_WORD_PATTERN})"
_MONEY = rf"(?:[0-9]{{1,16}}(?:\.[0-9]{{1,2}})?|{_WORD_PATTERN})"
_LINE = re.compile(rf"({_QUANTITY}) (.+)")
# A separator before a local price is a space or a spoken-clause comma.
# Require whitespace after the comma to avoid reading fragments of grouped numbers.
_SEPARATOR = r"(?: |[,،] )"
_PRICES = [
    re.compile(rf"(.+?) at (?:pkr|rs\.?) ({_MONEY}) (each|per [^,،]+)"),
    re.compile(rf"(.+?)(?: at |{_SEPARATOR})({_MONEY}) (?:rupay|rupees|روپے) (each|(?:per |fi |فی )?[^,، ]+)"),
]
_SETTLEMENT = re.compile(rf"(.+?){_SEPARATOR}(on credit|all on credit|udhaar|sab udhaar|ادھار|"
                         r"for cash|in cash|cash|naqad|نقد)")
_CREDIT = {"on credit", "all on credit", "udhaar", "sab udhaar", "ادھار"}
_VERBS = {
    "sale": {"becha", "bechi", "beche", "بیچا", "بیچی", "بیچے"},
    "purchase": {"khareeda", "khareedi", "kharida", "kharidi", "خریدا", "خریدی", "خریدے"},
}
_GAVE = {"diya", "diye", "di", "دیا", "دیے", "دی"}
_COUNTED_UNITS = {"piece", "bottle", "packet", "case", "box", "bag"}
_ENTRY_HELP = "Clarify the entry as one sale or purchase with a quantity and catalogue item."


def _price_matches_unit(basis, unit):
    if basis is None:
        return False
    if basis == "each":
        return unit in _COUNTED_UNITS
    return base_unit(re.sub(r"^(?:per|fi|فی) ", "", basis)) == unit


def _product(phrase, products, issues):
    """Consider a full SKU name and an explicit unit before or after the SKU."""
    # Product names and units can both have several words. Inspect every token
    # boundary, only allowing the split when the entire unit matches that SKU.
    words = phrase.split()
    interpretations = [(row, None) for row in candidates(phrase, products)]
    mismatched = False
    for i in range(1, len(words)):
        left, right = " ".join(words[:i]), " ".join(words[i:])
        for unit, name in ((left, right.removeprefix("of ")), (right, left)):
            matches = candidates(name, products)
            compatible = [row for row in matches if base_unit(unit) == base_unit(row["unit"])]
            if compatible and len(matches) > 1:
                issues.append("Several catalogue products share this name. Choose the SKU.")
                return None
            interpretations.extend((row, unit) for row in compatible)
            mismatched = mismatched or bool(matches)

    if len(interpretations) == 1:
        row, unit = interpretations[0]
        if unit is None and base_unit(row["unit"]) not in _COUNTED_UNITS:
            issues.append("Specify the quantity in this product’s catalogue unit.")
        return row
    if interpretations:
        issues.append("Several catalogue entries or unit readings match. Choose the product and unit.")
    elif mismatched:
        issues.append("Confirm the pack or unit and any extra wording against the catalogue item.")
    else:
        issues.append("Choose the catalogue product and check the full item description.")
    return None


def _party_parts(body, kind, local):
    if local:
        marker = r" (?:ko|کو) " if kind == "sale" else r" (?:se|سے) "
        parts = re.split(marker, body, maxsplit=1)
        return (parts[1], parts[0]) if len(parts) == 2 else (body, None)
    product, marker, party = body.partition(" to " if kind == "sale" else " from ")
    return product, party if marker else None


def extract_offline(text: str, catalog: dict) -> dict:
    line = {"product_id": None, "quantity": None, "unit_price_paisa": None}
    issues = []
    draft = {"kind": None, "lines": [line], "party_id": None, "paid_paisa": None,
             "discount_paisa": 0, "issues": issues}

    # All parsing operates on a copy. Never strip signs, decimal points, or
    # internal punctuation. Only one sentence-final stop is optional.
    body = normalize(text)
    if body.endswith((".", "۔")):
        body = body[:-1]
    if len(body) > 1000 or len(body.split()) > 60:
        issues.append(_ENTRY_HELP)
        return draft
    initial, _, rest = body.partition(" ")
    local = initial not in ("bought", "purchased", "sold")
    gave = False
    # Roman Urdu can put the purchase verb before a trailing per-unit price.
    # Match the complete clause to preserve uncertainty about extra qualifiers.
    if local:
        priced = re.fullmatch(
            rf"(.+?) (khareedi|khareeda|kharidi|kharida|bechi|becha|beche) "
            rf"({_MONEY} (?:rupay|rupees))(?: (each|(?:fi|per) [^ ,]+))?(?: ki)?", body
        )
        if priced:
            item_phrase, transaction_verb, amount, basis = priced.groups()
            if basis:
                item_phrase = f"{item_phrase} {amount} {basis}"
            else:
                issues.append(f"Was {amount} for one unit or the full bill? Enter the confirmed unit price.")
            body = f"{item_phrase} {transaction_verb}"
        body, _, verb = body.rpartition(" ")
        gave = verb in _GAVE
        kind = "sale" if gave else next((k for k, verbs in _VERBS.items() if verb in verbs), None)
        if kind is None:
            issues.append(_ENTRY_HELP)
            return draft
    else:
        kind = "sale" if initial == "sold" else "purchase"
        body = rest

    settlement = None
    if match := _SETTLEMENT.fullmatch(body):
        body, settlement = match.groups()
    price = basis = None
    for pattern in _PRICES:
        if match := pattern.fullmatch(body):
            body, amount, basis = match.groups()
            price = int(Decimal(_WORD_NUMBERS.get(amount, amount)) * 100)
            break

    if gave and settlement is None and price is None:
        issues.append("Clarify whether the items were sold or simply given.")
        return draft
    draft["kind"] = kind
    item, party = _party_parts(body, kind, local)
    if party is not None:
        role = "customer" if kind == "sale" else "supplier"
        matches = candidates(party, catalog["parties"], role=role)
        if len(matches) == 1:
            draft["party_id"] = str(matches[0]["id"])
        else:
            issues.append(f"Choose the {role} and check the wording after their name.")
    if settlement in _CREDIT:
        draft["paid_paisa"] = 0

    match = _LINE.fullmatch(item)
    if match is None:
        issues.append("Specify a positive quantity followed by the catalogue item and its unit.")
        return draft
    quantity, phrase = match.groups()
    quantity = _WORD_NUMBERS.get(quantity, quantity)
    if not Decimal(quantity):
        issues.append("Specify a positive quantity.")
        return draft
    previous_issues = len(issues)
    if base_unit(phrase) in _COUNTED_UNITS:
        issues.append(f"Which product came in {phrase}? Choose it or add it to the catalogue.")
        product = None
    else:
        product = _product(phrase, catalog["products"], issues)
    if product is None:
        # Retain the quoted basis so choosing a SKU can recheck its unit.
        words = phrase.split()
        units = {base_unit(words[0]), base_unit(words[-1])} & _COUNTED_UNITS
        if len(units) == 1:
            quoted_unit = units.pop()
            line.update(quantity=quantity, quoted_unit=quoted_unit)
            if _price_matches_unit(basis, quoted_unit):
                line["unit_price_paisa"] = price
        return draft
    line["product_id"] = str(product["id"])
    if len(issues) > previous_issues:
        return draft
    line["quantity"] = quantity
    unit = base_unit(product["unit"])
    if basis is not None:
        if _price_matches_unit(basis, unit):
            line["unit_price_paisa"] = price
        else:
            issues.append("Specify the price per catalogue base unit.")
    elif kind == "sale" and not issues:
        line["unit_price_paisa"] = product["sale_price_paisa"]

    if settlement and settlement not in _CREDIT and not issues and line["unit_price_paisa"] is not None:
        gross = Fraction(quantity) * line["unit_price_paisa"]
        draft["paid_paisa"] = (2 * gross.numerator + gross.denominator) // (2 * gross.denominator)
    return draft
