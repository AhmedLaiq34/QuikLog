> **Partly stale, marked 2 December 2026.** Written 1 December 2026; newer changes have since made parts of it out of date. It holds the interfaces agreed before the build. Some changed during it (for example the review's money fields are in rupees and the spoken-value fields). The code is right where they differ. For the current state, see [ADR 004](../../decisions/004-entry-graph.md).

# Interfaces for the entry graph build

Companion to [entry-graph-and-fix-pass.md](entry-graph-and-fix-pass.md). Parallel agents build against these. Change them only through the lead.

## Draft payload additions

All existing fields stay. `ledger/review.py` accepts and validates these; `apps/web/lib/api.ts` types them. They are shown on the card and never posted.

```
party_choices?: string[]            // party IDs (max 8) offered when the model could not choose
lines[].choices?: string[]          // product IDs (max 8) offered when the model could not choose
spoken_paid?, spoken_discount?, lines[].spoken_price?:
    { words: string,                // what was said
      paisa: int | null,            // the number reader's value; null: it gave none
      other_paisa?: int,            // the review's value, only when it differs
      reason?: string }             // the review's one-line reason (max 300)
lines[].spoken_quantity?:
    { words: string, value: string | null, other?: string, reason?: string }   // decimal strings
lines[].role_note?: string          // max 300, e.g. "500 may be the total for this line"
```

A field with a `spoken_*` entry is blank in the draft until the owner taps a value, except a spoken quantity on which the two readings agree: that is filled, and has no `spoken_quantity` entry.

## Record lookup (`qwiklog/vocabulary/lookup.py`)

```python
find(conn, shop_id: str, requests: list[tuple[str, list[str]]]) -> list[list[dict]]
```

- Each request is `(kind, terms)`, `kind` in `product`, `customer`, `supplier`. One result list per request, same order.
- Each record: `{"id": str, "name": str, "unit": str | None, "sale_price_paisa": int | None, "exact": bool}`. At most 8, exact matches first, then by trigram similarity.
- `exact` means a term equals the name or an alias after `capture.vocab.normalize`.
- Runs on the reader connection inside the caller's shop session. No match: an empty list.

The graph receives it as a callable, so tests can supply their own:

```python
capture.extract(text: str, catalog: dict, *, search: Callable[[list[tuple[str, list[str]]]], list[list[dict]]], steps: list | None = None) -> dict
```

## Step records (migration 007, `interpretation_steps`)

The graph appends one dict per node to `steps`; `ai/audit.interpretation` writes `outcome["steps"]` to the table when it completes the row, including after a failure.

```
{ "node": "read" | "lookup" | "numbers" | "review" | "guard",
  "input": str | None, "model": str | None, "prompt_hash": str | None, "schema_hash": str | None,
  "raw_output": str | None, "parsed": json | None,
  "tokens": int | None, "latency_ms": int | None,
  "status": "ok" | "failed", "error": str | None }
```

`purge-audit` clears `raw_output` and `input` of steps as it clears the raw reply today.

## Gateway (`ai/gateway.py`)

- New role `review`. Entry reading stays `entry`; number reading stays `numbers`.
- `record()` exchange additionally carries `tokens` and `latency_ms` when the call completes.
- `output_cap(role, text, model)`: per model.

## Migrations

- `007_interpretation_steps.sql`
- `008_vocabulary_search.sql` (`pg_trgm`, indexes, grants)
- Phase 1's ledger schema is **009**.
