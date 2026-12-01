"""The guard node: turn the model steps' findings into the draft card, in code.

Code reads no language here beyond the older word checks in words.py. It checks that quotes are in
the words, that digits hold the value, that a record's label was offered, and that the two readings
agree. Whatever fails a check is left blank for the owner.
"""

import re
from decimal import Decimal
from fractions import Fraction

from qwiklog.ai import gateway
from qwiklog.errors import Problem

from . import numbers
from .vocab import _UNITS, base_unit, candidates, normalize
from .words import (PRICE_BASIS, allows_zero_cash, figures, names_cash, quantity_from, states_credit,
                    states_digital_payment, states_discount, states_full_cash, unused_figures)

GENERIC = "Check the model's interpretation against the original words before saving the review."
ROLES = {"sale": "customer", "purchase": "supplier"}
MAX_CHOICES = 8
_QUANTITY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,6})?")


# --- what the words hold ------------------------------------------------------------------------

def quoted(text: str, observed: str | None) -> bool:
    """The phrase is in the words. A model may shorten a quote with "..."; the parts must be in order."""
    if observed is None or not normalize(observed).strip(" .…"):
        return False
    words, position = normalize(text), 0
    for part in re.split(r"\.{3}|…", normalize(observed)):
        found = words.find(part.strip(), position)
        if found < 0:
            return False
        position = found + len(part.strip())
    return True


def spelled(fact) -> bool:
    """Any part of the number was said in words: the model says so, or the quote holds no digits."""
    return fact.written == "words" or not re.search(r"[0-9]", normalize(fact.source))


def kind_of(text: str, reading) -> str | None:
    return reading.kind.value if reading.kind and quoted(text, reading.kind.source) else None


def _stray_unit(text: str, line) -> bool:
    """A number word the entry reading could not place often comes back as the unit ("ek doodh
    painsath mein": unit "painsath", no price). The number reader says whether it is an amount."""
    unit, quantity = line.unit, line.quantity
    return bool(line.unit_price_paisa is None and quantity and quoted(text, quantity.source)
                and quantity_from(quantity.value) == "1" and quoted(text, unit)
                and normalize(unit) != normalize(line.product or "") and base_unit(unit) not in _UNITS.values())


def to_read(text: str, reading) -> list[tuple[tuple, str]]:
    """The phrases for the number reader, each with the field it would answer."""
    wanted = []

    def add(key, fact):
        if fact is not None and spelled(fact) and quoted(text, fact.source):
            wanted.append((key, fact.source))

    for index, line in enumerate(reading.lines):
        add(("quantity", index), line.quantity)
        add(("price", index), line.unit_price_paisa)
        if _stray_unit(text, line):
            wanted.append((("unit", index), line.unit))
    for field, fact in (("discount", reading.discount_paisa), ("paid", reading.paid_paisa)):
        if fact is not None and fact.value != 0:  # zero from "udhaar" is not a number to read
            add((field, None), fact)
    return wanted


# --- the draft ------------------------------------------------------------------------------------

def _paisa_in_range(value) -> bool:
    return 0 <= value <= numbers.MAX_PAISA


def _positive_decimal(value: str) -> bool:
    return bool(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value) and value.strip("0."))


def _heard_amount(value: int | None) -> int | None:
    """An amount from the review, or None when it gave none that could be one."""
    return value if value is not None and _paisa_in_range(value) else None


def _heard_quantity(value: str | None) -> Decimal | None:
    value = quantity_from(value) if value else ""
    return Decimal(value) if _QUANTITY.fullmatch(value) and Decimal(value) else None


def _pkr(paisa: int) -> str:
    return f"PKR {Decimal(paisa) / 100:,.2f}"


def _spoken(words: str, paisa: int | None, heard: int | None, reason: str = "") -> dict:
    """An amount said in words: offered on the card, never filled in."""
    found = {"words": words, "paisa": paisa}
    if heard and heard != paisa:
        found["other_paisa"] = heard
        if reason:
            found["reason"] = reason
    return found


def _resolve(mention, shortlist, label, rows, role, where, noun, issues):
    """The record for a mention, or (None, the records to offer). A label not offered is an error."""
    offered = dict(shortlist)
    chosen = None
    if offered and label not in ("ask", "none"):
        if label not in offered:
            raise Problem(502, "The review model chose a record it was not offered. Your words can be retried.")
        chosen = offered[label]
    records = list(offered.values())
    ask = sum(record["exact"] for record in records) >= 2 or (bool(records) and label == "ask")
    gateway.audit("entry.lookup", tool=noun, candidate_count=len(records),
                  entity_id=chosen["id"] if chosen and not ask else None)
    if ask:
        names = ", ".join(" ".join(record["name"].split())[:80] for record in records[:4])
        issues.append(f"{where}: several records could be “{mention}”. Choose the correct {noun} ({names}).")
        return None, [record["id"] for record in records[:MAX_CHOICES]]
    if chosen is None:
        issues.append(f"Choose the {noun} for “{mention}” or add a new record in this shop's catalogue.")
        return None, []
    if chosen["id"] not in {row["id"] for row in candidates(mention, rows, role=role)}:
        issues.append(f"{where}: you said “{mention}” and the draft has “{' '.join(chosen['name'].split())[:80]}”. "
                      "Check that it is the right one.")
    return chosen, []


def _invoice_total(lines: list[dict], discount: int | None) -> int | None:
    from qwiklog.ledger.review import round_paisa  # the ledger imports this package for unit names

    if not lines or discount is None:
        return None
    if any(line["quantity"] is None or line["unit_price_paisa"] is None for line in lines):
        return None
    total = sum(round_paisa(Fraction(line["quantity"]) * line["unit_price_paisa"]) for line in lines) - discount
    return total if total >= 0 else None


def draft(text: str, catalog: dict, reading, shortlists: dict, readings: dict, check) -> dict:
    """The draft payload. `reading` is the read node's reply, `shortlists` the labelled records it
    was matched against, `readings` the number reader's digits by field, `check` the review's reply."""
    # Models can omit a qualifier even when every extracted field has a source phrase.
    issues = [GENERIC, *(issue for issue in reading.issues if issue.strip())]
    accounted = []  # digit phrases whose figures the draft uses
    offered = []  # spoken phrases the number reader read: filled or offered
    seen = set()  # (field, line, paisa) the draft already holds or offers
    disputed = False  # the review differs from the draft, or heard an amount it lacks
    kind_disputed = False  # the review read the other kind of entry
    unpriced = set()  # lines whose price the review heard and the draft lacks

    def phrase(observed: str | None, where: str) -> str | None:
        if observed is None or not observed.strip():
            return None
        if quoted(text, observed):
            return observed
        issues.append(f"{where}: “{observed}” is not in your words, so it was left blank. Check it.")
        return None

    def number(fact, observed, where, scale, valid, quantity: Decimal | None = None):
        """A value whose quote is in the words and, when the quote has digits, among them."""
        if phrase(fact.source, where) is None:
            return None
        found = figures(fact.source)
        digits = bool(found)
        # "2 doodh 150 each": when this quote holds the only place the quantity's digits were said,
        # they are the quantity and cannot also be the price.
        if quantity in found and found.count(quantity) == figures(text).count(quantity):
            found.remove(quantity)
        if not valid(observed) or (digits and Decimal(observed) not in [n * scale for n in found]):
            issues.append(f"{where}: the number read from “{fact.source}” could not be verified. Enter it.")
            return None
        accounted.append(fact.source)
        return observed

    def differs(where: str, held: str, heard: str, source: str):
        nonlocal disputed
        disputed = True
        issues.append(f"{where}: the draft has {held}, but the check heard {heard}. Check “{source}”.")

    def missed(field: str, index: int | None, paisa: int, words: str = ""):
        """The review heard an amount the draft does not use. It is stated, never filled in."""
        nonlocal disputed
        if (field, index, paisa) in seen:
            return
        seen.add((field, index, paisa))
        disputed = True
        where = {"price": "Price" if index is None else f"Line {index + 1} price", "paid": "Cash paid",
                 "discount": "Discount", "other": "Amount"}[field]
        quote = f" (“{words}”)" if words else ""
        issues.append(f"{where}: the check heard {_pkr(paisa)}{quote}, which the draft does not use. "
                      "Check your words.")
        if field in ("price", "other"):
            unpriced.update(range(len(reading.lines)) if index is None else [index])

    kind = phrase(reading.kind and reading.kind.source, "Transaction type") and reading.kind.value
    if check.kind != "unclear" and check.kind != kind:
        disputed = kind_disputed = True
        held = f"the draft says {kind}, but " if kind else ""
        issues.append(f"Transaction type: {held}the check read this as a {check.kind}. Check it.")
    role = ROLES.get(kind)
    party, party_choices = None, []
    mention = phrase(reading.party, "Customer or supplier")
    if role and mention:
        party, party_choices = _resolve(mention, shortlists["party"], check.party, catalog["parties"], role,
                                        role.title(), role, issues)

    checked = {}
    for line in check.lines:
        checked.setdefault(line.n, line)
    if any(n not in checked for n in range(1, len(reading.lines) + 1)):
        raise Problem(502, "The review model left out an item. Your words can be retried.")
    if any(not 1 <= n <= len(reading.lines) for n in checked):
        issues.append("The check heard an item the draft does not have. Compare the items with your words.")

    lines, priceable = [], []  # priceable: (line index, product) that may take the catalogue price
    used = []  # figures the draft accounts for. Any other figure in the words may be a price.
    for index, line in enumerate(reading.lines):
        n = index + 1
        said = checked[n]
        reason = " ".join(said.reason.split())[:300]
        mention = phrase(line.product, f"Line {n} product")
        product, choices = None, []
        if mention:
            product, choices = _resolve(mention, shortlists["lines"][index], said.product, catalog["products"],
                                        None, f"Line {n} product", "product", issues)

        # Quantity. Spoken: filled only when both readings agree and the review does not differ.
        count = spoken_quantity = None
        heard_count = _heard_quantity(said.quantity)
        fact = line.quantity
        if fact is None:
            if heard_count:
                disputed = True
                issues.append(f"Line {n} quantity: the check heard {heard_count:f}, which the draft does not "
                              "have. Enter it if you said it.")
        elif phrase(fact.source, f"Line {n} quantity"):
            value = quantity_from(fact.value)
            if spelled(fact):
                reread = numbers.quantity(readings.get(("quantity", index)))
                if reread:
                    offered.append(fact.source)
                if (reread and _heard_quantity(value) == Decimal(reread)
                        and heard_count in (None, Decimal(reread))):
                    count = value
                else:
                    spoken_quantity = {"words": fact.source, "value": reread}
                    if heard_count and (not reread or heard_count != Decimal(reread)):
                        spoken_quantity["other"] = f"{heard_count:f}"
                        if reason:
                            spoken_quantity["reason"] = reason
            else:
                count = number(fact, value, f"Line {n} quantity", 1, _positive_decimal)
                if count and heard_count not in (None, Decimal(count)):
                    differs(f"Line {n} quantity", count, f"{heard_count:f}", fact.source)
        single = count is not None and Decimal(count) == 1

        unit = phrase(line.unit, f"Line {n} unit")
        if unit and mention and normalize(unit) == normalize(mention):
            unit = None  # "3 jam": the model gave the product's name as its unit

        # Price. A line or bill total is never used as the price of one of several units.
        price = spoken_price = role_note = None
        fact = line.unit_price_paisa
        stated = fact is not None
        heard = _heard_amount(said.unit_price_paisa) or None
        total = said.basis == "total" and not single
        note = "may be the total for this line, not the price of one unit."
        if fact is not None and phrase(fact.source, f"Line {n} price"):
            basis = single or bool(PRICE_BASIS.search(normalize(fact.source)))
            # Said in words by either model's judgement: offered, never filled.
            in_words = spelled(fact) or said.price_in_words
            if total:
                role_note, disputed = f"“{fact.source}” {note}"[:300], True
                issues.append(f"Line {n} price: “{fact.source}” may be the total for this line. "
                              "Enter the price of one unit.")
            elif in_words and (basis or said.basis == "each"):
                reread = numbers.paisa(readings.get(("price", index)))
                spoken_price = _spoken(fact.source, reread, heard, reason)
                seen.update(("price", index, amount) for amount in (reread, heard))
                if reread:
                    offered.append(fact.source)
            else:
                if not in_words:
                    # For a single unit the stated amount is the unit price either way.
                    counted = Decimal(count) if count and Decimal(count) in figures(line.quantity.source) else None
                    price = number(fact, fact.value, f"Line {n} price", 100, _paisa_in_range, counted)
                if not basis and (price is not None or in_words):
                    price = None
                    issues.append(f"Line {n} price: was “{fact.source}” the price of one unit or the whole bill? "
                                  "Enter the confirmed unit price.")
                elif price is not None and heard not in (None, price):
                    differs(f"Line {n} price", _pkr(price), _pkr(heard), fact.source)
        elif fact is None:
            stray = numbers.paisa(readings.get(("unit", index))) if _stray_unit(text, line) else None
            if stray is not None:  # it was the price, not a unit
                spoken_price, stated = _spoken(unit, stray, heard, reason), True
                offered.append(unit)
                seen.update(("price", index, amount) for amount in (stray, heard))
                unit = None
            elif heard:
                missed("price", index, heard)
                if total:
                    role_note = f"{_pkr(heard)} {note}"
        used += [count, None if price is None else Decimal(price) / 100]

        # No unit said means the product's base unit, shown on the card. Only a different one blocks.
        mismatch = bool(product and unit and base_unit(unit) != base_unit(product["unit"]))
        if mismatch:
            issues.append(f"Line {n}: enter the quantity and unit price in {product['unit']}.")
            count = price = spoken_quantity = spoken_price = role_note = None
        if not mention:
            issues.append(f"Line {n}: which product did you buy or sell? Select it or add it to the catalogue.")
        if product and not stated and not mismatch:
            priceable.append((index, product))
        lines.append({
            **({"quoted_unit": base_unit(unit)} if not product and unit else {}),
            "product_id": product["id"] if product else None,
            "quantity": count,
            "unit_price_paisa": price,
            **({"spoken_price": spoken_price} if spoken_price else {}),
            **({"spoken_quantity": spoken_quantity} if spoken_quantity else {}),
            **({"choices": choices} if choices else {}),
            **({"role_note": role_note} if role_note else {}),
        })

    # Discount. No stated discount is zero. A stated one that fails its check stays blank.
    fact, spoken_discount = reading.discount_paisa, None
    discount = 0 if fact is None else None
    heard = _heard_amount(check.discount_paisa)
    if fact is None:
        if heard:
            discount = None
            missed("discount", None, heard)
    elif phrase(fact.source, "Discount"):
        if fact.value != 0 and (spelled(fact) or check.discount_in_words):
            reread = numbers.paisa(readings.get(("discount", None)))
            spoken_discount = _spoken(fact.source, reread, heard)
            seen.update(("discount", None, amount) for amount in (reread, heard))
            if reread:
                offered.append(fact.source)
        else:
            discount = number(fact, fact.value, "Discount", 100, _paisa_in_range)
            if discount is not None and heard not in (None, discount):
                differs("Discount", _pkr(discount), _pkr(heard), fact.source)
    if discount == 0 and states_discount(text):
        discount = None
        issues.append("Your words mention a discount, but its amount was not read. Enter it, or zero.")

    # Cash. Only a stated amount, or zero backed by credit words. Code works out any total.
    fact, paid, spoken_paid = reading.paid_paisa, None, None
    heard = _heard_amount(check.paid_paisa)
    if states_digital_payment(text) and (fact is None or fact.value == 0 or not names_cash(fact.source)
                                         or states_digital_payment(fact.source)):
        # Only money the words themselves call cash may be recorded beside a digital payment.
        issues.append("Your words mention a digital or bank payment. Only cash can be recorded: "
                      "enter the cash amount, or 0.")
    elif fact is None:
        if heard:
            missed("paid", None, heard)
    elif fact.value == 0:
        if allows_zero_cash(text) and phrase(fact.source, "Cash paid"):
            paid = 0
        if heard and paid == 0:
            differs("Cash paid", _pkr(0), _pkr(heard), fact.source)
        elif heard:
            missed("paid", None, heard)
    elif phrase(fact.source, "Cash paid"):
        if spelled(fact) or check.paid_in_words:
            reread = numbers.paisa(readings.get(("paid", None)))
            if reread:
                spoken_paid = _spoken(fact.source, reread, heard)
                offered.append(fact.source)
                seen.update(("paid", None, amount) for amount in (reread, heard))
            elif heard:  # "paisay de diye": the reader found no amount, the review did
                missed("paid", None, heard)
        else:
            paid = number(fact, fact.value, "Cash paid", 100, _paisa_in_range)
            if paid is not None and heard not in (None, paid):
                differs("Cash paid", _pkr(paid), _pkr(heard), fact.source)

    # Amounts the review lists as missing. Only ones quoted from the words, and not already held.
    held = {("price", index, line.unit_price_paisa.value)
            for index, line in enumerate(reading.lines) if line.unit_price_paisa}
    held |= {(field, None, fact.value) for field, fact in
             (("paid", reading.paid_paisa), ("discount", reading.discount_paisa)) if fact}
    quantities = {normalize(line.quantity.source) for line in reading.lines if line.quantity}
    for item in check.missed:
        paisa = _heard_amount(item.paisa)
        if not paisa or not quoted(text, item.words) or normalize(item.words) in quantities:
            continue
        index = (item.line - 1 if item.field == "price" and item.line and 1 <= item.line <= len(reading.lines)
                 else None)
        known = held | seen
        # A price with no line, or an amount of no stated kind, is known if any field holds it.
        anywhere = item.field == "other" or (item.field == "price" and index is None)
        if (item.field, index, paisa) in known or (anywhere and paisa in {amount for _, _, amount in known}):
            continue
        missed(item.field, index, paisa, item.words)
        if item.field == "discount" and reading.discount_paisa is None:
            discount = None

    used += [Decimal(v) / 100 for v in (paid, discount) if v is not None]
    used += [figure for said_phrase in offered for figure in figures(said_phrase)]
    spare_figure = unused_figures(text, used, [*accounted, *offered])
    # A sale with no stated price takes the catalogue price, and says so on the card.
    for index, product in priceable:
        if kind == "sale" and not kind_disputed and index not in unpriced and not spare_figure:
            lines[index].update(unit_price_paisa=product["sale_price_paisa"], price_source="catalogue")

    filled = {}
    if kind and paid is None and spoken_paid is None:
        if states_credit(text):
            issues.append("Your words say udhaar (credit), but the cash paid was not read. "
                          "Enter 0 if nothing was paid.")
        # A part payment would be a spare figure. No total is worked out from an unconfirmed amount.
        elif states_full_cash(text) and not spare_figure and not disputed:
            paid = _invoice_total(lines, discount)
            if paid is not None:
                filled = {"paid_source": "total"}
    return {
        "kind": kind, "party_id": party["id"] if party else None,
        **({"party_choices": party_choices} if party_choices else {}),
        "lines": lines, "paid_paisa": paid, "discount_paisa": discount,
        "issues": list(dict.fromkeys(issues)), **filled,
        **({"spoken_paid": spoken_paid} if spoken_paid else {}),
        **({"spoken_discount": spoken_discount} if spoken_discount else {}),
    }
