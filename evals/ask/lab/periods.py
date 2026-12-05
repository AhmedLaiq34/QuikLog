"""X5: period phrases inside short questions, the typed period the model must write, and the dates code makes of it.

The model writes a Period (below). Code, never the model, turns it into dates with `resolve`. Scoring compares the
dates code makes from the model's period with the expected dates, so equivalent types ("November" as `between` or
as `last_month`) both count. Today is Thursday 3 December 2026; weeks start on Monday.
"""
import json
from datetime import date, timedelta
from pathlib import Path

TODAY = date(2026, 12, 3)

PERIOD_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["kind", "date", "start", "end", "days"],
    "properties": {
        "kind": {"type": "string", "enum": [
            "now", "today", "yesterday", "day_before_yesterday", "this_week", "last_week", "this_month",
            "last_month", "this_year", "on_date", "between", "last_n_days", "as_of_date", "all_time", "future",
            "unclear"]},
        "date": {"type": ["string", "null"], "description": "YYYY-MM-DD, for on_date and as_of_date"},
        "start": {"type": ["string", "null"], "description": "YYYY-MM-DD, for between"},
        "end": {"type": ["string", "null"], "description": "YYYY-MM-DD inclusive, for between; null means today"},
        "days": {"type": ["integer", "null"], "description": "for last_n_days, counting today"},
    },
}


# V2 (added after the first X5 run): every gpt-oss date error was date arithmetic by the model (a weekday name or
# "15 tareekh"). V2 lets the model name the weekday or the day of the month; code works out the date.
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PERIOD_SCHEMA_V2 = json.loads(json.dumps(PERIOD_SCHEMA))
PERIOD_SCHEMA_V2["properties"]["kind"]["enum"] += ["weekday", "on_day_of_month", "since_day_of_month"]
PERIOD_SCHEMA_V2["properties"]["weekday"] = {"type": ["string", "null"], "enum": WEEKDAYS + [None]}
PERIOD_SCHEMA_V2["properties"]["day"] = {"type": ["integer", "null"], "description": "1 to 31"}
PERIOD_SCHEMA_V2["required"] += ["weekday", "day"]


def resolve(p, today=TODAY):
    """(start, end) inclusive, or None for a balance 'through' a day as ("through", day), or a status string."""
    k = p["kind"]
    monday = today - timedelta(days=today.weekday())
    first = today.replace(day=1)
    if k in ("future", "unclear"):
        return k
    if k == "now":
        return ("through", today)
    if k == "as_of_date":
        return ("through", date.fromisoformat(p["date"]))
    if k == "today":
        return (today, today)
    if k == "yesterday":
        return (today - timedelta(1),) * 2
    if k == "day_before_yesterday":
        return (today - timedelta(2),) * 2
    if k == "this_week":
        return (monday, today)
    if k == "last_week":
        return (monday - timedelta(7), monday - timedelta(1))
    if k == "this_month":
        return (first, today)
    if k == "last_month":
        last = first - timedelta(1)
        return (last.replace(day=1), last)
    if k == "this_year":
        return (today.replace(month=1, day=1), today)
    if k == "on_date":
        d = date.fromisoformat(p["date"])
        return (d, d)
    if k == "between":
        return (date.fromisoformat(p["start"]), date.fromisoformat(p["end"]) if p["end"] else today)
    if k == "last_n_days":
        return (today - timedelta(p["days"] - 1), today)
    if k == "all_time":
        return ("all_time",)
    if k == "weekday":  # the most recent such day before today
        back = (today.weekday() - WEEKDAYS.index(p["weekday"])) % 7 or 7
        return (today - timedelta(back),) * 2
    if k in ("on_day_of_month", "since_day_of_month"):  # this month if the day has come, else last month
        d = today.replace(day=1) - timedelta(1) if p["day"] > today.day else today
        d = d.replace(day=p["day"])
        return (d, d) if k == "on_day_of_month" else (d, today)
    raise ValueError(k)


D = date.fromisoformat
CASES = [  # (question, expected) — expected is (start, end), ("through", day), "future", or a tuple of acceptable
    ("aaj kitni sale hui?", (TODAY, TODAY)),
    ("kal kitna bika?", (D("2026-12-02"),) * 2),
    ("kal kitna bikega?", "future"),
    ("parson kitni sale hui thi?", (D("2026-12-01"),) * 2),
    ("pichlay hafte kitni cheeni biki?", (D("2026-11-23"), D("2026-11-29"))),
    ("is hafte ka kharcha kitna hai?", (D("2026-11-30"), TODAY)),
    ("is mahine ki sale?", (D("2026-12-01"), TODAY)),
    ("pichlay mahine ka munafa?", (D("2026-11-01"), D("2026-11-30"))),
    ("guzishta mahine bijli ka bill kitna tha?", (D("2026-11-01"), D("2026-11-30"))),
    ("15 tareekh se ab tak kitna doodh bika?", (D("2026-11-15"), TODAY)),
    ("1 tareekh se kitni sale hui?", (D("2026-12-01"), TODAY)),
    ("November mein kitna kharcha hua?", (D("2026-11-01"), D("2026-11-30"))),
    ("pichlay 7 din mein kitna bika?", (D("2026-11-27"), TODAY)),
    ("pichlay 10 dino ki sale batao", (D("2026-11-24"), TODAY)),
    ("aaj subah se kitne ka maal bika?", (TODAY, TODAY)),
    ("Aslam ka abhi tak kitna udhar hai?", ("through", TODAY)),
    ("kal tak Aslam ka kitna udhar tha?", ("through", D("2026-12-02"))),
    ("Noor ko ab kitne dene hain?", ("through", TODAY)),
    ("is saal kitna munafa hua?", (D("2026-01-01"), TODAY)),
    ("hafte ke shuru se kitni sale hui?", (D("2026-11-30"), TODAY)),
    ("Monday se ab tak kitna cash aaya?", (D("2026-11-30"), TODAY)),
    ("pichlay Jumay ko kitni sale hui?", (D("2026-11-27"),) * 2),
    ("Itwaar ko kitna bika?", (D("2026-11-29"),) * 2),
    ("25 November ko kitni sale hui?", (D("2026-11-25"),) * 2),
    ("25/11 ko kitna doodh bika?", (D("2026-11-25"),) * 2),
    ("٢٥ نومبر کو کتنی سیل ہوئی؟", (D("2026-11-25"),) * 2),
    ("آج کتنی سیل ہوئی؟", (TODAY, TODAY)),
    ("کل کتنی چینی بکی؟", (D("2026-12-02"),) * 2),
    ("پچھلے ہفتے کتنا خرچہ ہوا؟", (D("2026-11-23"), D("2026-11-29"))),
    ("اس مہینے کا منافع کتنا ہے؟", (D("2026-12-01"), TODAY)),
    ("How much did I sell last week?", (D("2026-11-23"), D("2026-11-29"))),
    ("What were yesterday's sales?", (D("2026-12-02"),) * 2),
    ("sales this month so far", (D("2026-12-01"), TODAY)),
    ("expenses since 20th November", (D("2026-11-20"), TODAY)),
    ("sales between 10 and 20 November", (D("2026-11-10"), D("2026-11-20"))),
    ("10 se 20 November tak kitni sale hui?", (D("2026-11-10"), D("2026-11-20"))),
    ("jab se dukaan khuli hai kitna munafa hua?", ("all_time",)),
    ("agle hafte kitna maal chahiye hoga?", "future"),
    ("pichlay mahine ke aakhri hafte ki sale?", [(D("2026-11-23"), D("2026-11-29")), (D("2026-11-24"), D("2026-11-30")),
                                                 "unclear"]),
    ("kuch din pehle kitna bika tha?", ["unclear"]),
]


def as_json(v):
    if isinstance(v, list):
        return [as_json(x) for x in v]
    if isinstance(v, tuple):
        return [x.isoformat() if isinstance(x, date) else x for x in v]
    return v


if __name__ == "__main__":
    out = Path(__file__).with_name("periods.jsonl")
    with out.open("w", encoding="utf-8") as f:
        for i, (q, exp) in enumerate(CASES, 1):
            f.write(json.dumps({"id": f"P{i:02d}", "text": q, "expected": as_json(exp),
                                "ambiguous": isinstance(exp, list)}, ensure_ascii=False) + "\n")
    print(len(CASES), "period cases")
