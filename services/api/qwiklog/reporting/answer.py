"""Turn a verified question into one figure with its dated receipts."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from .registry import METRICS
from .sql import build_query, execute

LABELS = {"stock": "Stock", "net_sales": "Net sales", "sold_quantity": "Quantity sold, less returns", "receivable": "Balance owed"}
PLURALS = {"bottle": "bottles", "packet": "packets", "bag": "bags", "piece": "pieces",
           "carton": "cartons", "box": "boxes", "litre": "litres", "liter": "liters"}


def _business_date(value):
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(ZoneInfo("Asia/Karachi"))
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _candidate(spec):
    if spec["status"] not in ("ready", "partial"):
        return {"action": spec["status"]}
    params = {"end": spec["end"]}
    if spec["start"]:
        params["start"] = spec["start"]
    if spec["entity"]:
        params["entity"] = str(spec["entity"]["id"])
    return {
        "action": "partial" if spec["status"] == "partial" else "query",
        "sql": build_query(spec, "entity" if spec["entity"] else None), "params": params,
    }


def run_prepared(conn, shop_id, prepared):
    """Compute a verified scalar with dated receipts from the same SQL snapshot."""
    spec, disposition = prepared["spec"], prepared["disposition"]
    response = {
        "mode": prepared["mode"], "arm": prepared["arm"], "as_of": prepared["as_of"],
        "status": disposition if disposition in ("clarify", "partial", "unsupported") else "unsupported",
        "answer": prepared["message"], "evidence": [], "evidence_details": [], "value": None,
        "entity_id": None, "unit": None, "start": spec.get("start"), "end": spec.get("end"),
        "trace": prepared["trace"], "row_count": None, "evidence_truncated": False,
    }
    if disposition not in ("ready", "partial"):
        return response
    rows = execute(conn, shop_id, prepared)
    value = Decimal(str(rows[0]["value"]))
    metric = METRICS[spec["metric"]]
    entity = spec["entity"]
    unit = "paisa" if metric["unit"] == "paisa" else entity["unit"]
    if unit == "paisa":
        display = f"PKR {value / 100:,.2f}"
        amount = int(value)
    else:
        amount = format(value, "f")
        if "." in amount:
            amount = amount.rstrip("0").rstrip(".")
        display_unit = unit if value == 1 else PLURALS.get(unit, unit)
        display = f"{amount} {display_unit}"
    through = (date.fromisoformat(spec["end"]) - timedelta(days=1)).isoformat()
    if spec["start"] == through:
        period = f"on {through}"
    elif spec["start"]:
        period = f"from {spec['start']} through {through}"
    else:
        period = f"through {through}"
    answer = f"{LABELS[spec['metric']]} for {entity['name'] if entity else 'the shop'} {period} is {display}."
    refs = [{"event_id": str(row["event_id"]), "business_date": str(row["business_date"])}
            for row in rows if row["event_id"] is not None]
    if not refs:
        answer += " No matching posted entries."
    if disposition == "partial":
        answer += " " + prepared["message"]
    response.update(
        status="partial" if disposition == "partial" else "answered",
        answer=answer, evidence=[ref["event_id"] for ref in refs[:8]],
        evidence_details=refs[:8], evidence_truncated=len(refs) > 8,
        value=amount, unit=unit, entity_id=str(entity["id"]) if entity else None,
        row_count=int(rows[0]["row_count"]),
    )
    return response
