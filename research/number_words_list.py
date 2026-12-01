"""Does a 1-100 Roman Urdu list in the system prompt help? Research only, not product code.

    set -a; . ./.env; set +a
    PYTHONPATH=services/api:. QWIKLOG_BUDGET=research .venv/bin/python -m research.number_words_list

Same 20 numbers each time (21 to 97), spelled as in the list and spelled differently, then six
sentences through the real entry prompt. Compare with number-words-*.jsonl, run without the list.
"""
import json
import time

from evals import run
from qwiklog import capture
from qwiklog.ai import gateway
from qwiklog.capture import provider
from qwiklog.errors import Problem
from research import number_words as n

OUT = n.OUT.with_name("number-words-list-2026-12-01.jsonl")
LIST = ("\n\nRoman Urdu number words, for reference. Shopkeepers spell them in many ways:\n"
        + ", ".join(f"{i} {word}" for i, word in enumerate([*n.ROMAN, "sau"], 1)))
OTHER = ("ikkis pachis untis tentis sentis iktalis pentalis unchas trepan satawan iksat pensath unhatar "
         "tehatar satatar ikasi pachasi nawasi tiranway satanway").split()
assert len(OTHER) == 20 and not set(OTHER) & set(n.ROMAN)
LISTED = n.control_sample(n.cases())
RESPELLED = [{**item, "words": word, "text": f"Aslam ko doodh becha {word} mein"}
             for item, word in zip(LISTED, OTHER)]
PRODUCT = [("pachpan", 55), ("painsath", 65), ("pachaasi", 85), ("pachees", 25), ("پچپن", 55), ("dhai sau", 250)]


def ask(instruction, text, schema, cap):
    response_format = {"type": "json_schema", "json_schema": {"name": "research", "strict": True, "schema": schema}}
    while True:
        try:
            result, meta = gateway.completion("research", instruction, text, response_format, cap)
            return result, meta["usage"]["total_tokens"]
        except Problem as problem:
            wait = getattr(problem, "retry_after", None)
            if problem.status != 429 or not wait or wait > 300:
                raise SystemExit(f"Stopped: {problem.message}")
            time.sleep(wait + 1)


def saved():
    return {r["key"]: r for r in map(json.loads, OUT.open())} if OUT.exists() else {}


def keep(record):
    with OUT.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(record["key"], record["tokens"], "tokens", flush=True)


def main():
    done = saved()
    for key, items, instruction in (("respelled, no list", RESPELLED, n.READ_B),
                                    ("respelled, list", RESPELLED, n.READ_B + LIST),
                                    ("listed, list", LISTED, n.READ_B + LIST)):
        for start in range(0, len(items), 10):
            if f"{key} {start}" not in done:
                text = "\n".join(f"{i['id']}: {i['text']}" for i in items[start:start + 10])
                result, tokens = ask(instruction, text, n.SCHEMA_B, 450)
                keep({"key": f"{key} {start}", "result": result, "tokens": tokens})
    catalog = run.catalog("dev-1")
    for word, gold in PRODUCT:
        if f"product {word}" in done:
            continue
        text = (f"اسلم کو ایک دودھ {word} میں بیچا" if word == "پچپن" else f"Aslam ko ek doodh {word} mein becha")
        raw, tokens = ask(provider._PROMPT + LIST, text, provider._Extraction.model_json_schema(), 300)
        draft = run.replay(json.dumps(raw), lambda: capture.extract(text, catalog, search=run.exact_search(catalog)))  # no model call
        price = draft["lines"][0]["unit_price_paisa"]
        keep({"key": f"product {word}", "text": text, "said": gold, "card_price": price and price / 100,
              "result": raw, "tokens": tokens})
    report()


def report():
    done = saved()
    # The same 20 sentences without the list, from the earlier batched run.
    before = {line["id"]: line for r in map(json.loads, n.OUT.open()) if r["reading"] == "B" and not r["error"]
              for line in r["result"]["lines"]}

    def right(item, line):
        return any(n.same(v["value"], item["gold"]) for v in line.get("numbers", []))

    print("listed, no list:", sum(right(i, before[i["id"]]) for i in LISTED), "of 20")
    for key, items in (("respelled, no list", RESPELLED), ("respelled, list", RESPELLED), ("listed, list", LISTED)):
        lines = {line["id"]: line for k, r in done.items() if k.startswith(key + " ")
                 for line in r["result"]["lines"]}
        print(f"{key}: {sum(right(i, lines.get(i['id'], {})) for i in items)} of 20")
        for i in items:
            if not right(i, lines.get(i["id"], {})):
                print("    wrong:", i["words"], i["gold"], [v["value"] for v in lines.get(i["id"], {}).get("numbers", [])])
    for key, r in done.items():
        if key.startswith("product "):
            print(key, "said", r["said"], "card", r["card_price"])
    print("tokens:", sum(r["tokens"] for r in done.values()))


if __name__ == "__main__":
    main()
