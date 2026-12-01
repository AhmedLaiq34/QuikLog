"""Six spoken prices through the real entry prompt and the product's checks. Research only.

    set -a; . ./.env; set +a
    PYTHONPATH=services/api:. QWIKLOG_BUDGET=research .venv/bin/python -m research.number_words_product
"""
import json
import time
from qwiklog import capture
from qwiklog.ai import gateway
from qwiklog.capture import provider
from qwiklog.errors import Problem
from evals import run

catalog = run.catalog("dev-1")
cases = [("pachpan", 55), ("painsath", 65), ("pachaasi", 85), ("pachees", 25), ("پچپن", 55), ("dhai sau", 250)]
schema = {"type": "json_schema", "json_schema": {"name": "entry", "strict": True,
          "schema": provider._Extraction.model_json_schema()}}
for word, gold in cases:
    text = f"اسلم کو ایک دودھ {word} میں بیچا" if word == "پچپن" else f"Aslam ko ek doodh {word} mein becha"
    while True:
        try:
            raw, meta = gateway.completion("research", provider._PROMPT, text, schema, 300)
            break
        except Problem as p:
            if p.status != 429:
                raise
            time.sleep(getattr(p, "retry_after", 30) + 1)
    # The product's own checks on that reply, with no further model call.
    draft = run.replay(json.dumps(raw), lambda: capture.extract(text, catalog, search=run.exact_search(catalog)))
    line = draft["lines"][0]
    price = line["unit_price_paisa"]
    print(json.dumps({"text": text, "said": gold, "model": raw["lines"][0]["unit_price_paisa"],
                      "card_price": price and price / 100, "from_catalogue": line.get("price_source"),
                      "warnings": draft["issues"][1:], "tokens": meta["usage"]["total_tokens"]}, ensure_ascii=False), flush=True)
