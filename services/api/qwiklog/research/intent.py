"""Bounded, shop-scoped question interpretation shared by every retrieval arm."""

from datetime import date, timedelta
import re
import unicodedata

from .registry import METRICS, paths_for

DAY = timedelta(days=1)
TOP_K = 3
FUZZY_MIN = 0.80  # Fuzzy matches always need confirmation.
ENTITY, UNIT = "§", "¤"

# Spelling equivalences apply to both queries and catalog lookup keys.
_VARIANTS = {
    "dudh": "doodh", "دودھ": "doodh", "چینی": "cheeni", "chini": "cheeni",
    "اسلم": "aslam", "چاول": "chawal", "chaawal": "chawal",
    "آج": "aaj", "اج": "aaj", "aj": "aaj", "کل": "kal", "تک": "tak",
    "ابھی": "abhi", "اب": "ab", "موجودہ": "current", "اس": "is",
    "پچھلے": "pichlay", "گزشتہ": "pichlay", "پچھلی": "pichlay",
    "pichle": "pichlay", "pichhle": "pichlay", "pichley": "pichlay",
    "ہفتے": "hafte", "ہفتہ": "hafte", "haftay": "hafte", "hafta": "hafte",
    "مہینے": "mahine", "mahinay": "mahine", "اختتام": "end",
    "کا": "ka", "کی": "ki", "کے": "ke", "میں": "mein", "main": "mein",
    "پر": "par", "سے": "se", "نے": "ne", "مجھے": "mujhe", "کو": "ko",
    "میرے": "mere", "پاس": "paas", "ہمارے": "hamare",
    "کتنا": "kitna", "کتنی": "kitni", "کتنے": "kitne",
    "بکا": "bika", "بکی": "biki", "بکے": "bike", "بکیں": "bike",
    "bikay": "bike", "bikin": "bike",
    "فروخت": "farokht", "بکری": "bikri",
    "ہوا": "hua", "ہوئی": "hui", "ہوئیں": "huin", "ہوئے": "hue", "huay": "hue",
    "ہے": "hai", "ہیں": "hain", "تھا": "tha", "تھی": "thi", "تھے": "the", "thay": "the",
    "اسٹاک": "stock", "سٹاک": "stock",
    "باقی": "baqi", "baaki": "baqi", "baki": "baqi", "بقایا": "baqaya",
    "ادھار": "udhaar", "udhar": "udhaar", "قرض": "qarz",
    "بیلنس": "balance", "خالص": "net", "نیٹ": "net", "سیلز": "sales",
    "رقم": "raqam", "روپے": "rupay", "روپوں": "rupon",
    "اور": "aur", "اگلی": "agli", "کھیپ": "khep", "ڈیلیوری": "delivery",
    "ڈلیوری": "delivery", "کب": "kab", "آئے": "aaye", "گی": "gi",
}
_TRANS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "’": "'", "ـ": "", "\u200c": " "})


def _tokens(value):
    s = unicodedata.normalize("NFKC", value).casefold().translate(_TRANS)
    s = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c
                for c in s if unicodedata.category(c) != "Mn")
    return re.findall(r"\d{4}-\d{2}-\d{2}|[\w]+(?:'[\w]+)?|[^\w\s]", s)


def _canon(tokens):
    return tuple(_VARIANTS.get(t, t) for t in tokens)


def _similarity(a, b):
    """Normalised Levenshtein similarity for candidate suggestions only."""
    if a == b:
        return 1.0
    length = max(len(a), len(b))
    if min(len(a), len(b)) < 4 or length > 100 or abs(len(a) - len(b)) > 2:
        return 0.0
    if any(ch.isdigit() for ch in a + b):
        return 0.0  # A pack size or date must be exact.
    allowed = min(2, int(length * (1 - FUZZY_MIN) + 1e-8))
    previous = list(range(len(b) + 1))
    for i, char in enumerate(a, 1):
        current = [i]
        for j, other in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (char != other)))
        if min(current) > allowed:
            return 0.0
        previous = current
    return 1 - previous[-1] / length if previous[-1] <= allowed else 0.0


def _rank(tokens, catalog):
    """Retrieve names and aliases across roles without an arm-dependent filter."""
    words = _canon(tokens)
    by_id, rows = {}, {}
    for kind, entries in (("product", catalog.get("products", ())), ("party", catalog.get("parties", ()))):
        for row in entries:
            entity_type = row["role"] if kind == "party" else kind
            key = (entity_type, str(row["id"]))
            rows[key] = row
            surfaces = [("name", row["name"])] + [("alias", a) for a in row.get("aliases", ())]
            for origin, surface in surfaces:
                alias = _canon(_tokens(surface))
                n = len(alias)
                if not n or n > len(words):
                    continue
                for left in range(len(words) - n + 1):
                    mention = words[left:left + n]
                    score = _similarity(" ".join(alias), " ".join(mention))
                    if score < FUZZY_MIN:
                        continue
                    literal = _tokens(surface) == tokens[left:left + n]
                    rank = (score, n, literal, origin == "name", -left)
                    if key in by_id and by_id[key][0] >= rank:
                        continue
                    candidate = {
                        "id": key[1], "name": row["name"], "entity_type": entity_type,
                        "mention": " ".join(tokens[left:left + n]), "matched_surface": surface,
                        "evidence": origin if score == 1.0 else f"fuzzy {origin}",
                        "score": round(score, 6), "unit": row.get("unit"),
                    }
                    by_id[key] = (rank, (left, left + n), candidate)
    ordered = sorted(by_id.values(), key=lambda v: (-v[0][0], -v[0][1], v[2]["entity_type"], v[2]["id"]))
    if not ordered:
        return [], None, [], rows
    best_rank, span, _ = ordered[0]
    matches = [v[2] for v in ordered if v[1] == span and v[0][0] == best_rank[0]]
    cutoff = ordered[min(TOP_K, len(ordered)) - 1][0][:2]
    candidates = [v[2] for v in ordered if v[0][:2] >= cutoff]
    return candidates, span, matches, rows


def _remove(text, match):
    return " ".join((text[:match.start()] + " " + text[match.end():]).split())


def _calendar(text, as_of):
    """Return residual words, inclusive start, exclusive end and scope type."""
    tomorrow = as_of + DAY
    week = as_of - timedelta(days=as_of.weekday())
    month = as_of.replace(day=1)
    periods = [
        (r"all time|since opening|to date|ab tak", None, tomorrow, "cumulative"),
        (r"last week|pichlay hafte", week - timedelta(days=7), week, "interval"),
        (r"this week|is hafte", week, tomorrow, "interval"),
        (r"last month|pichlay mahine", (month - DAY).replace(day=1), month, "interval"),
        (r"this month|is mahine", month, tomorrow, "interval"),
        (r"today|aaj|right now|now|abhi", as_of, tomorrow, "day"),
        (r"yesterday|kal", as_of - DAY, as_of, "day"),
    ]
    iso = r"\d{4}-\d{2}-\d{2}"
    interval = re.search(rf"(?<!\S)from ({iso}) through ({iso})(?!\S)", text)
    if interval:
        start, last = map(date.fromisoformat, interval.groups())
        if last < start or last > as_of:
            raise ValueError
        return _remove(text, interval), start, last + DAY, "interval"
    for value in set(re.findall(rf"(?<!\S)({iso})(?!\S)", text)):
        day = date.fromisoformat(value)
        if day > as_of:
            raise ValueError
        periods.append((re.escape(value), day, day + DAY, "day"))
    found = []
    for phrase, start, end, scope in periods:
        pattern = (rf"(?<!\S)(?:(as of|as at|through|by the end of|at the end of|on|during) )?"
                   rf"(?:{phrase})(?: (tak|ke aakhir tak|ke akhir tak|ke end tak))?(?!\S)")
        for m in re.finditer(pattern, text):
            prefix, suffix = m.groups()
            cumulative = suffix or prefix in {"as of", "as at", "through", "by the end of", "at the end of"}
            found.append((m, None if cumulative else start, end, "cumulative" if cumulative else scope))
    if len(found) > 1:
        raise ValueError
    if found:
        match, start, end, scope = found[0]
        return _remove(text, match), start, end, scope
    return text, None, tomorrow, "unspecified"


# These patterns consume a complete clause. Only the catalog entity and its
# verified base unit may fill slots. Extra filters remain visible and fail closed.
Q = r"kitn[aei]"
AUX = r"(?: hai| hain| tha| thi| the)?"
SOLD = r"(?:bik[aei]|(?:farokht|sell|sold) (?:hua|hui|hue|huin))"
STOCK = r"(?:stock|inventory)"
FORMS = {
    "stock": (
        rf"(?:what (?:is|was) (?:the )?)?(?:current |closing )?{STOCK} (?:of|for) §",
        rf"(?:what (?:is|was) (?:the )?)?§ (?:current |closing )?{STOCK}",
        rf"how (?:much|many)(?: ¤(?: of)?)? § (?:is |are |was |were )?(?:left|in stock|on hand)",
        rf"how (?:much|many)(?: ¤(?: of)?)? § (?:do (?:we|i) have|remain(?:s)?)",
        rf"how much (?:stock of §|§ stock) (?:is|was) (?:left|there|on hand)",
        rf"(?:mere |hamare )?§ (?:wale ¤ )?(?:(?:ka|ki|ke) )?{STOCK} {Q}{AUX}",
        rf"§ (?:ka |ki )?{Q} {STOCK}(?: baqi)?{AUX}",
        rf"{Q} (?:¤ )?§ (?:stock mein |in stock |paas )?(?:baqi|maujood){AUX}",
        rf"§ (?:(?:ke|ka|ki) )?(?:{STOCK} mein )?{Q} (?:¤ )?(?:baqi|maujood|stock mein|in stock){AUX}",
        rf"§ (?:ka |ki )?(?:current )?{STOCK}",
    ),
    "sold_quantity": (
        rf"how (?:many(?: ¤(?: of)?)?|much) § (?:was sold|were sold|did (?:we|i) sell|have we sold|sold)",
        rf"(?:what (?:is|was) (?:the )?)?(?:quantity|¤) (?:of § sold|sold (?:of|for) §)",
        rf"{Q} (?:¤ )?§ {SOLD}{AUX}",
        rf"§ (?:ke |ki |ka )?{Q}(?: ¤)? {SOLD}{AUX}",
    ),
    "net_sales": (
        r"(?:what (?:was|were|is|are) (?:the |our )?)?(?:total )?(?:net sales|sales revenue|sales in (?:pkr|rupees))(?: (?:of|for|from) §)?(?: in (?:pkr|rupees))?",
        r"(?:what (?:was|were|is|are) (?:the )?)?§ (?:net sales|sales revenue)",
        rf"§ (?:ki|ke|ka) (?:net (?:sales|bikri|farokht)|sales revenue) {Q}(?: rupay| rupees)?(?: hui| huin| hue)?{AUX}",
        rf"§ (?:ki|ke|ka) {Q} (?:rupay|rupon) ki (?:bikri|farokht|sales) (?:hui|huin){AUX}",
    ),
    "receivable": (
        r"how much (?:does|did) § (?:still )?owe(?: (?:me|us|the shop))?",
        r"(?:what (?:is|was) (?:the )?)?(?:outstanding |receivable |customer )?balance (?:for|of) §",
        r"(?:what (?:is|was) )?§(?: 's)? (?:outstanding |receivable |credit )?(?:balance|debt)",
        rf"§ (?:ka|ke|ki) {Q} (?:udhaar|qarz|balance)(?: baqi| baqaya)?{AUX}",
        rf"§ (?:ka|ke|ki) (?:outstanding balance|udhaar|qarz|balance)(?: baqi)? {Q}(?: baqi)?{AUX}",
        rf"§ (?:ka|ke|ki) (?:baqaya|baqi) (?:udhaar|balance) {Q}{AUX}",
        rf"§ (?:ka|ke|ki) (?:udhaar|balance)(?: baqi)?{AUX}",
    ),
}

UNIT_WORDS = {
    "bottle": ("bottle", "bottles", "botal", "botalen", "bottlein", "بوتل", "بوتلیں"),
    "packet": ("packet", "packets", "packetain", "پیکٹ"),
    "bag": ("bag", "bags", "bori", "thelay", "تھیلے"),
    "kg": ("kg", "kilogram", "kilograms", "kilo", "کلو"),
    "litre": ("l", "litre", "litres", "liter", "liters", "لیٹر"),
    "piece": ("piece", "pieces", "عدد"),
}
DELIVERY = (
    r"when (?:is|will) (?:the |its )?next delivery(?: (?:due|arrive|coming))?",
    r"when will (?:the |its )?next (?:delivery|shipment) arrive",
    r"(?:iski |us ki )?agli (?:delivery|khep) kab (?:aaye|ae|aayegi|ayegi)(?: gi)?",
    r"(?:what is )?(?:the )?next delivery date",
    r"next delivery kab hai",
)


def analyze(question: str, catalog: dict, as_of: date) -> dict:
    result = dict(status="unsupported", message="Please ask about posted stock, sales or customer balances.",
                  metric=None, entity=None, start=None, end=(as_of + DAY).isoformat(), candidates=[], paths=[])

    def stop(status, message):
        result.update(status=status, message=message)
        return result

    if len(question) > 500 or ENTITY in question or UNIT in question:
        return result
    tokens = _tokens(question.strip().rstrip("?.؟۔!"))
    if not tokens or len(tokens) > 80:
        return result
    tokens = [piece for token in tokens for piece in
              ((token[:-2], "'s") if token.endswith("'s") and len(token) > 2 else (token,))]
    candidates, span, matches, rows = _rank(tokens, catalog)
    result["candidates"] = candidates
    words = list(_canon(tokens))
    if span:
        words[span[0]:span[1]] = [ENTITY]
    text = " ".join(words)
    if re.search(r"\b(?:promise[d]?|waada|wada|وعدہ)\b", text):
        return stop("unsupported", "Promised payment dates are not recorded in the ledger.")
    partial = False
    components = re.split(r" (?:and|aur) ", text)
    if len(components) == 2 and any(re.fullmatch(p, components[1]) for p in DELIVERY):
        text, partial = components[0].rstrip(" ,،"), True
    elif len(components) > 1:
        return stop("unsupported", "Ask for one measure, product or customer, and one period at a time.")
    # Kal can mean yesterday or tomorrow. A past-tense verb disambiguates it.
    if "kal" in text.split() and not re.search(r"\b(?:tha|thi|bik[aei]|sold|hua|hui|hue|huin|was|were|did)\b| the$", text):
        return stop("clarify", "Does kal mean yesterday? Please provide the business date.")
    try:
        text, start, end, scope = _calendar(text, as_of)
    except (ValueError, OverflowError):
        return stop("clarify", "Which single completed business date or period should I use?")
    units = {"units", "unit"}
    for candidate in matches:
        unit = (candidate.get("unit") or "").casefold()
        if unit:
            units.update(UNIT_WORDS.get(unit, (unit, unit + "s")))
    text = " ".join(UNIT if t in units else t for t in text.split())
    metrics = [key for key, patterns in FORMS.items() if any(re.fullmatch(p, text) for p in patterns)]
    if not metrics:
        if re.search(r"\b(?:sale|sales|bikri|farokht)\b", text) and span:
            return stop("clarify", "Please specify units sold or net sales in PKR, the product, and one period.")
        if re.search(r"\b(?:stock|balance|udhaar|sold)\b", text) and not span:
            return stop("clarify", "Which catalog product or customer and business date do you mean?")
        return result
    metric, = metrics
    measure = METRICS[metric]
    result.update(metric=metric, paths=paths_for(metric, candidates), end=end.isoformat())
    if partial and metric != "stock":
        return stop("unsupported", "This combined question supports current stock and a delivery-date request.")
    if measure["period"] == "flow":
        if scope == "unspecified":
            return stop("clarify", "Which business date or period should I use for sales?")
        result["start"] = start.isoformat() if start else None
    elif scope == "interval" or (scope == "unspecified" and re.search(r"\b(?:was|were|did|tha|thi)\b| the$", text)):
        return stop("clarify", "Which closing business date should I use for this balance?")
    role = measure["entity_type"]
    eligible = [c for c in matches if c["entity_type"] == role]
    if span or metric != "net_sales":
        if not eligible:
            return stop("clarify", f"Which catalog {role} do you mean?")
        names = ", ".join(c["name"] for c in eligible)
        if len(eligible) != 1 or eligible[0]["score"] < 1:
            return stop("clarify", f"Which {role} do you mean? Please confirm the full catalog name: {names}.")
        selected = eligible[0]
        result["entity"] = rows[(role, selected["id"])]
    if partial:
        return stop("partial", "The next delivery date is not recorded.")
    return stop("ready", "")
