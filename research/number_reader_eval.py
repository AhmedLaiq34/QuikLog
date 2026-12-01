"""How well the product's number reader (qwiklog/capture/numbers.py) reads amounts. Research only.

    set -a; . ./.env; set +a
    PYTHONPATH=services/api:. QWIKLOG_BUDGET=research .venv/bin/python -m research.number_reader_eval

Phrases are batched ten to a call, then the hardest are read one at a time, as most entries send
one phrase (skip that with --no-singles). number-reader-eval-2026-12-01.jsonl is the same run made
before the reply example was added to the reader's instructions. Compounds and respelled words are not in the reader's instructions.
"""
import json
import sys
import time

from qwiklog.ai import gateway
from qwiklog.capture import numbers
from qwiklog.errors import Problem
from research import number_words as n
from research.number_words_list import OTHER

OUT = n.OUT.with_name("number-reader-eval-final-prompt-2026-12-01.jsonl")

ROMAN_LISTED = {f"{item['words']} mein": int(item["gold"]) for item in n.control_sample(n.cases())}
ROMAN_RESPELLED = {f"{word} mein": int(item["gold"]) for item, word in zip(n.control_sample(n.cases()), OTHER)}
URDU = {f"{word} میں": value for value, word in n.URDU.items()}
COMPOUNDS = {"sawa teen sau": 325, "paune chaar sau": 375, "saadhe paanch sau": 550, "teen hazaar": 3000,
             "dedh hazaar": 1500, "sawa do hazaar": 2250, "chhe sau pachaas": 650, "do sau bees rupay": 220,
             "aath sau": 800, "pandrah sau": 1500, "ڈیڑھ ہزار": 1500, "تین سو روپے": 300, "ساڑھے چار سو": 450,
             "سوا دو سو": 225, "پونے تین سو": 275}
VARIANTS = {f"{word} mein": value for word, value in n.VARIANTS.items()}
NOT_AMOUNTS = {"paisay de diye": None, "cash": None, "udhaar": None, "naqad": None, "sab": None,
               "baqi kal dega": None}
GROUPS = {"Roman, spelled as in the list": ROMAN_LISTED, "Roman, spelled differently": ROMAN_RESPELLED,
          "Urdu script": URDU, "Compounds not in the examples": COMPOUNDS, "Spelling variants": VARIANTS,
          "Not an amount": NOT_AMOUNTS}


def ask(phrases):
    while True:
        try:
            with gateway.trace():
                return numbers.read(phrases, role="research")
        except Problem as problem:
            wait = getattr(problem, "retry_after", None)
            if problem.status != 429 or not wait or wait > 300:
                raise SystemExit(f"Stopped: {problem.message}")
            time.sleep(wait + 1)


def main():
    done = {r["key"]: r for r in map(json.loads, OUT.open())} if OUT.exists() else {}
    phrases = [phrase for group in GROUPS.values() for phrase in group]
    with OUT.open("a", encoding="utf-8") as out:
        for start in range(0, len(phrases), 10):
            key = f"batch {start}"
            if key not in done:
                batch = phrases[start:start + 10]
                done[key] = {"key": key, "phrases": batch, "paisa": ask(batch)}
                out.write(json.dumps(done[key], ensure_ascii=False) + "\n")
                print(key, flush=True)
        for phrase in [] if "--no-singles" in sys.argv else [*ROMAN_RESPELLED][:6] + [*COMPOUNDS][:4]:
            key = f"single {phrase}"
            if key not in done:
                done[key] = {"key": key, "phrases": [phrase], "paisa": ask([phrase])}
                out.write(json.dumps(done[key], ensure_ascii=False) + "\n")
                print(key, flush=True)
    report(done)


def report(done):
    batched = {p: v for r in done.values() if r["key"].startswith("batch") for p, v in zip(r["phrases"], r["paisa"])}
    single = {r["phrases"][0]: r["paisa"][0] for r in done.values() if r["key"].startswith("single")}
    total = 0
    for name, group in GROUPS.items():
        wrong = [(p, gold, batched.get(p)) for p, gold in group.items()
                 if batched.get(p) != (None if gold is None else gold * 100)]
        total += len(group) - len(wrong)
        print(f"{name}: {len(group) - len(wrong)} of {len(group)}")
        for phrase, gold, got in wrong:
            print(f"    {phrase}: said {gold}, read {got and got / 100}")
    print(f"All: {total} of {sum(map(len, GROUPS.values()))}")
    gold = {p: g for group in GROUPS.values() for p, g in group.items()}
    agree = sum(single[p] == gold[p] * 100 for p in single)
    print(f"One phrase per call: {agree} of {len(single)} right;",
          ", ".join(f"{p} {single[p] and single[p] / 100}" for p in single if single[p] != gold[p] * 100))


if __name__ == "__main__":
    main()
