"""What the shopkeeper's words state, checked in code after the model has read them.

These checks only ever make code more careful: when in doubt a figure is left blank for the owner.
"""

from decimal import Decimal, InvalidOperation
import re

from .vocab import _UNITS, normalize

# Quantities the model may return as words. "no" is left out: in English it is not nine.
NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
    "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "half": "0.5",
    "ek": "1", "aik": "1", "do": "2", "teen": "3", "tin": "3", "char": "4", "chaar": "4",
    "panch": "5", "paanch": "5", "chay": "6", "chhe": "6", "cheh": "6", "che": "6", "saat": "7",
    "aath": "8", "nau": "9", "das": "10", "gyarah": "11", "barah": "12", "aadha": "0.5",
    "adha": "0.5", "aadhi": "0.5", "adhi": "0.5", "derh": "1.5", "dedh": "1.5", "dhai": "2.5",
    "dhaai": "2.5",
    "ایک": "1", "دو": "2", "تین": "3", "چار": "4", "پانچ": "5", "چھ": "6", "سات": "7", "آٹھ": "8",
    "نو": "9", "دس": "10", "گیارہ": "11", "بارہ": "12", "آدھا": "0.5", "آدھی": "0.5",
    "ڈیڑھ": "1.5", "ڈھائی": "2.5",
}
# Words that make a figure an amount of money rather than a count of goods.
_AMOUNT_WORDS = frozenset("""
    sau so hazar hazaar lakh pandrah pandra solah satrah atharah unnis bees bis pachees pachis tees
    tis chalees chalis pachas pachaas sattar assi nawway nabbay
    twenty thirty forty fifty sixty seventy eighty ninety hundred thousand
    سو ہزار لاکھ پندرہ بیس پچیس تیس چالیس پچاس ساٹھ ستر نوے
""".split())
_CURRENCY = frozenset("rupay rupaye rupees rupee rupiya rs pkr روپے روپیہ روپیے".split())

_CREDIT = re.compile(r"\b(?:udhaar|udhar|udhaa?r|credit)\b|ادھار")
_NO_CASH = re.compile(r"\b(?:udhaar|udhar|credit|nahi|nahin|not|no|without|zero)\b|ادھار|نہیں")
_CASH = re.compile(r"\b(?:cash|naqad|naqd|nakad|nakd|pais(?:ay|e|a) de d(?:iye|iya|ye)|paid in full)\b"
                   r"|نقد|پیسے دے دی")
_NOT_ALL_CASH = re.compile(r"\b(?:udhaar|udhar|credit|baqi|baaki|baki|nahi|nahin|not|no|without)\b"
                           r"|ادھار|باقی|نہیں")
# Money that does not reach the till. "check" is left out: it usually means "look".
_DIGITAL = re.compile(r"\b(?:easy ?paisa|jazz ?cash|bank|transfer(?:red)?|online|card|cheque|raast|nayapay|sadapay)\b"
                      r"|ایزی ?پیسہ|جاز ?کیش|بینک|کارڈ|آن ?لائن")
_DISCOUNT = re.compile(r"\b(?:discount|riayat|riyayat|kam)\b|رعایت|ڈسکاؤنٹ|(?<!\S)کم(?!\S)")

_UNIT_ALIASES = "|".join(re.escape(alias) for alias in sorted(_UNITS, key=len, reverse=True))
# "150 rupay each", "100 per kilo", "150/kg", "150 rupay kilo": the amount is for one unit. "300/-" is not.
PRICE_BASIS = re.compile(
    r"(?:\b(?:each|apiece|per|fi|har|rate)\b|فی|ہر|/\s*(?=[^\W\d_])"
    rf"|(?:\b(?:rupay|rupaye|rupees|rupee|rs|pkr)\b|روپے)\.?\s+(?:ka |ki )?(?:{_UNIT_ALIASES})(?!\w))",
    re.IGNORECASE)


def states_credit(text: str) -> bool:
    return bool(_CREDIT.search(normalize(text)))


def allows_zero_cash(text: str) -> bool:
    return bool(_NO_CASH.search(normalize(text)))


def states_digital_payment(text: str) -> bool:
    return bool(_DIGITAL.search(normalize(text)))


def names_cash(phrase: str) -> bool:
    """The phrase says cash, once any digital channel in it ("jazz cash") is set aside."""
    return bool(_CASH.search(_DIGITAL.sub(" ", normalize(phrase))))


def states_full_cash(text: str) -> bool:
    words = normalize(text)
    return bool(_CASH.search(words)) and not _NOT_ALL_CASH.search(words) and not _DIGITAL.search(words)


def states_discount(text: str) -> bool:
    return bool(_DISCOUNT.search(normalize(text)))


def quantity_from(value: str) -> str:
    """Digits for a number word or non-Latin digits. Anything else is returned unchanged."""
    spelled = normalize(value)
    return NUMBER_WORDS.get(spelled, spelled)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+|[؀-ۿ]+", text)


def _joined(text: str) -> str:
    """Thousands commas removed, so "1,000" and "1,50,000" are each one figure."""
    return re.sub(r"(?<=[0-9]),(?=(?:[0-9]{2},)*[0-9]{3}(?![0-9]))", "", normalize(text))


def figures(text: str) -> list[Decimal]:
    """Every number written in digits, also when letters are attached ("rs150", "150rs")."""
    return [Decimal(digits) for digits in re.findall(r"[0-9]+(?:\.[0-9]+)?", _joined(text))]


def unused_figures(text: str, used, quoted=()) -> bool:
    """True when the words may hold a figure the draft does not account for.

    Digits are matched by value against `used`. Spelled amounts and currency words cannot be
    valued, so they count as accounted only inside a phrase in `quoted` that was accepted.
    """
    words = _joined(text)
    left = figures(words)
    for value in used:
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError):
            continue
        if number in left:
            left.remove(number)
    for phrase in quoted:
        words = words.replace(normalize(phrase), " ", 1)
    return bool(left) or any(word in _AMOUNT_WORDS or word in _CURRENCY for word in _tokens(words))
