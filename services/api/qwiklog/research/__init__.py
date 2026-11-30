"""The research experiment: three prompt arms over the reporting views. Not part of the product."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from time import perf_counter
from zoneinfo import ZoneInfo

from .generation import (INSTRUCTIONS, OUTPUT_TOKENS, PROMPT_CHAR_LIMIT, GenerationError,
                         generate, prompt_for)
from .intent import analyze
from .registry import METRICS
from .sql import Rejected, build_query, execute, validate

ARMS = ("plain", "value", "graph")
LABELS = {"stock": "Stock", "net_sales": "Net sales", "sold_quantity": "Quantity sold", "receivable": "Balance owed"}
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


def _rule_candidate(spec):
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


def prepare(question, catalog, as_of, arm="graph", *, mode="offline"):
    """Generate once without database access; the same decision can be replayed."""
    if arm not in ARMS:
        raise ValueError("Unknown research arm.")
    if mode not in ("offline", "model"):
        raise ValueError("Unknown question generation mode.")
    started = perf_counter()
    today = _business_date(as_of)
    spec = analyze(question, catalog, today)
    prompt = prompt_for(question, today.isoformat(), arm, spec)
    trace = {
        "prompt": prompt, "instructions": INSTRUCTIONS, "model": None,
        "temperature": 0, "max_output_tokens": OUTPUT_TOKENS, "prompt_char_limit": PROMPT_CHAR_LIMIT,
        "usage": None, "generated": None, "failure": None, "error": None,
        "candidates": spec["candidates"], "paths": spec["paths"] if arm == "graph" else [],
    }
    result = {
        "mode": mode, "arm": arm, "as_of": today.isoformat(), "question": question,
        "spec": spec, "trace": trace, "disposition": "error", "message": "",
        "sql": None, "params": {},
    }
    try:
        candidate = generate(prompt, trace) if mode == "model" else _rule_candidate(spec)
        trace["generated"] = candidate
        action = candidate["action"]
        if spec["status"] in ("clarify", "unsupported"):
            result.update(disposition=spec["status"], message=spec["message"])
            if action != spec["status"]:
                trace["validator_override"] = "Question requires " + spec["status"]
        elif action in ("clarify", "unsupported"):
            result.update(disposition=action, message=(
                "Please rephrase the question with the item or customer and reporting period."
                if action == "clarify" else "The generator could not produce a supported query for this question."
            ))
        else:
            sql, params = validate(candidate, spec, catalog)
            if action == "partial" and spec["status"] == "ready":
                raise Rejected("The generator marked a fully specified question incomplete.")
            result.update(
                disposition=spec["status"], message=spec["message"], sql=sql, params=params
            )
            if action == "query" and spec["status"] == "partial":
                trace["validator_override"] = "Disclose the unavailable component."
    except (GenerationError, Rejected) as exc:
        trace["failure"] = "generation" if isinstance(exc, GenerationError) else "validation"
        trace["error"] = str(exc)
        result["message"] = (
            "The question generator is unavailable. " + str(exc)
            if isinstance(exc, GenerationError) else "The proposed query could not be verified against the question."
        )
    trace["disposition"] = result["disposition"]
    trace["latency_ms"] = round((perf_counter() - started) * 1000, 3)
    return result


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


def ask(conn, shop_id, question, catalog, as_of, arm="graph", mode="offline"):
    """One experiment decision and its answer. "offline" is the harness's deterministic check."""
    prepared = prepare(question, catalog, as_of, arm, mode=mode)
    response = run_prepared(conn, shop_id, prepared)
    response.pop("trace")
    return response
