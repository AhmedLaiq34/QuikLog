"""Development-only questions and scoring specifications. Never imported by the API."""
from dataclasses import dataclass
from datetime import date

VERSION = "dev-pilot-1"
AS_OF = date(2026, 11, 27)
SHOP_ID = "10000000-0000-4000-8000-000000000001"
FORMS = ("en", "ru", "ur", "mix")  # English, Roman Urdu, Urdu script, code-mixed
ARMS = ("plain", "value", "graph")


@dataclass(frozen=True)
class Family:
    id: str
    status: str
    metric: str
    entity: str | None
    start: str | None
    end: str | None
    forms: tuple[str, str, str, str]
    options: tuple[str, ...] = ()


FAMILIES = (
    Family("s1", "answered", "stock", "milk", None, "2026-11-28", (
        "How many bottles of milk are in stock now?",
        "Abhi doodh ki kitni bottlein stock mein hain?",
        "ابھی دودھ کی کتنی بوتلیں اسٹاک میں ہیں؟",
        "Abhi milk ka stock kitna hai?",
    )),
    Family("s2", "answered", "stock", "tea95", None, "2026-11-27", (
        "How many packets of 95 g tea were in stock at the end of yesterday?",
        "Kal ke aakhir tak 95 gram chai ke kitne packet stock mein thay?",
        "کل کے اختتام تک ۹۵ گرام چائے کے کتنے پیکٹ اسٹاک میں تھے؟",
        "Kal ke end tak 95 g tea ka stock kitna tha?",
    )),
    Family("s3", "answered", "stock", "rice", None, "2026-11-28", (
        "How many bags of rice are in stock now?",
        "Abhi chawal ke kitne thelay stock mein hain?",
        "ابھی چاول کے کتنے تھیلے اسٹاک میں ہیں؟",
        "Abhi rice ke kitne bags stock mein hain?",
    )),
    Family("v1", "answered", "quantity", "milk", "2026-11-27", "2026-11-28", (
        "How many bottles of milk did we sell today?",
        "Aaj doodh ki kitni bottlein bikin?",
        "آج دودھ کی کتنی بوتلیں بکیں؟",
        "Aaj milk ki kitni bottles sold hui?",
    )),
    Family("v2", "answered", "net", "tea95", "2026-11-16", "2026-11-23", (
        "What were the net sales of 95 g tea last week in rupees?",
        "Pichlay haftay 95 gram chai ki net farokht kitne rupay thi?",
        "پچھلے ہفتے ۹۵ گرام چائے کی خالص فروخت کتنے روپے تھی؟",
        "Last week 95 g tea ki net sales kitne rupees thi?",
    )),
    Family("v3", "answered", "quantity", "rice", "2026-11-26", "2026-11-27", (
        "How many bags of rice did we sell yesterday?",
        "Kal chawal ke kitne thelay bikay?",
        "کل چاول کے کتنے تھیلے بکے؟",
        "Kal rice ke kitne bags sold huay?",
    )),
    Family("b1", "answered", "balance", "khan", None, "2026-11-28", (
        "How much does Aslam Khan owe us now?",
        "Abhi Aslam Khan ka kitna udhaar baqi hai?",
        "ابھی اسلم خان کا کتنا ادھار باقی ہے؟",
        "Aslam Khan ka outstanding balance abhi kitna hai?",
    )),
    Family("b2", "answered", "balance", "sana", None, "2026-11-27", (
        "How much did Sana owe us at the end of yesterday?",
        "Kal ke aakhir tak Sana ka kitna udhaar baqi tha?",
        "کل کے اختتام تک ثنا کا کتنا ادھار باقی تھا؟",
        "Kal ke end tak Sana ka outstanding balance kitna tha?",
    )),
    Family("a1", "clarify", "stock", None, None, None, (
        "How much red tea is in stock?",
        "Laal chai ka stock kitna hai?",
        "لال چائے کا اسٹاک کتنا ہے؟",
        "Laal chai ke kitne packets in stock hain?",
    ), ("Red Tea 95 g", "Red Tea 190 g")),
    Family("a2", "clarify", "balance", None, None, None, (
        "How much does Aslam owe us?",
        "Aslam ka kitna udhaar baqi hai?",
        "اسلم کا کتنا ادھار باقی ہے؟",
        "Aslam ka outstanding balance kitna hai?",
    ), ("Aslam Khan", "Aslam Baig")),
    Family("p1", "partial", "stock", "milk", None, "2026-11-28", (
        "How many bottles of milk are in stock now, and when is the next delivery?",
        "Abhi doodh ki kitni bottlein stock mein hain aur agli delivery kab aayegi?",
        "ابھی دودھ کی کتنی بوتلیں اسٹاک میں ہیں اور اگلی ڈیلیوری کب آئے گی؟",
        "Abhi milk ka stock kitna hai aur next delivery kab hai?",
    )),
    Family("u1", "unsupported", "promise", None, None, None, (
        "When did Sana promise to pay us?",
        "Sana ne kis din paise dene ka wada kiya tha?",
        "ثنا نے کس دن پیسے دینے کا وعدہ کیا تھا؟",
        "Sana ne kis date ka payment promise kiya tha?",
    )),
)
