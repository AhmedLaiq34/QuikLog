"""X1: finding the help passage for a question. Model steps run through groq_client; the rest is local.

Arms (each ranks the 25 pilot passages for each of the 85 questions):
  K1      the model picks one passage id, or none, from the list of titles
  K2      BM25 over the English search words the model wrote ("rewrite")
  K2raw   BM25 over the shopkeeper's own words (code splitting the user's words: breaks the no-code-language rule,
          measured only as a baseline)
  K3      a local embedding model over the shopkeeper's own words (three models)
  K3rw    the same embedding model over the model's English search words
  K4      RRF (k=60) of K2 and K3;  K4rw  RRF of K2 and K3rw
Each corpus arm runs on passage text alone and on text plus its `asks` phrasings (the "+asks" variants).
Metrics: Recall@1, Recall@3 and MRR on the 75 answerable questions, by form (ru, ur, en); for K1 also how often it
says none on the 10 unanswerable ones.
"""
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE / ".hf-cache"))  # models stay inside the lab, not in ~/.cache
KB = [json.loads(x) for x in (HERE / "kb_pilot.jsonl").read_text(encoding="utf-8").splitlines()]
QUERIES = [json.loads(x) for x in (HERE / "help_queries.jsonl").read_text(encoding="utf-8").splitlines()]
IDS = [p["id"] for p in KB]
EMBEDDERS = {
    "e5small": ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    "minilm": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "", ""),
    "bgem3": ("BAAI/bge-m3", "", ""),
}


def corpus(with_asks):
    return [f"{p['title']}. {p['text']}" + (" " + " | ".join(p["asks"]) if with_asks else "") for p in KB]


# ---- model steps ---------------------------------------------------------------------------------------------
PICK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["passage"],
               "properties": {"passage": {"type": "string", "enum": IDS + ["none"]}}}
PICK_SYSTEM = ("A shopkeeper asks how the shop app works. Choose the one help passage that answers the question, or "
               "none if no passage does. The question may be in Roman Urdu, Urdu script or English.\nPassages:\n" +
               "\n".join(f"- {p['id']}: {p['title']}" for p in KB))
REWRITE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["search_words"],
                  "properties": {"search_words": {"type": "array", "items": {"type": "string"}}}}
REWRITE_SYSTEM = ("A shopkeeper asks how their shop bookkeeping app works, in Roman Urdu, Urdu script or English. "
                  "Write 3 to 8 short English search words or phrases that a help page answering it would contain "
                  "(for example: profit calculation, expenses, cost of goods). Do not answer the question.")


def pick(model, text):
    import groq_client
    m, u, s = groq_client.chat(model, [{"role": "system", "content": PICK_SYSTEM}, {"role": "user", "content": text}],
                               schema=PICK_SCHEMA, max_tokens=60, tag="X1 pick")
    return json.loads(m["content"])["passage"], u.get("total_tokens", 0)


def rewrite(model, text):
    import groq_client
    m, u, s = groq_client.chat(model, [{"role": "system", "content": REWRITE_SYSTEM},
                                       {"role": "user", "content": text}],
                               schema=REWRITE_SCHEMA, max_tokens=120, tag="X1 rewrite")
    return json.loads(m["content"])["search_words"], u.get("total_tokens", 0)


# ---- local rankers -------------------------------------------------------------------------------------------
def _tokens(text):
    return re.findall(r"\w+", text.lower())


def bm25_rank(texts, query):
    from rank_bm25 import BM25Okapi
    scores = BM25Okapi([_tokens(t) for t in texts]).get_scores(_tokens(query))
    return [IDS[i] for i in sorted(range(len(IDS)), key=lambda i: -scores[i])]


_models = {}


def dense_rank_all(name, texts, queries):
    import numpy as np
    from sentence_transformers import SentenceTransformer
    model_id, qp, pp = EMBEDDERS[name]
    if model_id not in _models:
        _models[model_id] = SentenceTransformer(model_id, device="cpu")
    m = _models[model_id]
    P = m.encode([pp + t for t in texts], normalize_embeddings=True)
    Q = m.encode([qp + q for q in queries], normalize_embeddings=True)
    sims = Q @ P.T
    return [[IDS[i] for i in np.argsort(-row)] for row in sims]


def rrf(*rankings, k=60):
    score = {}
    for ranking in rankings:
        for rank, pid in enumerate(ranking, 1):
            score[pid] = score.get(pid, 0) + 1 / (k + rank)
    return sorted(score, key=lambda p: -score[p])


def metrics(rows):
    """rows: (gold, ranking) for answerable questions."""
    n = len(rows)
    r1 = sum(rk[:1] == [g] for g, rk in rows) / n
    r3 = sum(g in rk[:3] for g, rk in rows) / n
    mrr = sum(1 / (rk.index(g) + 1) if g in rk else 0 for g, rk in rows) / n
    return {"n": n, "R@1": round(r1, 3), "R@3": round(r3, 3), "MRR": round(mrr, 3)}


def local_arms(rewrites=None):
    """Rankings for every local arm. rewrites: {model: {query id: [words]}} or None (raw-query arms only)."""
    answerable = [q for q in QUERIES if q["gold"]]
    out = {}
    for asks in (False, True):
        tag = "+asks" if asks else ""
        texts = corpus(asks)
        out["K2raw" + tag] = {q["id"]: bm25_rank(texts, q["text"]) for q in answerable}
        for name in EMBEDDERS:
            ranks = dense_rank_all(name, texts, [q["text"] for q in answerable])
            out[f"K3-{name}{tag}"] = dict(zip([q["id"] for q in answerable], ranks))
        for model, words in (rewrites or {}).items():
            # A query with no usable rewrite (the call failed or returned none) is searched with its own words.
            words = {q["id"]: (words.get(q["id"]) or [q["text"]]) for q in answerable}
            k2 = {q["id"]: bm25_rank(texts, " ".join(words[q["id"]])) for q in answerable}
            out[f"K2-{model}{tag}"] = k2
            for name in EMBEDDERS:
                rw = dense_rank_all(name, texts, [", ".join(words[q["id"]]) for q in answerable])
                k3rw = dict(zip([q["id"] for q in answerable], rw))
                out[f"K3rw-{name}-{model}{tag}"] = k3rw
                k3 = out[f"K3-{name}{tag}"]
                out[f"K4-{name}-{model}{tag}"] = {i: rrf(k2[i], k3[i]) for i in k2}
                out[f"K4rw-{name}-{model}{tag}"] = {i: rrf(k2[i], k3rw[i]) for i in k2}
    return out


def table(arms):
    answerable = {q["id"]: q for q in QUERIES if q["gold"]}
    result = {}
    for arm, ranks in arms.items():
        row = {"all": metrics([(answerable[i]["gold"], r) for i, r in ranks.items()])}
        for form in ("ru", "ur", "en"):
            row[form] = metrics([(answerable[i]["gold"], r) for i, r in ranks.items() if answerable[i]["form"] == form])
        result[arm] = row
    return result
