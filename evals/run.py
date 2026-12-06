"""Score entry and question interpretation against hand-written cases (build plan, Track E).

    python -m evals.run --suite entry                  # re-score the saved replies, no model call
    python -m evals.run --suite entry --live           # call Groq, save every reply, then score
    python -m evals.run --suite graph --live           # the 30 entry cases through the whole graph, every step saved
    python -m evals.run --suite graph --split smoke    # the 15 smoke sentences, re-scored
    python -m evals.run --suite periods --replies F    # re-score saved period readings (evals/periods_suite.py)
    python -m evals.run --suite ask --split dev --replies F   # replay saved Ask cases (evals/ask_suite.py)

A live run goes through the real API, so each call is in the audit store. It needs the database,
a Groq key and the settings from .env, spends quota and is never run by tests or CI. Its calls count
against the research and evaluation allowance, not a shop's. It waits out short quota refusals and
stops on a long one. Replies are saved to evals/replies/<suite>-<split>.jsonl and committed.

The entry suite saves only the read step's reply. Re-scoring runs it through the product's code
checks with the other model steps stood in for (see `replay`), so it tests the checks, not the graph.
The graph suite saves what the whole graph did and scores that.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import re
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


def cases_path(suite, split):
    """The old Ask cases are evals/ask/legacy-dev.jsonl (scored by ask_fields until Phase 4 step 22); the new
    Ask sets (evals/ask/dev.jsonl and the rest) have their own scorer (step 15)."""
    if suite == "ask-legacy":
        return ROOT / "ask" / f"legacy-{split}.jsonl"
    return ROOT / suite / f"{split}.jsonl"


# The graph suite's default reply file per split: the newest run of the merged code.
GRAPH_REPLIES = {"smoke": "g1-json-graph.jsonl"}


def graph_cases_path(split):
    """The graph suite runs the entry cases of a split (G1.5) through the whole graph; "smoke" is the
    15 smoke sentences."""
    return ROOT / "graph" / "smoke.jsonl" if split == "smoke" else ROOT / "entry" / f"{split}.jsonl"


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


READING = ("entry", "question")  # not the number reader's or the review's call that may follow


def last_call(shop):
    """The gateway's own metadata for this shop's newest entry or question reading."""
    wanted = " OR ".join(f"""fields LIKE '%"role":"{role}"%'""" for role in READING)
    query = f"SELECT fields FROM events WHERE event=? AND shop_id=? AND ({wanted}) ORDER BY sequence DESC LIMIT 1"
    with sqlite3.connect(os.getenv("QWIKLOG_GATEWAY_DB", ".local/groq-gateway.sqlite3")) as db:
        row = db.execute(query, ("model.result", str(shop))).fetchone()
        asked = db.execute(query, ("model.request", str(shop))).fetchone()
    fields = json.loads(row[0]) if row else {}
    fields["reserved_tokens"] = json.loads(asked[0]).get("reserved_tokens") if asked else None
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
                # At least a minute: a refusal part-way through a draft (the review step) is retried from the
                # read step, so a short wait spends the read again and is refused again at the same step.
                time.sleep(max(wait, 60) + 1)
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


CALL_FIELDS = ("role", "model", "http_status", "status", "finish_reason", "tokens", "prompt_tokens",
               "completion_tokens", "cached_tokens", "reasoning_tokens", "latency_ms")


def _gateway_store():
    from qwiklog.ai import gateway

    return gateway._store()  # makes its tables when the store is new


def _newest_event(shop):
    with _gateway_store() as db:
        row = db.execute("SELECT max(sequence) FROM events WHERE shop_id=?", (str(shop),)).fetchone()
    return row[0] or 0


def calls_since(shop, sequence):
    """Every model call the gateway made for this shop after event `sequence`, in order, with its
    metadata (no words). Each attempt is one call, so a refused reply and its re-ask are two."""
    with _gateway_store() as db:
        rows = db.execute("SELECT fields FROM events WHERE event='model.result' AND shop_id=? AND sequence>?"
                          " ORDER BY sequence", (str(shop), sequence)).fetchall()
    return [{key: fields[key] for key in CALL_FIELDS if key in fields}
            for fields in (json.loads(row[0]) for row in rows)]


def record_graph(cases, snapshot, path):
    """Run each case through the real API and save the draft, every step of the graph and every model
    call. A case that names a catalogue (the entry sets' "catalog") runs in a shop holding that
    catalogue; the smoke sentences, which name none, run in one shop holding `snapshot`."""
    import psycopg
    from fastapi.testclient import TestClient
    from psycopg.rows import dict_row

    from qwiklog.main import app

    os.environ["QWIKLOG_BUDGET"] = "research"
    done = {item["id"] for item in load(path)} if path.exists() else set()
    shops = {}
    path.parent.mkdir(exist_ok=True)
    with TestClient(app) as client, path.open("a", encoding="utf-8") as out:
        for case in cases:
            if case["id"] in done:
                continue
            name = case.get("catalog")
            if name not in shops:
                shops[name] = evaluation_shop(catalog(name) if name else snapshot)
            shop, token = shops[name]
            before = _newest_event(shop)
            for attempt in range(1, 7):
                response = client.post("/api/drafts", json={"text": case["text"]},
                                       headers={"Authorization": f"Bearer {token}"})
                if response.status_code != 429:
                    break
                wait = int(response.headers.get("Retry-After", "60"))
                if wait > 300 or attempt == 6:
                    raise SystemExit(f"Stopped at {case['id']}: {response.json()['detail']} Saved cases are kept. "
                                     "A refusal that repeats may mean the entry's calls do not fit in one minute.")
                print(case["id"], "quota refused, waiting", flush=True)
                # The retried entry reads again from the start, so the whole minute is left to clear.
                time.sleep(max(wait, 60) + 1)
            with psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row) as conn:
                row = conn.execute("SELECT id, error FROM interpretations WHERE shop_id = %s"
                                   " ORDER BY created_at DESC LIMIT 1", (shop,)).fetchone()
                steps = conn.execute(
                    "SELECT node, model, prompt_hash, schema_hash, raw_output, tokens, latency_ms, status, error"
                    " FROM interpretation_steps WHERE shop_id = %s AND interpretation_id = %s ORDER BY step_no",
                    (shop, row["id"])).fetchall()
                records = conn.execute(
                    "SELECT id::text AS id, name FROM products WHERE shop_id = %(shop)s UNION ALL"
                    " SELECT id::text, name FROM parties WHERE shop_id = %(shop)s", {"shop": shop}).fetchall()
            calls = calls_since(shop, before)
            ok = response.status_code == 201
            # A failure is a result when a model replied and its reply failed: it has tokens, Groq refused
            # the reply, or the guard refused it. Otherwise (a key, an outage) the case is left to be run again.
            if not ok and not (steps and (steps[-1]["node"] == "guard" or steps[-1]["tokens"])
                               or any(call.get("http_status") == 400 for call in calls)):
                print(case["id"], response.status_code, "not saved:", row["error"], flush=True)
                continue
            # Every attempt's tokens, a refused reply and its re-ask included (a step keeps only its last).
            item = {"id": case["id"], "text": case["text"], "http": response.status_code, "error": row["error"],
                    "payload": response.json()["payload"] if ok else None,
                    "issues": response.json()["issues"] if ok else None,
                    "records": {record["id"]: record["name"] for record in records},
                    "steps": steps, "calls": calls, "tokens": sum(call.get("tokens") or 0 for call in calls)}
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
            out.flush()
            print(case["id"], response.status_code, item["tokens"], "tokens", flush=True)


# --- scoring ----------------------------------------------------------------------------------

def exact_search(snapshot):
    """Stands in for the database lookup when replaying: only records whose name or alias is one of
    the search words, all marked exact."""
    from qwiklog.capture.vocab import candidates

    def search(requests):
        results = []
        for kind, terms in requests:
            rows, role = (snapshot["products"], None) if kind == "product" else (snapshot["parties"], kind)
            found = {row["id"]: row for term in terms for row in candidates(term, rows, role=role)}
            results.append([{"id": row["id"], "name": row["name"], "unit": row.get("unit"),
                             "sale_price_paisa": row.get("sale_price_paisa"), "exact": True}
                            for row in found.values()][:8])
        return results

    return search


def agree(sent):
    """A review with no objection, derived from what it was sent and nothing else. It takes the
    draft's kind, points at a record only when one alone is offered ("ask" for several, "none" for
    none), and gives no amounts of its own. Used by replays and by the stubbed tests."""
    sent = json.loads(sent)
    records = sent["records_data"]

    def pick(labels):
        return labels[0] if len(labels) == 1 else "ask" if labels else "none"

    return {"kind": sent["draft"]["kind"] or "unclear", "party": pick(records["party"]),
            "lines": [{"n": line["n"], "product": pick(line["labels"]), "quantity": None, "unit_price_rupees": None,
                       "price_in_words": False, "basis": "unclear", "reason": ""} for line in records["lines"]],
            "paid_rupees": None, "paid_in_words": False, "discount_rupees": None, "discount_in_words": False,
            "missed": []}


def with_graph_fields(reply):
    """An entry reply saved before the graph lacks the fields it added. They are filled in without a
    model: no search words (the quoted phrase is still searched), and a number marked "words" only
    when its quote has no digits, which was the rule then. Anything already present is kept."""
    from qwiklog.capture.vocab import normalize

    if not isinstance(reply.get("lines"), list):
        return reply

    def number(fact):
        if not isinstance(fact, dict) or not isinstance(fact.get("source"), str):
            return fact
        return {"written": "digits" if re.search("[0-9]", normalize(fact["source"])) else "words", **fact}

    def facts(item, names):
        return {key: number(value) if key in names else value for key, value in item.items()}

    return {"party_terms": [], **facts(reply, ("paid_paisa", "discount_paisa")),
            "lines": [{"terms": [], **facts(line, ("quantity", "unit_price_paisa"))} if isinstance(line, dict)
                      else line for line in reply["lines"]]}


def replay(raw, function):
    """Run product code on one saved reply of the read step (or of a question), with no model call.

    Test-side stand-ins for what was not saved:
    - the reply gets the graph's new fields (`with_graph_fields`);
    - the number reader answers an amount from its saved answers (a phrase it never answered stops
      the replay: record it with --live) and agrees with the entry reading on a quantity, so these
      replays say nothing about how spelled quantities are read;
    - the review raises no objection (`agree`).
    """
    from qwiklog.ai import gateway
    from qwiklog.capture import numbers
    from qwiklog.capture.words import quantity_from

    readings = number_readings()
    try:
        reply = json.loads(raw)
    except (TypeError, ValueError):
        reply = None
    if isinstance(reply, dict):
        reply = with_graph_fields(reply)
    quantities = {line["quantity"]["source"]: quantity_from(str(line["quantity"]["value"]))
                  for line in (reply or {}).get("lines", []) if isinstance(line, dict) and line.get("quantity")}

    def values(phrases, **_):
        missing = [phrase for phrase in phrases if phrase not in readings and phrase not in quantities]
        if missing:
            raise SystemExit(f"No saved number reading for {missing}. Run the entry suite with --live.")
        return [quantities[phrase] if phrase not in readings
                else None if readings[phrase] is None else str(Decimal(readings[phrase]) / 100)
                for phrase in phrases]

    def saved(*_args, **_kwargs):
        if not isinstance(reply, dict):
            from qwiklog.errors import Problem
            raise Problem(502, "The saved reply is not a JSON object.")
        return reply

    def review(role, instruction, text, *_args, **_kwargs):
        assert role == "review", role
        return agree(text), {}

    original = gateway.structured, gateway.completion, numbers.values
    gateway.structured, gateway.completion, numbers.values = saved, review, values
    try:
        return function()
    finally:
        gateway.structured, gateway.completion, numbers.values = original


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
    draft = replay(item["raw"], lambda: capture.extract(case["text"], snapshot, search=exact_search(snapshot)))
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
        quantity = got.get("quantity") or got.get("spoken_quantity", {}).get("value")
        triples += [
            (f"line {n + 1} product", want["product"], names.get(got.get("product_id"))),
            (f"line {n + 1} quantity", number(want["quantity"]), number(quantity)),
            (f"line {n + 1} price", number(want["price"]),
             number(suggested(got.get("unit_price_paisa"), got.get("spoken_price")), 100)),
        ]
    warned = (any(not issue.startswith(GENERIC) for issue in draft["issues"])
              or any(key in draft for key in ("spoken_paid", "spoken_discount"))
              or any(key in line for line in draft["lines"] for key in ("spoken_price", "spoken_quantity", "choices")))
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


# --- scoring the graph ------------------------------------------------------------------------

# How a warning about one field begins (capture/guard.py). "Line n:" covers a line's unit.
WARNINGS = {"kind": ("Transaction type",), "party": ("Customer", "Supplier"),
            "paid": ("Cash paid", "Your words say udhaar", "Your words mention a digital"),
            "discount": ("Discount", "Your words mention a discount")}


def _reply(item, node):
    """The model's reply at one step, or {} when there is none to read."""
    for step in item["steps"]:
        if step["node"] == node:
            try:
                found = json.loads(step["raw_output"])
            except (TypeError, ValueError):
                break
            return found if isinstance(found, dict) else {}
    return {}


def _decimal(value, scale=1):
    try:
        return None if value is None else Decimal(str(value)) / scale
    except ArithmeticError:
        return str(value)


def _step_values(reply, *, review=False):
    """A step reply's values by field, in the units of the expected drafts."""
    from qwiklog.capture.words import quantity_from

    def value(fact):
        return fact.get("value") if isinstance(fact, dict) else fact

    def quantity(fact):
        return _decimal(quantity_from(str(value(fact)))) if value(fact) is not None else None

    # The read step states money in paisa, the review in rupees.
    def money(record, name):
        if review:
            return _decimal(str(record.get(name + "_rupees")).replace(",", "")
                            if record.get(name + "_rupees") is not None else None)
        return _decimal(value(record.get(name + "_paisa")), 100)

    kind = value(reply.get("kind"))
    found = {"kind": None if kind == "unclear" else kind,
             "paid": money(reply, "paid"), "discount": money(reply, "discount")}
    for position, line in enumerate(reply.get("lines") or [], 1):
        n = line.get("n", position) if review else position
        found[f"line {n} quantity"] = quantity(line.get("quantity"))
        found[f"line {n} price"] = money(line, "unit_price")
    return found


def graph_case(case, item):
    """One smoke case against its expected draft. In "expected", values are in PKR, null must be
    left blank, and a record "ask" must be offered, not chosen."""
    expected, payload = case["expected"], item["payload"]
    # Items saved before G1.5 have no "calls": their steps stand in (one call a model step).
    calls = item.get("calls") or [step for step in item["steps"] if step["model"]]
    result = {"id": case["id"], "calls": len(calls), "tokens": item["tokens"],
              "latency_ms": sum(call.get("latency_ms") or 0 for call in calls),
              # Groq refused the reply (a 400 such as json_validate_failed), or it was refused by our check
              # or was not JSON; on Qwen each is re-asked once (G1).
              "refused": sum(call.get("http_status") == 400 for call in calls),
              "rejected": sum(call.get("http_status") == 200 and call.get("status") == "failed"
                              and call.get("finish_reason") == "stop" for call in calls),
              "wrong_values": [], "unwarned_values": [], "wrong_records": [], "unwarned_records": [],
              "left_blank": [], "offered_right": [], "offered_wrong": [], "read_fixed": [], "read_broke": [],
              "review_right": [], "review_wrong": []}
    if payload is None:
        return {**result, "failed": item["error"], "exact": False}
    names, issues = item["records"], payload["issues"]

    def warned(field):
        if field.startswith("line "):
            _, n, part = field.split()
            return any(issue.startswith((f"Line {n} {part}", f"Line {n}:")) for issue in issues)
        return any(issue.startswith(WARNINGS[field]) for issue in issues)

    def record(field, want, chosen, offered):
        chosen, offered = names.get(chosen), [names.get(choice) for choice in offered or []]
        if chosen is not None and chosen != want:
            note = f"{field}: expected {want}, chose {chosen}"
            result["wrong_records"].append(note)
            if not warned(field):
                result["unwarned_records"].append(note)
        elif chosen is None and want is not None:
            if want == "ask" and offered:
                return
            result["left_blank"].append(f"{field}: expected {want}, offered {offered or 'nothing'}")

    held, final = {}, {}  # expected and final values by field

    def value(field, want, filled, offers):
        offers = [offer for offer in offers if offer is not None]
        held[field] = want
        final[field] = filled if filled is not None else offers[0] if offers else None
        if filled is not None and filled != want:
            note = f"{field}: expected {want}, filled {filled}"
            result["wrong_values"].append(note)
            if not warned(field):
                result["unwarned_values"].append(note)
        for offer in offers:
            result["offered_right" if offer == want else "offered_wrong"].append(
                f"{field}: expected {want}, offered {offer}")
        if filled is None and not offers and want is not None:
            result["left_blank"].append(f"{field}: expected {want}")

    def money(field, want, source, filled_key, spoken_key):
        spoken = source.get(spoken_key) or {}
        value(field, _decimal(want), _decimal(source.get(filled_key), 100),
              [_decimal(spoken.get(key), 100) for key in ("paisa", "other_paisa")])

    value("kind", expected["kind"], payload["kind"], [])
    record("party", expected["party"], payload["party_id"], payload.get("party_choices"))
    money("paid", expected["paid"], payload, "paid_paisa", "spoken_paid")
    money("discount", expected["discount"], payload, "discount_paisa", "spoken_discount")
    want_lines, got_lines = expected["lines"], payload["lines"]
    if len(want_lines) != len(got_lines):
        result["left_blank"].append(f"line count: expected {len(want_lines)}, got {len(got_lines)}")
    for n in range(1, max(len(want_lines), len(got_lines)) + 1):
        want = want_lines[n - 1] if n <= len(want_lines) else {"product": None, "quantity": None, "price": None}
        got = got_lines[n - 1] if n <= len(got_lines) else {}
        record(f"line {n} product", want["product"], got.get("product_id"), got.get("choices"))
        spoken = got.get("spoken_quantity") or {}
        value(f"line {n} quantity", _decimal(want["quantity"]), _decimal(got.get("quantity")),
              [_decimal(spoken.get(key)) for key in ("value", "other")])
        money(f"line {n} price", want["price"], got, "unit_price_paisa", "spoken_price")

    read = _step_values(_reply(item, "read"))
    if read["discount"] is None:
        read["discount"] = Decimal(0)  # no stated discount is zero in the draft
    review = _step_values(_reply(item, "review"), review=True)
    for field, want in held.items():
        before, after = read.get(field), final[field]
        if before != after:
            if after == want:
                result["read_fixed"].append(f"{field}: {before} to {after}")
            elif before == want:
                result["read_broke"].append(f"{field}: {before} to {after}")
        heard = review.get(field)
        if heard is not None and heard != before:
            result["review_right" if heard == want else "review_wrong"].append(
                f"{field}: reading {before}, review {heard}")
    # The merge rules (G1, 3A) compare cases whose kind is right, whose records are right (chosen or, for
    # "ask", offered) and that are exact (nothing wrong and nothing that should be filled left blank).
    record_notes = [note for note in result["wrong_records"] + result["left_blank"]
                    if note.startswith(("party", "line count")) or " product" in note.split(":")[0]]
    result.update(kind_right=final["kind"] == held["kind"], records_right=not record_notes,
                  exact=not (result["wrong_values"] or result["wrong_records"] or result["left_blank"]))
    return result


def usage_by_role(items):
    """Per role (read is "entry") and model: calls, input, output, cached and reasoning tokens, refused
    replies, median latency, and counted tokens (total less cached: what Groq's limits count, if cached
    input is not counted). Items saved before G1.5 have no calls and add nothing."""
    rows = {}
    for item in items:
        for call in item.get("calls") or []:
            row = rows.setdefault((call.get("role"), call.get("model")), {
                "role": call.get("role"), "model": call.get("model"), "calls": 0, "input": 0, "output": 0,
                "cached": 0, "reasoning": 0, "tokens": 0, "refused": 0, "with_cache": 0, "latencies": []})
            row["calls"] += 1
            row["refused"] += call.get("http_status") == 400
            row["with_cache"] += bool(call.get("cached_tokens"))
            for key, field in (("input", "prompt_tokens"), ("output", "completion_tokens"), ("tokens", "tokens"),
                               ("cached", "cached_tokens"), ("reasoning", "reasoning_tokens")):
                row[key] += call.get(field) or 0
            if call.get("latency_ms") is not None:
                row["latencies"].append(call["latency_ms"])
    for row in rows.values():
        latencies = row.pop("latencies")
        row.update(counted=row["tokens"] - row["cached"], median_latency_ms=median(latencies) if latencies else None)
    return sorted(rows.values(), key=lambda row: (str(row["role"]), str(row["model"])))


def report_graph(cases, items, *, verbose):
    by_id = {item["id"]: item for item in items}
    results = [graph_case(case, by_id[case["id"]]) for case in cases if case["id"] in by_id]
    lists = [key for key, value in (results[0].items() if results else ()) if isinstance(value, list)]
    latencies = [result["latency_ms"] for result in results if "failed" not in result]
    summary = {
        "suite": "graph", "cases": len(cases), "scored": len(results), "not_run": len(cases) - len(results),
        "failed": sum("failed" in result for result in results),
        **{key: sum(bool(result.get(key)) for result in results) for key in ("exact", "kind_right", "records_right")},
        **{key: sum(len(result[key]) for result in results) for key in lists},
        **{key: sum(result[key] for result in results) for key in ("calls", "tokens", "refused", "rejected")},
        "tokens_per_entry": round(sum(result["tokens"] for result in results) / len(results)) if results else None,
        "median_latency_ms": median(latencies) if latencies else None,
        "by_role": usage_by_role([by_id[result["id"]] for result in results]),
    }
    summary["counted_tokens"] = summary["tokens"] - sum(row["cached"] for row in summary["by_role"])
    print(json.dumps(summary, indent=2))
    if verbose:
        texts = {case["id"]: case["text"] for case in cases}
        for result in results:
            print(f"\n{result['id']}  {texts[result['id']]}  [{result['calls']} calls, {result['tokens']} tokens, "
                  f"{result['latency_ms']} ms" + (", exact" if result["exact"] else "")
                  + "".join(f", {result[key]} {key}" for key in ("refused", "rejected") if result[key]) + "]")
            if "failed" in result:
                print("    FAILED:", result["failed"])
            for key in lists:
                for note in result[key]:
                    print(f"    {key}: {note}")
    return summary, results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--suite", choices=("entry", "ask", "ask-legacy", "graph", "periods"), required=True)
    parser.add_argument("--split", default="dev")
    parser.add_argument("--live", action="store_true", help="call Groq for cases without a saved reply")
    parser.add_argument("--replies", type=Path, help="reply file to record to and score")
    parser.add_argument("--variant", choices=("plain", "calendar"), default="plain",
                        help="periods suite: the instruction with or without a 35-day calendar")
    parser.add_argument("--ask-step-model", help="ask suite, live: the agent's model (else the role default)")
    parser.add_argument("--ask-reply-model", help="ask suite, live: the reply's model")
    parser.add_argument("--ids", help="ask and graph suites: only these comma-separated case ids")
    parser.add_argument("--repeat", type=int, default=1, help="ask suite, live: runs of each case")
    parser.add_argument("--words", action="store_true", help="ask suite: write the replies for the words check")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    if args.suite == "ask":
        from evals import ask_suite

        path = args.replies or ROOT / "replies" / f"ask-{args.split}.jsonl"
        if not args.live and not path.exists():
            parser.error(f"No saved Ask cases at {path}. Run once with --live.")
        return ask_suite.run(args.split, path, live=args.live, ids=args.ids.split(",") if args.ids else None,
                             repeat=args.repeat, show_words=args.words, verbose=not args.quiet,
                             step_model=args.ask_step_model, reply_model=args.ask_reply_model)
    if args.suite == "periods":
        from evals import periods_suite

        cases = load(ROOT / "ask" / "periods.jsonl")
        path = args.replies or ROOT / "replies" / f"periods-{args.variant}.jsonl"
        if args.live:
            periods_suite.record(cases, path, args.variant)
        if not path.exists():
            parser.error(f"No saved period readings at {path}. Run once with --live.")
        periods_suite.report(cases, load(path), verbose=not args.quiet)
        return
    if args.suite == "graph":
        cases = load(graph_cases_path(args.split))
        if args.ids:
            cases = [case for case in cases if case["id"] in args.ids.split(",")]
        path = args.replies or ROOT / "replies" / GRAPH_REPLIES.get(args.split, f"graph-{args.split}.jsonl")
        if args.live:
            record_graph(cases, json.loads((ROOT / "graph" / "catalog.json").read_text(encoding="utf-8")), path)
        if not path.exists():
            parser.error(f"No saved cases at {path}. Run once with --live.")
        report_graph(cases, load(path), verbose=not args.quiet)
        return
    cases = load(cases_path(args.suite, args.split))
    path = args.replies or replies_path(args.suite, args.split)
    if args.live:
        record(args.suite, cases, path)
    if not path.exists():
        parser.error(f"No saved replies at {path}. Run once with --live.")
    report(args.suite, cases, load(path), verbose=not args.quiet)


if __name__ == "__main__":
    main()
