"""Score entry and question interpretation against hand-written cases (build plan, Track E).

    python -m evals.run --suite entry                  # re-score the saved replies, no model call
    python -m evals.run --suite entry --live           # call Groq, save every reply, then score

A live run goes through the real API, so each call is in the audit store. It needs the database,
a Groq key and the settings from .env, spends quota and is never run by tests or CI. Its calls count
against the research and evaluation allowance, not a shop's. It waits out short quota refusals and
stops on a long one. Replies are saved to evals/replies/<suite>-<split>.jsonl and committed.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import sqlite3
from statistics import median
import time

ROOT = Path(__file__).resolve().parent
GENERIC = "Check the model's interpretation"


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def catalog(name):
    return json.loads((ROOT / "catalog" / f"{name}.json").read_text(encoding="utf-8"))


NUMBER_READINGS = ROOT / "replies" / "number-reader.json"  # phrase -> paisa, from live runs


def number_readings():
    return json.loads(NUMBER_READINGS.read_text(encoding="utf-8")) if NUMBER_READINGS.exists() else {}


def save_number_readings(draft):
    """Keep the number reader's answers from a live draft, so replays need no model call."""
    found = [draft.get("spoken_paid"), draft.get("spoken_discount"),
             *(line.get("spoken_price") for line in draft.get("lines", []))]
    readings = number_readings()
    readings.update({item["words"]: item["paisa"] for item in found if item})
    NUMBER_READINGS.write_text(json.dumps(readings, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                               encoding="utf-8")


def replies_path(suite, split):
    return ROOT / "replies" / f"{suite}-{split}.jsonl"


# --- live recording ---------------------------------------------------------------------------

def evaluation_shop(snapshot):
    """A new shop holding the snapshot's catalogue, so nothing touches a real shop's books."""
    import psycopg

    from qwiklog.platform import manage

    with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"]) as conn:
        shop, token = manage.create_shop(conn, f"Evaluation {snapshot['id']}")
        for row in snapshot["products"]:
            conn.execute("INSERT INTO products (shop_id, name, unit, sale_price_paisa, aliases)"
                         " VALUES (%s, %s, %s, %s, %s)",
                         (shop, row["name"], row["unit"], row["sale_price_paisa"], row["aliases"]))
        for row in snapshot["parties"]:
            conn.execute("INSERT INTO parties (shop_id, name, role, aliases) VALUES (%s, %s, %s, %s)",
                         (shop, row["name"], row["role"], row["aliases"]))
    return shop, token


def last_call(shop):
    """The gateway's own metadata for this shop's newest model call."""
    # The entry or question reading, not the number reader's call that may follow it.
    query = ("SELECT fields FROM events WHERE event=? AND shop_id=? AND fields NOT LIKE '%\"numbers\"%'"
             " ORDER BY sequence DESC LIMIT 1")
    with sqlite3.connect(os.getenv("QWIKLOG_GATEWAY_DB", ".local/groq-gateway.sqlite3")) as db:
        row = db.execute(query, ("model.result", str(shop))).fetchone()
        asked = db.execute(query, ("model.request", str(shop))).fetchone()
    fields = json.loads(row[0]) if row else {}
    fields["reserved_tokens"] = json.loads(asked[0])["reserved_tokens"] if asked else None
    return fields


def record(suite, cases, path):
    import psycopg
    from fastapi.testclient import TestClient
    from psycopg.rows import dict_row

    from qwiklog.main import app

    # The same quota store as the product, so the account's limits are counted once.
    os.environ["QWIKLOG_BUDGET"] = "research"
    done = {item["id"] for item in load(path)} if path.exists() else set()
    shops, refusals = {}, 0
    path.parent.mkdir(exist_ok=True)
    with TestClient(app) as client, path.open("a", encoding="utf-8") as out:
        for case in cases:
            if case["id"] in done:
                continue
            if case["catalog"] not in shops:
                shops[case["catalog"]] = evaluation_shop(catalog(case["catalog"]))
            shop, token = shops[case["catalog"]]
            url, body = (("/api/drafts", {"text": case["text"]}) if suite == "entry"
                         else ("/api/ask", {"question": case["text"]}))
            while True:
                response = client.post(url, json=body, headers={"Authorization": f"Bearer {token}"})
                if response.status_code != 429:
                    break
                wait = int(response.headers.get("Retry-After", "60"))
                if wait > 300:
                    raise SystemExit(f"Stopped at {case['id']}: {response.json()['detail']} Saved replies are kept.")
                refusals += 1
                time.sleep(wait + 1)
            with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
                row = conn.execute("SELECT model, prompt_hash, schema_hash, raw_output, status, error, created_at"
                                   " FROM interpretations WHERE shop_id = %s ORDER BY created_at DESC LIMIT 1",
                                   (shop,)).fetchone()
            call = last_call(shop)
            item = {"id": case["id"], "as_of": row["created_at"].date().isoformat(), "http": response.status_code,
                    "model": row["model"], "prompt_hash": row["prompt_hash"], "schema_hash": row["schema_hash"],
                    "raw": row["raw_output"], "error": row["error"]}
            item.update({key: call.get(key) for key in (
                "reserved_tokens", "tokens", "prompt_tokens", "completion_tokens", "finish_reason", "latency_ms",
                "limit_tokens", "remaining_tokens", "limit_requests", "remaining_requests")})
            if not item["finish_reason"]:  # the model never replied: leave it to be run again
                print(case["id"], response.status_code, "not saved:", row["error"], flush=True)
                continue
            if suite == "entry" and response.status_code == 201:
                save_number_readings(response.json()["payload"])
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
            out.flush()
            print(case["id"], response.status_code, item["tokens"], "tokens", flush=True)
    print(f"Quota refusals waited out: {refusals}")


# --- scoring ----------------------------------------------------------------------------------

def replay(raw, function):
    """Run product code with the model replaced by one saved reply, and the number reader by its
    saved answers. A phrase the reader never answered stops the replay: record it with --live."""
    from qwiklog.ai import gateway
    from qwiklog.capture import numbers

    readings = number_readings()

    def read(phrases):
        missing = [phrase for phrase in phrases if phrase not in readings]
        if missing:
            raise SystemExit(f"No saved number reading for {missing}. Run the entry suite with --live.")
        return [readings[phrase] for phrase in phrases]

    def saved(*_args, **_kwargs):
        try:
            reply = json.loads(raw)
        except (TypeError, ValueError):
            reply = None
        if not isinstance(reply, dict):
            from qwiklog.errors import Problem
            raise Problem(502, "The saved reply is not a JSON object.")
        return reply

    original, gateway.structured = gateway.structured, saved
    reader, numbers.read = numbers.read, read
    try:
        return function()
    finally:
        gateway.structured = original
        numbers.read = reader


def number(value, scale=1):
    return None if value is None else Decimal(str(value)) / scale


def suggested(value, spoken):
    """A blank amount said in words is scored as the number reader's suggestion: one tap fills it."""
    return spoken["paisa"] if value is None and spoken else value


def entry_fields(case, item):
    """(field, expected, actual) triples, and whether the draft carried a specific warning.
    A suggested amount counts as warned, because the card asks the owner to confirm it."""
    from qwiklog import capture

    snapshot = catalog(case["catalog"])
    draft = replay(item["raw"], lambda: capture.extract(case["text"], snapshot))
    names = {row["id"]: row["name"] for row in [*snapshot["products"], *snapshot["parties"]]}
    expected = case["expected"]
    triples = [
        ("kind", expected["kind"], draft["kind"]),
        ("party", expected["party"], names.get(draft["party_id"])),
        ("paid", number(expected["paid"]), number(suggested(draft["paid_paisa"], draft.get("spoken_paid")), 100)),
        ("discount", number(expected["discount"]),
         number(suggested(draft["discount_paisa"], draft.get("spoken_discount")), 100)),
        ("line count", len(expected["lines"]), len(draft["lines"])),
    ]
    for n, want in enumerate(expected["lines"]):
        got = draft["lines"][n] if n < len(draft["lines"]) else {}
        triples += [
            (f"line {n + 1} product", want["product"], names.get(got.get("product_id"))),
            (f"line {n + 1} quantity", number(want["quantity"]), number(got.get("quantity"))),
            (f"line {n + 1} price", number(want["price"]),
             number(suggested(got.get("unit_price_paisa"), got.get("spoken_price")), 100)),
        ]
    warned = (any(not issue.startswith(GENERIC) for issue in draft["issues"])
              or any(key in draft for key in ("spoken_paid", "spoken_discount"))
              or any("spoken_price" in line for line in draft["lines"]))
    return triples, warned


def window(period, flow, as_of):
    """The start and end the product should compute for a named period."""
    tomorrow, month = as_of + timedelta(days=1), as_of.replace(day=1)
    start, end = {
        "now": (None, tomorrow), "today": (as_of, tomorrow), "yesterday": (as_of - timedelta(days=1), as_of),
        "this_week": (as_of - timedelta(days=as_of.weekday()), tomorrow), "this_month": (month, tomorrow),
        "last_month": ((month - timedelta(days=1)).replace(day=1), month),
    }[period]
    return (start.isoformat() if flow and start else None), end.isoformat()


def ask_fields(case, item):
    from qwiklog.ask import questions
    from qwiklog.reporting.registry import METRICS

    as_of = date.fromisoformat(item["as_of"])
    prepared = replay(item["raw"], lambda: questions.prepare_product(
        case["text"], catalog(case["catalog"]), as_of))
    expected, spec = case["expected"], prepared["spec"]
    triples = [("status", expected["status"], prepared["disposition"])]
    if expected["status"] == "ready":
        start, end = window(expected["period"], METRICS[expected["metric"]]["period"] == "flow", as_of)
        entity = spec.get("entity")
        triples += [("metric", expected["metric"], spec.get("metric")),
                    ("entity", expected["entity"], entity["name"] if entity else None),
                    ("start", start, spec.get("start")), ("end", end, spec.get("end"))]
    return triples, prepared["disposition"] != "ready"


def score(suite, cases, replies):
    from qwiklog.errors import Problem

    scorer = entry_fields if suite == "entry" else ask_fields
    by_id = {item["id"]: item for item in replies}
    results = []
    for case in cases:
        item = by_id.get(case["id"])
        if item is None:
            continue
        try:
            triples, warned = scorer(case, item)
        except Problem as exc:
            results.append({"id": case["id"], "valid": False, "exact": False, "fields": 0, "right": 0,
                            "wrong_values": 0, "unwarned": 0, "misses": [str(exc)]})
            continue
        misses = [f"{name}: expected {want}, got {got}" for name, want, got in triples if want != got]
        wrong = sum(1 for _, want, got in triples if want != got and got is not None)
        results.append({"id": case["id"], "valid": True, "exact": not misses, "fields": len(triples),
                        "right": len(triples) - len(misses), "wrong_values": wrong,
                        "unwarned": 0 if warned else wrong, "misses": misses})
    return results


def report(suite, cases, replies, *, verbose):
    results = score(suite, cases, replies)
    calls = [item for item in replies if item.get("tokens")]
    latencies = sorted(item["latency_ms"] for item in calls if item.get("latency_ms") is not None)
    total = Counter()
    for result in results:
        total.update({key: result[key] for key in ("valid", "exact", "fields", "right", "wrong_values", "unwarned")})
    summary = {
        "suite": suite, "cases": len(cases), "scored": len(results), "schema_valid": total["valid"],
        "exact": total["exact"], "fields_right": total["right"], "fields": total["fields"],
        "wrong_values": total["wrong_values"], "wrong_values_without_warning": total["unwarned"],
        "calls": len(calls), "tokens": sum(item["tokens"] for item in calls),
        "tokens_per_call": round(sum(item["tokens"] for item in calls) / len(calls)) if calls else None,
        "median_latency_ms": median(latencies) if latencies else None,
        "p95_latency_ms": latencies[int(0.95 * (len(latencies) - 1))] if latencies else None,
        "truncated": sum(item.get("finish_reason") == "length" for item in replies),
        "models": sorted({item["model"] for item in replies if item.get("model")}),
    }
    print(json.dumps(summary, indent=2))
    if verbose:
        texts = {case["id"]: case["text"] for case in cases}
        for result in results:
            if result["misses"]:
                print(f"\n{result['id']}  {texts[result['id']]}")
                for miss in result["misses"]:
                    print("   ", miss)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--suite", choices=("entry", "ask"), required=True)
    parser.add_argument("--split", default="dev")
    parser.add_argument("--live", action="store_true", help="call Groq for cases without a saved reply")
    parser.add_argument("--replies", type=Path, help="reply file to record to and score")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    cases = load(ROOT / args.suite / f"{args.split}.jsonl")
    path = args.replies or replies_path(args.suite, args.split)
    if args.live:
        record(args.suite, cases, path)
    if not path.exists():
        parser.error(f"No saved replies at {path}. Run once with --live.")
    report(args.suite, cases, load(path), verbose=not args.quiet)


if __name__ == "__main__":
    main()
