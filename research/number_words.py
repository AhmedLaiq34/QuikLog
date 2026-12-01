"""Number-word experiment (research report, experiment 1 and 3). Research only, not product code.

Two independent readings of the same sentences, as the proposed two-call pipeline would make:
  A  extraction: the price (or quantity) field, null when not said
  B  count: every number the sentence expresses, without seeing A
The answer key below is for scoring only. It never feeds the product.

    set -a; . ./.env; set +a
    PYTHONPATH=services/api QWIKLOG_BUDGET=research .venv/bin/python -m research.number_words --live
    PYTHONPATH=services/api .venv/bin/python -m research.number_words      # re-score saved replies
"""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import random
import time

OUT = Path(__file__).resolve().parent / "results" / "number-words-2026-12-01.jsonl"
BATCH = 10

ROMAN = """ek do teen chaar paanch chhe saat aath nau das gyaarah baarah terah chaudah pandrah solah satrah
athaarah unees bees ikkees baaees teyees chaubees pachchees chhabbees sattaees atthaees untees tees
ikattees battees taintees chauntees paintees chhattees saintees adtees untaalees chaalees iktaalees
bayaalees taintaalees chawaalees paintaalees chhiyaalees saintaalees adtaalees unchaas pachaas ikyaavan
baavan tirpan chauvan pachpan chhappan sattaavan atthaavan unsath saath iksath baasath tirsath chausath
painsath chhiyaasath sarsath adsath unhattar sattar ikhattar bahattar tihattar chauhattar pachhattar
chhihattar satattar athhattar unaasi assi ikyaasi bayaasi tiraasi chauraasi pachaasi chhiyaasi sattaasi
atthaasi navaasi nabbe ikyaanave baanave tiraanave chauraanave pachaanave chhiyaanave sattaanave
atthaanave ninyaanave""".split()
assert len(ROMAN) == 99

URDU = {11: "گیارہ", 12: "بارہ", 13: "تیرہ", 14: "چودہ", 15: "پندرہ", 16: "سولہ", 17: "سترہ", 18: "اٹھارہ",
        19: "انیس", 20: "بیس", 21: "اکیس", 22: "بائیس", 25: "پچیس", 26: "چھبیس", 27: "ستائیس",
        28: "اٹھائیس", 29: "انتیس", 30: "تیس", 35: "پینتیس", 40: "چالیس", 45: "پینتالیس", 49: "انچاس",
        50: "پچاس", 55: "پچپن", 60: "ساٹھ", 65: "پینسٹھ", 70: "ستر", 75: "پچھتر", 80: "اسی", 85: "پچاسی",
        90: "نوے", 95: "پچانوے", 99: "ننانوے", 150: "ڈیڑھ سو", 250: "ڈھائی سو"}

COMPOUND_PRICES = {"sau": 100, "dedh sau": 150, "sawa sau": 125, "dhai sau": 250, "paune do sau": 175,
                   "saadhe teen sau": 350, "sawa do sau": 225, "barah sau": 1200, "pandrah sau": 1500,
                   "ek hazaar paanch sau": 1500, "do hazaar": 2000, "dhai hazaar": 2500,
                   "saadhe chaar hazaar": 4500, "paune teen sau": 275}
VARIANTS = {"pachpun": 55, "pachpann": 55, "pachpaan": 55, "chabbis": 26, "chhabees": 26, "pachis": 25,
            "pachees": 25, "chalis": 40, "pachas": 50, "sath": 60, "nabbay": 90, "assee": 80}
QUANTITIES = {"aadha": "0.5", "sawa": "1.25", "dedh": "1.5", "paune do": "1.75", "dhai": "2.5",
              "saadhe teen": "3.5", "paune teen": "2.75", "sawa do": "2.25"}


def cases():
    items = []
    for n, word in enumerate(ROMAN, 1):
        text = f"Aslam ko doodh becha {word} mein" if n % 2 else f"Bilal ne {word} ka sabun liya"
        items.append({"group": "roman 1-99", "words": word, "field": "price", "gold": str(n), "text": text})
    for n, word in URDU.items():
        items.append({"group": "urdu script", "words": word, "field": "price", "gold": str(n),
                      "text": f"اسلم کو دودھ {word} میں بیچا"})
    for word, n in COMPOUND_PRICES.items():
        items.append({"group": "compound", "words": word, "field": "price", "gold": str(n),
                      "text": f"Aslam ko cheeni ki bori di {word} mein"})
    for word, n in VARIANTS.items():
        items.append({"group": "spelling variant", "words": word, "field": "price", "gold": str(n),
                      "text": f"Aslam ko doodh becha {word} mein"})
    for word, q in QUANTITIES.items():
        items.append({"group": "fraction quantity", "words": word, "field": "quantity", "gold": q,
                      "text": f"Aslam ko {word} kilo cheeni di"})
    random.Random(7).shuffle(items)
    for i, item in enumerate(items, 1):
        item["id"] = f"n{i:03d}"
    return items


READ_A = """You read Pakistani shopkeepers' sales notes in Roman Urdu or Urdu script. Each input line is
"<id>: <sentence>". For every line return its id, the quantity sold (a decimal string, null if no
quantity is said) and the price in rupees (a decimal string, null if no price is said). Copy the
words each value came from. Never guess a value that was not said."""

READ_B = """Each input line is "<id>: <sentence>" in Roman Urdu or Urdu script. For every line, list every
number the sentence expresses, written as digits or as words, including fractions such as half or
one and a quarter. Give the exact words and the value as a decimal string."""

FACT = {"type": ["object", "null"], "additionalProperties": False, "required": ["words", "value"],
        "properties": {"words": {"type": "string"}, "value": {"type": "string"}}}
SCHEMA_A = {"type": "object", "additionalProperties": False, "required": ["lines"], "properties": {"lines": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["id", "quantity", "price"],
                               "properties": {"id": {"type": "string"}, "quantity": FACT, "price": FACT}}}}}
SCHEMA_B = {"type": "object", "additionalProperties": False, "required": ["lines"], "properties": {"lines": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "numbers"],
                               "properties": {"id": {"type": "string"}, "numbers": {
                                   "type": "array", "items": {**FACT, "type": "object"}}}}}}}


def call(reading, batch, cap=500):
    from qwiklog.ai import gateway
    from qwiklog.errors import Problem

    instruction, schema = (READ_A, SCHEMA_A) if reading == "A" else (READ_B, SCHEMA_B)
    text = "\n".join(f"{item['id']}: {item['text']}" for item in batch)
    response_format = {"type": "json_schema", "json_schema": {"name": "research", "strict": True, "schema": schema}}
    while True:
        try:
            with gateway.record():
                result, meta = gateway.completion("research", instruction, text, response_format, cap)
            return {"reading": reading, "ids": [i["id"] for i in batch], "result": result,
                    "usage": meta.get("usage"), "error": None}
        except Problem as problem:
            wait = getattr(problem, "retry_after", None)
            if problem.status == 429 and wait and wait <= 300:
                print("quota wait", wait, flush=True)
                time.sleep(wait + 1)
                continue
            return {"reading": reading, "ids": [i["id"] for i in batch], "result": None, "usage": None,
                    "error": f"{problem.status} {problem.message}"}


def live(items):
    done = set()
    if OUT.exists():
        done = {(r["reading"], tuple(r["ids"])) for r in map(json.loads, OUT.open()) if not r["error"]}
    with OUT.open("a", encoding="utf-8") as out:
        for start in range(0, len(items), BATCH):
            batch = items[start:start + BATCH]
            for reading in "AB":
                if (reading, tuple(i["id"] for i in batch)) in done:
                    continue
                record = call(reading, batch)
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                print(reading, batch[0]["id"], record["error"] or (record["usage"] or {}).get("total_tokens"),
                      flush=True)


def same(value, gold):
    try:
        return Decimal(str(value).replace(",", "")) == Decimal(gold)
    except Exception:
        return False


def score(items):
    a, b, tokens = {}, {}, 0
    for record in map(json.loads, OUT.open()):
        if record["error"]:
            continue
        tokens += (record["usage"] or {}).get("total_tokens", 0)
        for line in record["result"]["lines"]:
            (a if record["reading"] == "A" else b)[line["id"]] = line
    rows = []
    for item in items:
        line_a, line_b = a.get(item["id"]), b.get(item["id"])
        fact = (line_a or {}).get(item["field"])
        ok_a = bool(fact) and same(fact["value"], item["gold"])
        heard = [n["value"] for n in (line_b or {}).get("numbers", [])]
        ok_b = any(same(v, item["gold"]) for v in heard)
        rows.append({**item, "A": fact and fact["value"], "B": heard, "ok_A": ok_a, "ok_B": ok_b,
                     "missing": line_a is None or line_b is None})
    return rows, tokens


def report(rows, tokens):
    groups = sorted({r["group"] for r in rows})
    print(f"{'group':20} {'n':>4} {'A right':>8} {'B right':>8} {'both wrong':>11} {'caught by B':>12}")
    for group in groups + ["all"]:
        g = [r for r in rows if group in ("all", r["group"])]
        wrong_a = [r for r in g if not r["ok_A"]]
        print(f"{group:20} {len(g):4} {sum(r['ok_A'] for r in g):8} {sum(r['ok_B'] for r in g):8} "
              f"{sum(not r['ok_A'] and not r['ok_B'] for r in g):11} "
              f"{sum(r['ok_B'] for r in wrong_a):>5} of {len(wrong_a):<4}")
    print("tokens used:", tokens)
    print("\nErrors (words, gold, A, B):")
    for r in rows:
        if not (r["ok_A"] and r["ok_B"]):
            print(f"  {r['group']:18} {r['words']:22} {r['gold']:>6}  A={r['A']}  B={r['B']}"
                  + ("  MISSING LINE" if r["missing"] else ""))


def control_sample(items):
    """20 of the unambiguous "... becha X mein" sentences from 20 to 99, fixed."""
    pool = sorted((i for i in items if i["group"] == "roman 1-99" and int(i["gold"]) >= 20
                   and i["text"].endswith("mein")), key=lambda i: int(i["gold"]))
    return pool[::2]


def control(items):
    """One sentence per call, reading B only, to rule out batching. The model is QWIKLOG_GROQ_MODEL."""
    from qwiklog.ai import gateway

    model = gateway.model_settings()[0]
    path = OUT.with_name(f"number-words-single-{model.split('/')[-1]}.jsonl")
    done = {r["ids"][0] for r in map(json.loads, path.open()) if not r["error"]} if path.exists() else set()
    with path.open("a", encoding="utf-8") as out:
        for item in control_sample(items):
            if item["id"] not in done:
                record = call("B", [item], cap=600 if "gpt-oss" in model else 150)
                out.write(json.dumps({**record, "model": model}, ensure_ascii=False) + "\n")
                out.flush()
    records = {r["ids"][0]: r for r in map(json.loads, path.open()) if not r["error"]}
    right, tokens = 0, 0
    for item in control_sample(items):
        record = records.get(item["id"])
        if not record:
            continue
        tokens += record["usage"]["total_tokens"]
        heard = [n["value"] for line in record["result"]["lines"] for n in line["numbers"]]
        ok = any(same(v, item["gold"]) for v in heard)
        right += ok
        print(f"  {item['words']:14} {item['gold']:>3}  heard={heard}{'' if ok else '  WRONG'}")
    print(f"{model}: {right} of {len(records)} right, {tokens} tokens")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--single", action="store_true")
    args = parser.parse_args()
    items = cases()
    if args.single:
        return control(items)
    if args.live:
        live(items)
    report(*score(items))


if __name__ == "__main__":
    main()
