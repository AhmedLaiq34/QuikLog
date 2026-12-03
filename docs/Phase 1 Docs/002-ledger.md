# ADR 002: Ledger completion (Phase 1)

Status: accepted by the owner on 2 December 2026 (D1 to D5 approved as written; D6 to D10 stand as recommended). Built and merged into `main` on 2 December 2026 (PR 21: migration 009, posting handlers, reports, corrections, web). Implements build plan section 8 against the rules in [`refinement/bookkeeping.md`](../../refinement/bookkeeping.md). If this record and that specification disagree on accounting, the specification wins and the owner is asked.
The task plan is [phase-1-ledger.md](phase-1-ledger.md); this record keeps the decisions and the design so they outlive it.

## Decision

Every bookkeeping operation in the specification posts correctly and reconciles: opening balances, split tenders, expenses, sales returns, supplier returns, stock counts and corrections. PostgreSQL and Python compute every amount, the owner approves every posting, and nothing here calls a language model.

### Owner's answers

| # | Decision |
| --- | --- |
| D1 | Ask's "quantity sold" and "net sales" are net of returns and reversals, and the answer says so ("Quantity sold, less returns"). Gross and returned figures separately are Phase 4. |
| D2 | Expense categories are a fixed list: rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other. "other" needs a note. Owner-made categories wait for build plan 2.2. |
| D3 | An entry is never reversed if a later entry that still stands moved the same product, or settled or returned against the same document, or if the reversal alone would make a tender, stock or balance negative. The screen lists what stands in the way; reversed entries no longer stand in the way. |
| D4 | `shops.opening_cash_paisa` is dropped in migration 009 once each shop's amount has become an `opening` event. Going back means restoring a backup. |
| D5 | A migrated opening entry is recorded under the all-zero actor ID with the words "Opening cash". Nobody approved it. |
| D6 | Exchange (return and sale together) is deferred (build plan section 18). The owner posts a return and then a sale. |
| D7 | A supplier's credit for a line is at most that line's remaining net cost. |
| D8 | Opening stock for a product that already moved, or an opening amount for a tender that already has one, is refused with a pointer to a count or a correction. |
| D9 | The value of surplus stock found in a count is typed or tapped by the owner. The card offers the moving-average value and never fills it. |
| D10 | A database guard against negative stock is added beside the tender guard. |

### Event amounts

One new column, `credit_paisa`: the part of a return applied to an open document. A `CHECK` fixes the meaning per kind.

| Kind | `total` | `paid` (through tenders) | `due` (new open document) | `credit` | Party |
| --- | --- | --- | --- | --- | --- |
| sale, purchase | invoice net | paid now | rest | 0 | needed if due |
| customer_receipt, supplier_payment | amount | = total | 0 | 0 | required |
| opening, no party | stock cost + tenders | 0 | 0 | 0 | none |
| opening, with party | old debt | 0 | = total | 0 | required |
| expense | amount | = total, > 0 | 0 | 0 | none |
| sales_return | net value returned | refunded | 0 | off the invoice | as the sale |
| purchase_return | supplier's credit | received | 0 | off the bill | as the purchase |
| stock_count | sum of absolute value changes | 0 | 0 | 0 | none |
| reversal | = original's total | 0 | 0 | 0 | as the original |

Events also gain `original_event_id` (required for the two returns and a reversal, forbidden otherwise), `replaces_event_id`, `reason` and `reference_date` (not after the business date, needs a reason). A reversal carries its effect in its journal, lines and allocations, not in paid, due or credit.

### Journal

Debits are positive. A posting's deltas sum to zero. Zero deltas are not written. Accounts: `cash`, `bank`, `wallet` (tenders), `inventory`, `receivable`, `payable`, `opening_equity`, `sales`, `sales_returns`, `cogs`, `operating_expense` (with `category`), `shrinkage`, `count_gain`, `damage`, `purchase_return_variance`.

| Kind | Entries |
| --- | --- |
| sale | +each tender, +receivable (due), −sales (total), +cogs and −inventory (cost per line) |
| purchase | +inventory (net per line), −each tender, −payable (due) |
| customer_receipt | +tender, −receivable |
| supplier_payment | +payable, −tender |
| opening, stock and tenders | +inventory per line, +each tender, −opening_equity (total) |
| opening, customer debt | +receivable, −opening_equity |
| opening, supplier debt | +opening_equity, −payable |
| expense | +operating_expense (category), −each tender |
| sales_return | +sales_returns (total), −receivable (credit), −each refund tender, +inventory and −cogs (cost per returned line); damaged lines also +damage and −inventory (same cost) |
| purchase_return | +payable (credit), +each tender received, −inventory (carrying value), ±purchase_return_variance (carrying value less total; positive is a loss) |
| stock_count | shortage: +shrinkage, −inventory. Surplus: +inventory, −count_gain |
| reversal | the original's entries with the opposite sign, same party and category |

At most one leg per tender per event, all of the sign in the table.

### Lines

`ledger_lines` gains `original_line_no`, `condition`, `counted_quantity`, `expected_quantity`.

| Kind | Line |
| --- | --- |
| opening | quantity, `gross = net =` total cost, `unit_price =` cost ÷ quantity rounded half up (information only), stock +quantity, value +cost |
| sales_return | returned quantity, original unit price, `gross = net =` value returned, stock +quantity, value +restored cost, `original_line_no`, `condition` |
| damaged write-off | a second line directly after its return line: same product, quantity, `original_line_no` and condition; price and amounts 0; stock −quantity, value −the same cost |
| purchase_return | quantity, original unit price, `gross = net =` supplier credit for the line, stock −quantity, value −moving-average cost, `original_line_no` |
| stock_count | quantity = absolute difference, price and amounts 0, stock ±, value ±, counted and expected stored. Products that match get no line |
| reversal | copy of the original line with stock and value negated, `original_line_no` = the original's `line_no` |
| expense, opening debt, settlements | no lines |

### Return entitlements

For an original line with quantity `Q`, net `N` and issued cost `C`, with `r` already returned by standing returns and `q` returned now (`r + q ≤ Q`): net now = `round_half_up(N × (r + q) / Q)` − net already returned; cost now = `round_half_up(C × (r + q) / Q)` − cost already restored. Reversed returns do not count. Lines of one request that name the same original line are applied in order. A sales return's value reduces the sale's outstanding amount first; only the rest is refunded, and the refund tenders must sum to it exactly. A supplier return works the same way against the bill.

### Allocations

`amount_paisa <> 0`. Outstanding = `due_paisa` − sum of allocations, for every document.

| Kind | Allocation |
| --- | --- |
| customer_receipt | positive, to a sale or a customer opening debt |
| supplier_payment | positive, to a purchase or a supplier opening debt |
| sales_return, purchase_return | positive, `credit_paisa`, to `original_event_id` only |
| reversal of a document | positive, its full `due_paisa`, to itself (closes it) |
| reversal of anything that allocated | negative copies of those allocations (reopens them) |

### Corrections

- A reversal is a draft of its own (`draft_type: "reversal"`) with its own event.
- A replacement is an ordinary draft of the original's kind, pre-filled from the original's approved revision and marked by `ledger_drafts.replaces_event_id` (set at insert, no update grant). On its own it cannot be confirmed (409).
- One request confirms both: `{version, key, replacement: {draft_id, version}}` on the reversal draft. Under the shop lock the reversal posts first, then the replacement with key `<key>:replacement`, in one transaction. The same key returns the same receipt; the same key with another draft, version or replacement is 409.
- A replacement's preview is computed inside `conn.transaction(force_rollback=True)` after really inserting the reversal.
- Dependents come from one SQL function, `qwiklog_dependents(shop, event, before_seq)`: later standing events (not reversals, not reversed) that have a line of any product the event has a line of, or allocate to or return against the event itself, a document it allocated to, or its `original_event_id`.
- Refused: reversing a reversal, reversing twice (unique index), an event with dependents.
- Every replacement preview or edit inserts a reversal that is rolled back. The identity value it takes is not given back, so `posting_seq` has gaps. Paging by `before` and every check by sequence number are unaffected; nothing may assume sequences are consecutive.
- `POST /api/events/{id}/correction` with `replace: true` returns no replacement draft when the reversal itself has issues (dependents, a tender or stock that would go negative): there is no valid reversal to preview against.

### Validators and guards in the database

Deferred constraint triggers on `ledger_events`, one per kind, each checking that the draft is posted at the current version, that the journal balances, which accounts may appear and their totals, `inventory` equal to the sum of line values, one leg per tender with the right sign summing to `paid_paisa`, the party, and that kinds without lines or allocations have none. Kind-specific rules are in the plan, section 3.7 (`qwiklog_check_posting`, `_settlement`, `_opening`, `_expense`, `_sales_return`, `_purchase_return`, `_stock_count`, `_reversal`, and a replacement check). `qwiklog_check_allocation` enforces sources, targets and signs. Guards: `ledger_tender_available` (replaces `ledger_cash_available`) and `ledger_stock_available` (D10), over running balances from the event's own sequence number. `qwiklog_lock_posting` requires read committed isolation for every kind. New functions set `search_path = pg_catalog, pg_temp`, revoke from PUBLIC, and grant EXECUTE only where the application calls them.

### Python

`ledger/posting/` becomes a package: one handler module per kind with `prepare(conn, shop_id, body) -> (issues, Posting | None)`. Preview and confirm call the same `prepare`; `confirm()` does no accounting. For the new kinds the stored revision is `{"draft_type": <kind>, "input", "preview"}` and confirm recomputes and compares (409 "The figures changed. Refresh the preview."). Sale and purchase keep today's behaviour.

### Payments on a sale or purchase

`payments: [{tender, amount_paisa}]` is optional; `paid_paisa` stays and is the total paid. Present: each tender at most once, amounts > 0, sum = `paid_paisa`, `paid_source` absent. Absent: all of `paid_paisa` is cash (a registered fallback). Receipts and supplier payments get one `tender`, default `cash`.

### Opening event provenance

`payload_hash` for an opening posted by the SQL function (`qwiklog_post_opening_cash`) is the marker `migration-009`, because `confirm()`'s digest is computed over Python's JSON text and a migration cannot reproduce it.

## Supplier credit of zero

Decided by the owner on 3 December 2026. A supplier return line may carry a credit of 0 only with a reason: without one it is an issue ("Line N: with no supplier credit the goods are booked as a loss. Give the reason."). The web card also warns while a line's credit is 0. The check is in `posting/returns.py`; the database does not enforce it.

## Reversal dates

A reversal counts in reports on the day it is posted, not on the day of the entry it reverses (3.11). If a sale of yesterday is reversed today, yesterday's profit still shows it and today's shows the negative. Over all dates they cancel. A customer statement through yesterday still shows the sale outstanding. `reference_date` is stored and shown on the receipt, and no report or filter uses it. The owner is told this on the correction card and in the README. (P8 finding F4.)

## Fallbacks (build plan section 3 register)

| Fallback | Where | Why |
| --- | --- | --- |
| A sale or purchase with no `payments` list: everything paid is cash | `ledger/review.py` (`payments`) | The entry graph reports cash only; drafts saved before the upgrade |
| A receipt or supplier payment with no tender is cash | `api_models.py` (`SettlementInput.tender`), `ledger/posting/settlement.py` (`payment_preview`, `check`) | Drafts saved before the upgrade, and API callers that do not choose |
| Opening cash from before 009 is recorded under the all-zero actor | Migration 009 | No person approved it |

Silent defaults found by the P8 review that do not touch what a posting records, and so are not in the register's accounting rows: a draft without `draft_type` is read as a sale or purchase (`lock_revision`; drafts saved before the upgrade); `insert_draft` leaves out the `replaces_event_id` column when there is none, so it still runs on a pre-009 schema (the upgrade tests); the migrated opening entry takes today's date when the shop has no events; drafts of the new kinds get a fixed text label when the owner wrote no note. Every one of these is also listed in the build plan's register.

A new receipt or payment card in the web starts on Cash (`PaymentReview.tsx`); it is in the build plan's register. The expense form preselected Rent until 3 December 2026; it now starts with no category and sends nothing until one is chosen.

## Open findings from the P8 review

- **Database checks for returns** bound quantity, net and cost and require exact recovery once the whole quantity is back, as 3.7 says. The proportional rounded share of 3.4 is computed only in Python (40 randomised trials recovered every line exactly). A stricter trigger is possible.
- Three idempotency-key limits exist: 128 characters in `ConfirmInput` (the only one reached over HTTP), 200 in `confirm()` and the column, and 180 when a replacement is named. A key ending in `:replacement` is refused (F1, fixed).

## Not in this phase

Exchanges (D6), backdating, unpaid expenses, advances and store credit, pack conversions, discarding drafts, taxes, expiry, owner-made categories, catalogue edits, Ask metrics beyond D1, language capture of the new kinds, hosting.

## Consequences

- Wrong entries become correctable, and a shop can open with its stock.
- Migration 009 is not reversible without a backup; the owner should `pg_dump` the `qwiklog` database before applying it.
- The running-balance guards have the same shape as today's cash check and may get slow on very long histories; marked for release work.
