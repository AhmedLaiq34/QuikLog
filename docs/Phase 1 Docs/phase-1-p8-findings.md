# Phase 1, task P8: acceptance findings

Verifier's report, 2 December 2026. What happened to each finding afterwards is in [Phase_1_Issues.md](Phase_1_Issues.md). Branch `phase-1/p8-acceptance` (from `phase-1/ledger`). No product code was changed. Tests added: `tests/system/test_phase1_acceptance.py` and `tests/ledger/test_invariants.py`.

## Summary

- **No wrong books were found.** Every row of the specification's reconciliation fixture (sugar events 0 to 8, the refund branch, the correction branch) was reproduced through HTTP on fresh shops, with the specification's own numbers and none adjusted. The milk fixture (Noor's partial purchase, Aslam's PKR 200 balance) also reproduces.
- The invariant test ran 6 seeds x 60 operations (and, outside the committed file, 16 further seeds x 100 operations, about 1,600 operations): no invariant broke and no database error escaped a handler.
- The plan and the specification do not disagree on accounting anywhere that was tested.
- Nothing found reaches Groq: nothing under `ledger/` or `api_models.py` imports the gateway, `httpx` or `capture/` (except `review.py`'s pure `base_unit`).
- Findings below are all minor or documentation. None is "wrong books" or "refuses valid" in a way that changes a ledger figure.

## Findings, ranked

### F1. Minor (refuses valid, as an HTTP 500): a confirmation key that looks like a derived key

`confirm()` posts the replacement under `<key>:replacement`. If an earlier plain approval already used the key `K1:replacement` (any key up to 128 characters is accepted), a later correction confirmed with key `K1` and a replacement posts the reversal, then the replacement hits `UNIQUE (shop_id, idempotency_key)`. The `UniqueViolation` is not a `Problem`, so the API answers **500 Internal Server Error** instead of 409. The transaction rolls back, so the books are safe (cash stayed 999,900 in the probe).

Evidence (probe, since deleted): `POST /api/drafts/{expense}/confirm` with `key="K1:replacement"` -> 200; `POST /api/events/{id}/correction` `replace:true`; `POST /api/drafts/{reversal}/confirm` with `key="K1"` and the replacement -> `500 Internal Server Error`.

Suggested fix: before posting, look up `key + ":replacement"` and answer 409, or reject keys ending in `:replacement` in `ConfirmInput`.

### F2. Minor (documentation): the three different key limits

`ConfirmInput.key` allows 128 characters; `confirm()` allows 200 (matching the column check `length BETWEEN 1 AND 200`) and, when a replacement is named, 180. Over HTTP only the 128 limit is ever reached, so the 180 rule is dead code there. It is also conservative (`180 + len(":replacement")` = 192 <= 200; 188 would fit). The ADR says only "180". Say in the ADR that HTTP caps at 128 and 180 is the function-level limit, or drop the 180 rule.

### F3. Minor (allows invalid, only by raw insert): the database checks bounds, not the exact entitlement

`qwiklog_check_sales_return` checks that standing returns never exceed an original line's quantity, net or cost, and equal them exactly once the whole quantity is back. It does not check the cumulative rounded share for a **partial** return (plan 3.4). A writer that bypassed Python could return 1 of 3 units and take the whole line's net. In the same way, the shortage value in a stock count and the carrying value in a supplier return are checked only for internal consistency (journal = lines), not recomputed.

Python is correct: 40 randomised trials (two-line discounted sales, a second purchase at another price so the moving average has remainders, 1 to 13 units, returns in chunks of 1 or the remainder, resalable and damaged mixed, one or two lines per return) recovered every line's net and cost to the paisa, and the database accepted each step. Severity is defence in depth only; P1's raw-insert tests cover the bounds that are enforced.

### F4. Documentation: a reversal counts on the day it is posted, and `reference_date` changes nothing

As the plan says (3.11), the reversal has its own business date, today's. Probe (the sale's `business_date` moved back one day as the migrator): sale of 600 yesterday, reversed today. Profit report net sales: yesterday +60,000, today -60,000, all dates 0. The customer statement `through` yesterday shows the sale with 40,000 outstanding and balance 40,000; today's shows 0. Trial balance is 0 at any `through`.

So a period's profit is not "corrected" by a later reversal; and `reference_date` is stored and shown on the receipt but is never used by any report or filter. The web page and the ADR should say so to the owner, or the owner will read yesterday's profit as still including a sale they have corrected.

### F5. Minor (allows arguably invalid): a supplier return with zero credit

`purchase_return` accepts `credit_paisa: 0` for every line. The event has `total_paisa` 0, nothing is applied to the bill and no tender moves, and the whole carrying value goes to `purchase_return_variance` as a loss. The specification says a supplier return requires "supplier credit amount"; zero is a number, but an owner mistyping 0 posts a loss. Probe: `{"kind":"purchase_return", ..., "lines":[{"original_line_no":1,"quantity":"1","credit_paisa":0}]}` gives no issues and total 0. Decide whether to refuse or warn.

### F6. Documentation: silent defaults and the register

Registered and confirmed (the only silent defaults that touch accounting):

1. No `payments` on a sale or purchase: everything paid is cash (`review.payments`).
2. No tender on a receipt or supplier payment: cash (`api_models.SettlementInput.tender`, `settlement.payment_preview`, `settlement.check`).
3. Migrated opening cash is recorded under the all-zero actor (migration 009).

Checked and **not** silent: an expense with no `payments` is an issue; a return that moves money with no `payments` is an issue ("Choose how the N paisa ..."); an opening stock line with no cost is an issue; a surplus with no value is an issue; no reason on a count or a correction is an issue.

Not registered, and worth a line in the register or ADR so they can be inspected without reading code:

- `drafts.lock_revision` treats a revision with no `draft_type` as a sale or purchase (legacy drafts; by design in plan 3.8).
- `drafts.insert_draft` leaves out the `replaces_event_id` column when there is none, "so it can still be saved on a schema before 009" (a schema-compatibility branch).
- Migration 009 dates a migrated opening event on the shop's earliest event, or **today** when the shop has no events (comment in the migration; part of fallback 3 but not written in the ADR table).
- Drafts of the new kinds get a fixed text label ("Stock count", "Expense", ...) when there is no note (plan 3.8).

### F7. Note on the test fixture (not product)

When an invariant test fails, the module's `disposable_database` teardown adds an `ObjectInUse` error (the database is still open) beside the failure. It is noise from the shared fixture, not a leak in the test file on a passing run.

## What was checked and found sound

| Area | Result |
| --- | --- |
| Viewer role, every new route | `POST /api/entries`, `PUT /api/entries/{id}`, `POST /api/events/{id}/correction`, `POST /api/drafts/{id}/confirm`, `POST /api/settlements` all 403; `GET /api/events`, `/api/events/{id}`, `/api/reports/*`, `/api/summary`, `/api/parties/{id}/statement` all 200 |
| Another shop's IDs in every new body | opening stock product and opening debt party: issue ("choose ... from this shop"), nothing posted; sales and supplier return `original_event_id`: 404; stock count product: issue; settlement party and invoice: 404; correction of another shop's event: 404; confirm naming another shop's replacement draft: 404; `PUT` and confirm of another shop's draft: 404; `GET /api/events/{id}` 404; statement 404; `GET /api/events?product_id=` another shop's: 200 with no events |
| Money as float | none in `ledger/`, `api_models.py`, `main.py`; bodies are strict ints; the only `float` in the repo for this phase would have been in the test, and it was removed |
| Money from text | none: text becomes a quantity (`QUANTITY` regex then `Decimal`) and nothing else; amounts are ints |
| Stock count and negative quantity | the quantity pattern has no sign; counts of 0 and 999999999999.999999 post; value is typed by the owner |
| Boundaries | opening stock of 999,999,999,999.999999 at PKR 90 trillion posts; a count to zero then posts; a purchase at 2^63-1 paisa posts; no 500 |
| Tender guard, out-of-order | the guard sums sealed events from the event's own sequence number; the end-of-run history check (every tender and product at every sequence number) held on 22 runs |
| Reversal and dependents | later events on the same product, allocations and returns against the same documents stop a reversal and are named; reversed entries do not; a reversal that would take a tender or stock below zero is named by Python and refused by the guard |
| Opening debts and allocations | a debt is a document for receipts and payments; its reversal closes it and reopens what it allocated; no stray allocation was found by the control-account check |
| Return entitlements | exact (see F3) |
| Groq | no Phase 1 code path reaches the gateway; confirm only writes the local audit line |

## Tests written

- `tests/system/test_phase1_acceptance.py` (4 tests, about 14 s): the sugar fixture with every row of the table checked after every event (cash, stock units, stock value, customer due, supplier due; trial balance 0 each time) plus net sales 600, net cost 440, gross profit 160, shrinkage 110, cleaning 40, operating profit 10, 2,710 less 700 = 2,000 + 10; the refund branch (closing cash 910, 16 units worth 1,760, customer due 0, supplier due 700, duplicate submission same receipt, a return of four more refused with 422 and nothing changed); the correction branch (reversal of 40 and replacement of 30 in one commit, cash 1,020, operating profit 20, 2,020, both entries visible and linked, a replacement alone refused with 409, replay returns the same receipt and keeps the balance); the milk fixture (payments workflow, Ask's answer 20,000 through the recorded reply).
- `tests/ledger/test_invariants.py` (7 tests, about 80 s): described in the file's docstring. The five tables for "a refused operation changed no row" are `ledger_events`, `ledger_lines`, `ledger_journal`, `ledger_allocations` and the posted rows of `ledger_drafts` (count and an md5 over every row of each); `ledger_revisions` and unposted drafts are not counted because drafting a card is not a posting.
- Sale and purchase drafts in the acceptance file are made with the shared Groq stand-in (`tests/groq_stub.py`) and then written in full with `PUT /api/drafts/{id}`; nothing calls Groq.
