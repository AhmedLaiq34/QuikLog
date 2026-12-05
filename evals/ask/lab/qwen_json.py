"""Qwen JSON test (3 Dec 2026): does Qwen's strict mode fail on the product's own schemas today, and does
JSON-object mode (schema in the instructions, shape checked by code) fix it without losing accuracy?

  .venv/bin/python qwen_json.py question strict|json      (evals/ask/dev.jsonl, 22, product QuestionPlan)
  .venv/bin/python qwen_json.py entry strict|json [N]     (evals/entry/dev.jsonl, product entry read)
Requests are built as the product gateway builds them (same prompt, schema, schema name, output cap).
"""
import json, re, sys
from pathlib import Path
import groq_client

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
P = json.load(open(HERE / "product_schemas.json", encoding="utf-8"))
RUNS = HERE / "runs"


def cap(role, text):
    if role == "question":
        return 120
    items = len(re.findall(r"\baur\b|\band\b|اور|[,،]", text, re.IGNORECASE))
    return min(1000, 250 + len(text) + 80 * items)


def shape_ok(schema, value, defs=None):
    """Minimal JSON-Schema check of the parts pydantic writes (object, required, enum, types, anyOf, $ref)."""
    defs = defs or schema.get("$defs", {})
    if "$ref" in schema:
        return shape_ok(defs[schema["$ref"].split("/")[-1]], value, defs)
    if "anyOf" in schema:
        return any(shape_ok(s, value, defs) for s in schema["anyOf"])
    if "enum" in schema and value not in schema["enum"]:
        return False
    t = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool,
             "null": type(None)}
    if t and not isinstance(value, types[t]) or (t in ("integer", "number") and isinstance(value, bool)):
        return False
    if t == "object":
        if any(k not in value for k in schema.get("required", [])):
            return False
        if schema.get("additionalProperties") is False and set(value) - set(schema.get("properties", {})):
            return False
        return all(shape_ok(schema["properties"][k], v, defs) for k, v in value.items() if k in schema.get("properties", {}))
    if t == "array":
        return all(shape_ok(schema.get("items", {}), v, defs) for v in value)
    return True


def main(role, mode, limit=None):
    cases = [json.loads(x) for x in open(ROOT / "evals" / {"question": "ask", "entry": "entry"}[role] / "dev.jsonl", encoding="utf-8")]
    cases = cases[:int(limit)] if limit else cases
    path = RUNS / f"qj_{role}_{mode}.jsonl"
    seen = {json.loads(x)["id"] for x in open(path, encoding="utf-8")} if path.exists() else set()
    spec = P[role]
    for c in cases:
        if c["id"] in seen:
            continue
        row = {"id": c["id"], "role": role, "mode": mode}
        for attempt in (1, 2):  # json mode: one re-ask when code finds the wrong shape
            try:
                m, u, s = groq_client.chat("qwen", [{"role": "system", "content": spec["instruction"]},
                                                    {"role": "user", "content": c["text"]}],
                                           schema=spec["schema"], schema_name=role, mode=mode,
                                           max_tokens=cap(role, c["text"]), tag=f"QJ {role} {mode} {c['id']}")
                value = json.loads(m["content"])
                row.update(value=value, shape_ok=shape_ok(spec["schema"], value), tokens=u.get("total_tokens"),
                           finish=m.get("finish_reason"), error=None, attempts=attempt)
            except groq_client.InvalidReply as e:
                row.update(value=None, shape_ok=False, error="refused: " + str(e)[:200], attempts=attempt)
            except (ValueError, KeyError, TypeError) as e:
                row.update(value=None, shape_ok=False, error=f"not JSON: {e}", attempts=attempt)
            except groq_client.CallFailed as e:
                row.update(value=None, shape_ok=False, error="call: " + str(e)[:200], attempts=attempt)
            if row["shape_ok"] or mode == "strict" or (row["error"] or "").startswith("call"):
                break
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(c["id"], mode, "ok" if row["shape_ok"] else row["error"], flush=True)
        if "daily limit" in (row["error"] or ""):
            sys.exit("daily limit")


if __name__ == "__main__":
    main(*sys.argv[1:])
