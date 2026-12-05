# Ask lab (experiments for the Ask design, stage 3)

Throwaway. Git-ignored (`.local/`). Nothing here is product code.

| File | What it is |
| --- | --- |
| `seed.py` | Builds the database `qwiklog_asklab` on the local cluster: "Lab Kiryana Store" with 39 entries from 2 November to 3 December 2026, posted through the app's API, then dated back; plus "Other Shop" for isolation checks. Uses the project's `.venv` |
| `views.sql` | Prototype of migration 010: schema `ask` with six views, and the role `qwiklog_asklab_reader` that can read only them |
| `gold.py` → `questions.jsonl` | 34 ledger questions (X2) and 12 SQL or hostile questions (X3), with gold answers from hand-written SQL |
| `periods.py` → `periods.jsonl` | 40 period phrases (X5) and the code that turns a typed period into dates |
| `kb.py` → `kb_pilot.jsonl`, `help_queries.jsonl` | 25 pilot help passages and 85 help questions (X1) |
| `tools.py` | The read tools, figure labels and SQL guard |
| `agent.py` | Agent forms A (native tool calls) and B (strict step loop) |
| `compose.py` | The reply step and its no-digits guard (X4) |
| `retrieval.py` | X1 arms: model pick, BM25, three local embedding models, RRF |
| `groq_client.py` | Second-account client: paced per model, every exchange saved to `runs/exchanges.jsonl`, replayable |
| `run.py`, `score.py`, `checks.py` | Run experiments, score saved runs, offline checks |
| `.venv/`, `.uv-cache/`, `.hf-cache/` | This lab's own Python environment (CPU-only torch, sentence-transformers, rank-bm25, sqlglot). Nothing global |

Lab's today: Thursday 3 December 2026; weeks start on Monday.

**Remove everything:**

```
rm -rf .local/ask-lab        # includes .venv, .uv-cache and .hf-cache (embedding models)
# then, with the migrator DSN:  DROP DATABASE qwiklog_asklab;  DROP ROLE qwiklog_asklab_reader;
```

**Changes made during the runs (3 December 2026)**

- `tools.guard`: AND and OR are skipped as connectors (sqlglot 30 files them under `Func`; every two-condition query was rejected). S01's first gpt-oss-120b run hit this; it is kept as `runs/x2_B_oss120_guardbug.jsonl` and re-run. `checks.py` now has a case with AND and OR (60 checks).
- `groq_client`: HTTP 400 `output_parse_failed` is an invalid model reply too.
- `score.py`: a ranking answer may be the top item itself (a day), not its amount (S02).
- `run.py x5 --schema v1|v2|v3`: v2 adds weekday and day-of-month kinds; v3 adds a 35-day calendar to the prompt. `run.py x1` records the JSON mode of each row. Qwen's strict failures on X1 are kept in `runs/x1_qwen_strict_failures.jsonl`; those queries were re-run in JSON-object mode.
- Qwen form B and Qwen X5 v3 run with `ASKLAB_NO_STRICT=qwen/qwen3.8-27b` (JSON-object mode, schema in the instructions).

**Live runs:** `set -a; . ../../.env; set +a; export ASKLAB_MODE=live ASKLAB_LIVE=yes`, then the commands in the orchestrator handoff, section 7 (`docs/implementation/phases/ask-orchestrator-handoff.md`). A run stopped by a daily limit continues where it stopped. Re-score any time with `.venv/bin/python score.py -v` (no model calls).
- `qwen_json.py` + `product_schemas.json` (4 December 2026): the product's own question and entry-read prompts and schemas (exported from `services/api`), sent as the gateway sends them, in strict and JSON-object modes. Results in `runs/qj_*.jsonl`. Question: strict 4 of 22 refused, JSON 0 of 16. Entry arms not run (daily limit).
