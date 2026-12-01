"""Whole sentences through the product's capture code with the live model: what reaches the card.

    set -a; . ./.env; set +a
    PYTHONPATH=services/api:. QWIKLOG_BUDGET=research .venv/bin/python -m research.number_pipeline_live
"""
import json
import sqlite3
import time
from uuid import uuid4

from evals import run
from qwiklog import capture
from qwiklog.ai import gateway
from qwiklog.errors import Problem
from research import number_words as n

OUT = n.OUT.with_name("number-pipeline-live-2026-12-01.jsonl")
# (sentence, price per bottle that was said, or None when no price was said)
CASES = [(f"Aslam ko ek doodh {word} mein becha", value) for word, value in (
    ("pachpan", 55), ("painsath", 65), ("pachaasi", 85), ("pachees", 25), ("dhai sau", 250), ("ikkis", 21),
    ("satawan", 57), ("sawa sau", 125), ("55", 55))]
CASES += [("اسلم کو ایک دودھ پچپن میں بیچا", 55), ("Aslam ko ek doodh becha", None)]


def spent(shop):
    """Input and output tokens of each call made for this case, from the gateway's own record."""
    with sqlite3.connect(".local/groq-gateway.sqlite3") as db:
        rows = db.execute("SELECT fields FROM events WHERE event='model.result' AND shop_id=? ORDER BY sequence",
                          (shop,)).fetchall()
    return [{k: json.loads(r[0]).get(k) for k in ("role", "tokens", "latency_ms")} for r in rows]


def main():
    done = {r["text"]: r for r in map(json.loads, OUT.open())} if OUT.exists() else {}
    catalog = run.catalog("dev-1")
    for text, said in CASES:
        if text not in done:
            shop = str(uuid4())
            while True:
                try:
                    with gateway.trace(shop_id=shop):
                        draft = capture.extract(text, catalog, search=run.exact_search(catalog))
                    break
                except Problem as problem:
                    wait = getattr(problem, "retry_after", None)
                    if problem.status == 429 and wait and wait <= 300:
                        time.sleep(wait + 1)
                        continue
                    if problem.status == 429:
                        raise SystemExit(f"Stopped: {problem.message}")
                    draft = {"error": problem.message}  # a failed entry is a result too
                    break
            done[text] = {"text": text, "said": said, "draft": draft, "calls": spent(shop)}
            with OUT.open("a", encoding="utf-8") as out:
                out.write(json.dumps(done[text], ensure_ascii=False) + "\n")
    for text, said in CASES:
        record = done[text]
        if "error" in record["draft"]:
            print(f"{text} | FAILED: {record['draft']['error']}")
            continue
        line = record["draft"]["lines"][0]
        filled, offered = line["unit_price_paisa"], line.get("spoken_price")
        print(f"{text} | said {said} | filled {filled and filled / 100}{' (catalogue)' if line.get('price_source') else ''}"
              f" | offered {offered and offered['paisa'] and offered['paisa'] / 100}"
              f"{' [no reading]' if offered and offered['paisa'] is None else ''}"
              f" | tokens {sum(c['tokens'] or 0 for c in record['calls'])} in {len(record['calls'])} calls")


if __name__ == "__main__":
    main()
