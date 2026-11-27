"""Run the development split with one generation per form/arm, replayed twice."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import json
import math
import os
from pathlib import Path
import re
from statistics import median
from time import perf_counter

from .fixtures import CATALOG, Fixture, GOLD_FIELDS, SNAPSHOTS
from .manifest import ARMS, AS_OF, FAMILIES, FORMS, SHOP_ID, VERSION


def compare(family, gold, prepared, answer):
    """Compare structured and displayed results; retain every disagreement."""
    trace = answer.get("trace", {})
    if trace.get("failure"):
        return [trace["failure"]]
    errors = []
    if answer.get("status") != gold["status"]:
        errors.append("status")
    display = answer.get("answer", "").casefold()
    if family.status in {"partial", "unsupported"}:
        topic = "deliver" if family.status == "partial" else "promis"
        limits = ("unavailable", "not ", "no ", "cannot", "can't", "don't", "doesn't", "unsupported", "isn't")
        if topic not in display or not any(limit in display for limit in limits):
            errors.append("missing_disclosure")
    if family.status == "clarify" and any(option.casefold() not in display for option in gold["options"]):
        errors.append("missing_clarification_options")
    if not family.entity:
        if answer.get("value") is not None or answer.get("evidence"):
            errors.append("unexpected_claim")
        return errors

    relation, _, column = GOLD_FIELDS[family.metric]
    sql = re.sub(r"\s+", "", (prepared.get("sql") or "").lower())
    if f"sum({column})" not in sql or f"from{relation}where" not in sql:
        errors.append("measure_or_source")
    for field in ("entity_id", "unit", "start", "end", "row_count"):
        if answer.get(field) != gold[field]:
            errors.append(field)
    try:
        value_match = Decimal(str(answer.get("value"))) == gold["value"]
    except InvalidOperation:
        value_match = False
    if not value_match:
        errors.append("value")
    if sorted(answer.get("evidence", [])) != gold["evidence"]:
        errors.append("evidence")
    if {r["event_id"]: r["business_date"] for r in answer.get("evidence_details", [])} != gold["dates"]:
        errors.append("evidence_dates")
    if not gold["evidence"] and "no matching posted entries" not in display:
        errors.append("missing_empty_result_explanation")

    amount = (f"PKR {Decimal(gold['value']) / 100:,.2f}" if gold["unit"] == "paisa"
              else f"{gold['value']} {gold['unit']}")
    through = (date.fromisoformat(gold["end"]) - timedelta(days=1)).isoformat()
    for part in (amount, gold["entity_name"], through, gold["start"] or through):
        plural = "s?" if part == amount and gold["unit"] != "paisa" else ""
        if not re.search(r"(?<![\w.])" + re.escape(part.casefold()) + plural + r"(?!\w)", display):
            errors.append("displayed_fact")
            break
    return errors


def counts(records):
    return {
        "attempted": len(records),
        "matched_both": sum(row["matched_both"] for row in records),
        "failed_attempts": sum(any(item["failure"] for item in row["fixtures"]) for row in records),
        "fixture_interpretations": sum(len(row["fixtures"]) for row in records),
        "fixture_errors": dict(Counter(error for row in records for item in row["fixtures"] for error in item["errors"])),
    }


def group_counts(records, field):
    groups = defaultdict(list)
    for record in records:
        groups[record[field]].append(record)
    return {name: counts(rows) for name, rows in groups.items()}


def pricing_from_env():
    inputs = os.getenv("QWIKLOG_QUERY_INPUT_USD_PER_MILLION", "").strip()
    outputs = os.getenv("QWIKLOG_QUERY_OUTPUT_USD_PER_MILLION", "").strip()
    if not inputs and not outputs:
        return None
    try:
        rates = Decimal(inputs), Decimal(outputs)
        if all(rate.is_finite() and rate >= 0 for rate in rates):
            return rates
    except InvalidOperation:
        pass
    raise ValueError("Supply both model rates as finite nonnegative USD amounts per million tokens.")


def estimate_usd(usage, rates):
    if not isinstance(usage, dict) or rates is None:
        return None
    counts = [usage.get(key) for key in ("prompt_tokens", "completion_tokens")]
    if any(type(count) is not int or count < 0 for count in counts):
        return None
    return sum(n * rate for n, rate in zip(counts, rates, strict=True)) / 1_000_000


def run(mode="offline", *, output=None, rates=None, prepare_fn=None, replay_fn=None):
    if prepare_fn is None or replay_fn is None:
        from qwiklog.research import prepare, run_prepared
        prepare_fn = prepare_fn or prepare
        replay_fn = replay_fn or run_prepared
    records = []
    with ExitStack() as stack:
        fixtures = {name: stack.enter_context(closing(Fixture(receipts))) for name, receipts in SNAPSHOTS.items()}
        gold = {(name, f.id): db.gold(f, name) for name, db in fixtures.items() for f in FAMILIES}
        for family in FAMILIES:
            for form, question in zip(FORMS, family.forms, strict=True):
                for arm in ARMS:
                    started = perf_counter()
                    try:
                        prepared = prepare_fn(question, CATALOG, AS_OF, arm, mode=mode)
                    except Exception as exc:
                        prepared = {"trace": {"failure": "prepare_exception", "error": type(exc).__name__}}
                    record = dict(family=family.id, form=form, arm=arm, mode=mode, question=question,
                                  expected_status=family.status, trace=prepared["trace"], sql=prepared.get("sql"),
                                  params=prepared.get("params"), fixtures=[])
                    estimate = estimate_usd(prepared["trace"].get("usage"), rates) if mode == "model" else None
                    record["estimated_cost_usd"] = str(estimate) if estimate is not None else None
                    for name, db in fixtures.items():
                        failure = prepared["trace"].get("failure")
                        actual = {}
                        try:
                            if failure != "prepare_exception":
                                actual = replay_fn(db, SHOP_ID, prepared)
                                failure = actual.get("trace", {}).get("failure") or failure
                            errors = [failure] if failure else compare(family, gold[name, family.id], prepared, actual)
                        except Exception as exc:
                            failure = f"execution_exception/{type(exc).__name__}"
                            errors = [failure]
                        if name == "base":
                            record["first_answer_ms"] = round((perf_counter() - started) * 1000, 3)
                        record["fixtures"].append({
                            "snapshot": name, "errors": errors, "failure": failure,
                            "expected": gold[name, family.id], "answer": {k: v for k, v in actual.items() if k != "trace"},
                        })
                    record["matched_both"] = all(not item["errors"] for item in record["fixtures"])
                    record["elapsed_ms"] = round((perf_counter() - started) * 1000, 3)
                    records.append(record)
                    if output:
                        output.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
                        output.flush()
    summary = {
        "split": "development", "manifest": VERSION, "mode": mode, "as_of": AS_OF.isoformat(),
        "timezone": "Asia/Karachi", "families": len(FAMILIES), "utterances": sum(len(f.forms) for f in FAMILIES),
        "review": "pending independent bilingual and prediction review", **counts(records),
        "by_family": group_counts(records, "family"), "by_arm": group_counts(records, "arm"), "by_form": group_counts(records, "form"),
        "by_expected_status": group_counts(records, "expected_status"),
    }
    summary["pricing_usd_per_million"] = ([str(r) for r in rates] if mode == "model" and rates else None)
    if mode == "model":
        summary["model_telemetry"] = {arm: telemetry([r for r in records if r["arm"] == arm]) for arm in ARMS}
    return summary


def telemetry(rows):
    latencies = sorted(r["first_answer_ms"] for r in rows)
    estimates = [Decimal(r["estimated_cost_usd"]) for r in rows if r["estimated_cost_usd"] is not None]
    usage = [r["trace"]["usage"] for r in rows if isinstance(r["trace"].get("usage"), dict)]
    return {
        "attempted": len(rows), "attempts_with_reported_usage": len(usage),
        "reported_tokens": {key: sum(item[key] for item in usage if isinstance(item.get(key), int))
                            for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                            if any(isinstance(item.get(key), int) for item in usage)},
        "attempts_with_estimated_cost": len(estimates),
        "estimated_cost_usd_for_priced_attempts": str(sum(estimates)) if estimates else None,
        "estimated_usd_per_attempt": str(sum(estimates) / len(rows)) if len(estimates) == len(rows) else None,
        "median_first_answer_ms": median(latencies),
        "p95_first_answer_ms": latencies[math.ceil(0.95 * len(latencies)) - 1],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("offline", "model"), default="offline")
    parser.add_argument("--output", type=Path, help="Create a new JSONL trace file, one line per attempted generation")
    args = parser.parse_args(argv)
    rates = None
    if args.mode == "model":
        from qwiklog.research.generation import GenerationError, model_settings
        try:
            model_settings()
            rates = pricing_from_env()
        except (GenerationError, ValueError) as exc:
            parser.error(str(exc))
    with ExitStack() as stack:
        output = stack.enter_context(args.output.open("x", encoding="utf-8")) if args.output else None
        summary = run(args.mode, output=output, rates=rates)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return int(bool(summary["failed_attempts"] or summary["matched_both"] != summary["attempted"]))


if __name__ == "__main__":
    raise SystemExit(main())
