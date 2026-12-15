# Phase 1 implementation plan: ledger completion

> **Historical, moved 3 December 2026.** This is the task plan as approved and followed on 2 December 2026. The paths inside it are the ones used then: the plan, log, findings and ADR 002 are now together in this folder (`docs/Phase 1 Docs/`). For what was built, read the [completion report](Phase_1_Completion_Report.md).

**Status:** approved by the owner on 2 December 2026, including all of D1 to D5 as recommended (D6 to D10 are the recommendations in section 2 and were not objected to). Nothing is built.
**Written:** 2 December 2026, against `main` at `fe04eda`.
**For:** the lead agent of a new session (Sonnet) and the subagents it starts.
**Implements:** [build plan](../../QWIKLOG_BUILD_PLAN.md) section 8. **Rules of the books:** [`refinement/bookkeeping.md`](../../refinement/bookkeeping.md). If this plan and that specification disagree on accounting, stop and ask the owner.

---

## 0. Read this first

### 0.1 What Phase 1 delivers

Every bookkeeping operation in the specification posts correctly and reconciles: opening balances, split tenders, expenses, sales returns, supplier returns, stock counts and corrections, plus reports and a web page for each. Today a wrong entry is permanent and a shop cannot open with the stock it already holds.

**No language work.** These operations are entered through forms. Phase 3B teaches the entry graph to fill the same inputs later. Phase 1 makes **no Groq call**, live or in tests.

### 0.2 Reading order

1. `CLAUDE.md`, then build plan sections 1 to 6 and 8.
2. `refinement/bookkeeping.md`, all of it.
3. This plan, all of it. A subagent reads section 0, 3, 4, its own task and the files that task names.
4. `db/migrations/002_ledger.sql`, `004_settlements.sql`, `005_actor_roles.sql`.
5. `services/api/qwiklog/ledger/*.py`, `api_models.py`, `main.py`, `platform/manage.py`.
6. Web agents: `apps/web/AGENTS.md` and the guide it points to, before writing any Next.js code.

Do not read or edit `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.

### 0.3 Rules that apply to every agent

| Rule | Detail |
| --- | --- |
| Authorship | Single author on every commit, `i230657@isb.nu.edu.pk`. **Never** a `Co-authored-by` trailer, even if a tool reminder asks for one |
| Git | Commit locally on the branches in 0.5. **Do not push, open or merge a pull request until the owner says so** (gates in 6.3) |
| Money | Integer paisa. Quantities are decimal strings, `Fraction` or `Decimal` in Python. Never float |
| Who computes | PostgreSQL and Python compute amounts; the owner approves every posting. Web code shows what the API returns |
| Migrations | Never edit 001 to 008. 009 may be edited only until it merges into `main`; after that, add 010 |
| Fallbacks | Add none without reporting it. New ones go in the build plan's section 3 register (section 8 below lists the expected ones) |
| Language | No code interprets the user's words. Phase 1 touches `capture/` only for the one message in task P2 |
| Tests | Never call Groq, never read a real key. No task is done without its tests |
| Frozen research | `services/api/qwiklog/research/`, `research/` and `research/results/` do not change. The pilot output must stay identical |
| Secrets | Never commit `.env`, keys, `.local/`, `course-lectures/`, `PHASE_PROMPTS/` |
| Size of change | The smallest change that does the whole task. No options, settings or abstractions this plan does not name |

### 0.4 Environment traps (each has caused or would cause a wrong result)

1. **The main checkout is stale.** `/home/ahmed-laiq/code/Generative_AI_Project` is 17 commits behind `origin/main`. Fetch, and create worktrees from `origin/main`.
2. **The shared `.venv` imports the main checkout's code.** Its editable path is `/home/ahmed-laiq/code/Generative_AI_Project/services/api`. `pytest` overrides it, but `python -m qwiklog...`, `uvicorn` and the browser tests' server do not. In every worktree run:

   ```bash
   cd <worktree>; set -a; . ./.env; set +a
   export PYTHONPATH="$PWD/services/api"
   .venv/bin/python -c "import qwiklog; print(qwiklog.__file__)"   # must print a path in this worktree
   ```

3. **Do not apply 009 to the shared `qwiklog` database before it merges.** `migrate` refuses a file that changed after it was applied, and 009 drops a column that code on `main` reads. Do not run `make -C ops init-db` from a Phase 1 branch. Tests make their own databases; a manual try uses a throwaway database whose name starts `qwiklog_p1_`, dropped afterwards.
4. **The database must be running:** `make -C ops local-db` from the main checkout (the data directory is there). It was stopped when this plan was written.
5. **Ports 8765 and 3765 are fixed** for browser tests. One agent at a time runs `e2e`; the lead schedules it. `.next` is per worktree.
6. **A migration that inserts events and then alters tables** fails with "pending trigger events" unless `SET CONSTRAINTS ALL IMMEDIATE` runs in between (appendix A does this).
7. `node_modules` exists only in worktrees that installed it: `npm ci --prefix apps/web`.

### 0.5 Branches and worktrees

Create from `origin/main` under `.local/worktrees/`; copy `.env` and link `.venv` as the existing worktrees do.

| Branch | Worktree | Used by |
| --- | --- | --- |
| `phase-1/ledger` | `p1` | The lead. **Integration branch**: every task branch merges here after review |
| `phase-1/<task>` | `p1-db`, `p1-ledger`, `p1-a`, `p1-b`, `p1-web` | One subagent at a time each; branch from `phase-1/ledger` at the start of each task |

Remove a worktree only if it was made for Phase 1. Leave the existing ones (`db`, `fix`, `graph`, `web`) alone.

### 0.6 Kickoff prompt (the owner pastes this into the new session)

> You are the lead of Phase 1 (ledger completion) of Enterlogue. The plan is `/home/ahmed-laiq/code/Generative_AI_Project/docs/implementation/phases/phase-1-ledger.md`. Read it fully, starting with section 0, and follow it. I approve the decisions in section 2 as written (D1 to D5 approved by me on 2 December 2026). Start the local database with `make -C ops local-db` from `/home/ahmed-laiq/code/Generative_AI_Project`, then create your worktrees from `origin/main` as section 0.5 says. Use the team of subagents in section 6. Build on local branches. Do not push, open or merge pull requests until I say so. Stop at the gates in 6.3 and report.

---

## 1. Starting point (checked in the code on 2 December 2026)

| Area | Today | Consequence |
| --- | --- | --- |
| Event kinds | `purchase`, `sale`, `customer_receipt`, `supplier_payment` | Six to add |
| Accounts | `cash`, `inventory`, `receivable`, `payable`, `sales`, `cogs` | Nine to add |
| Opening cash | `shops.opening_cash_paisa`, read in `balances.py` and `reporting.py`, written by `manage.py` and `tests/platform/conftest.py` | Becomes an `opening` event; the column goes |
| Posting | `confirm()` in `ledger/posting.py` branches on settlement or merchandise | One handler per kind |
| Drafts | One event per draft (`UNIQUE (shop_id, draft_id)`); `draft_type: "settlement"` marks settlement drafts; merchandise drafts have no type | Kept |
| Sealing | `qwiklog_require_open_event` stops rows being added to a posted event | Kept; covers the new kinds unchanged |
| Cash check | Deferred trigger `ledger_cash_available` on `purchase` and `supplier_payment` | Generalised to every tender |
| Stock check | Python only, under the shop lock | A database guard is added |
| Open documents | Any event with `due_paisa > 0`; outstanding = due less the sum of its allocations | Kept |
| Statement | Built from `due_paisa` and `paid_paisa` | Rewritten from the journal |
| Ask | Reads `report_stock_moves`, `report_sale_lines` (only `kind = 'sale'`), `report_customer_entries` | `report_sale_lines` must subtract returns and reversals, or Ask gives wrong figures |
| Web | `ShopTools.tsx` (979 lines) holds catalogue, receipts, balances and questions | Split first |
| Tests | 510 backend tests and the browser tests pass on `main` | Baseline |

**Running at the same time:** Phase 3A (Stream B) edits `capture/`, `ai/gateway.py`, and later `Capture.tsx`. Phase 1 stays out of `capture/` and `ai/` (except P2's one message) and keeps its `Capture.tsx` edits small.

---

## 2. Decisions for the owner

The build plan settles most of the design. These are choices it leaves open. **Owner's answer, 2 December 2026: yes to D1 to D5 as recommended.** D6 to D10 stand as recommended unless the owner says otherwise. Everything put off here is recorded in the build plan: section 18 (open items), section 8 (out of scope), 2.2 and Phase 4 task 1.

| # | Question | Recommendation and reason |
| --- | --- | --- |
| D1 | Does Ask's "quantity sold" and "net sales" count returns? | **Net of returns and reversals**, and the answer says so ("Quantity sold, less returns"). Otherwise Ask and the profit report disagree on net sales. Gross and returned figures separately are Phase 4 |
| D2 | Expense categories | **A fixed list:** rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other. "other" needs a note. Owner-made categories are recorded for Phase 2.2 (build plan) |
| D3 | When may an entry be reversed? | **As the specification says:** never if a later entry that still stands moved the same product, or settled or returned against the same document, or if the reversal by itself would make a tender, stock or balance negative. The screen lists what stands in the way; the owner corrects those first, newest first, or posts a count, return or payment that describes what happened. Reversed entries no longer stand in the way |
| D4 | `shops.opening_cash_paisa` | **Dropped in 009** after each shop's amount becomes an `opening` event. Keeping it would leave two sources for one figure. Going back means restoring a backup |
| D5 | Who approved a migrated opening entry? | Nobody, so it is recorded under the **all-zero actor ID** with the words "Opening cash", not under the owner's name |
| D6 | Exchange (a return and a new sale posted together) | **Deferred, recorded in the build plan (section 18).** The build plan's task list does not include it. The owner posts a return and then a sale. Recorded in build plan section 18 |
| D7 | A supplier's credit above what was paid for those units | **Refused.** The credit for a line is at most that line's remaining net cost |
| D8 | Opening stock for a product that already moved, or an opening amount for a tender that already has one | **Refused**, with a pointer to a stock count or a correction. It would count the same goods twice |
| D9 | Value of surplus stock found in a count | **Typed or tapped by the owner.** The card offers the moving-average value when there is one and never fills it |
| D10 | Database guard against negative stock | **Added**, beside the tender guard. The build plan requires it only in the invariant test; one more deferred trigger makes it hold for any writer |

---

## 3. Design (this becomes ADR 002)

### 3.1 Event amounts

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

Also on events: `original_event_id` (required for the two returns and a reversal, forbidden otherwise), `replaces_event_id` (the event a replacement replaces), `reason`, `reference_date` (not after the business date, needs a reason).

A reversal carries its effect in its journal, lines and allocations, not in paid, due or credit.

### 3.2 Journal

Debits are positive. A posting's deltas sum to zero. Zero deltas are not written.

Accounts: `cash`, `bank`, `wallet` (tenders), `inventory`, `receivable`, `payable`, `opening_equity`, `sales`, `sales_returns`, `cogs`, `operating_expense` (with `category`), `shrinkage`, `count_gain`, `damage`, `purchase_return_variance`.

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

Tenders: at most one leg per tender per event, all of the sign in the table.

### 3.3 Lines

`ledger_lines` gains `original_line_no`, `condition`, `counted_quantity`, `expected_quantity`.

| Kind | Line |
| --- | --- |
| opening | quantity, `gross = net =` total cost, `unit_price =` cost ÷ quantity rounded half up (information only), stock +quantity, value +cost |
| sales_return | returned quantity, original unit price, `gross = net =` value returned, stock +quantity, value +restored cost, `original_line_no`, `condition` |
| damaged write-off | a second line directly after its return line: same product, quantity, `original_line_no` and condition; price and amounts 0; stock −quantity, value −the same cost |
| purchase_return | quantity, original unit price, `gross = net =` supplier credit for the line, stock −quantity, value −moving-average cost, `original_line_no` |
| stock_count | quantity = absolute difference, price and amounts 0, stock ±, value ±, counted and expected stored. Products that match get no line |
| reversal | copy of the original line (quantity, price, gross, discount, net) with stock and value negated, `original_line_no` = the original's `line_no` |
| expense, opening debt, settlements | no lines |

### 3.4 Return entitlements

For an original line with quantity `Q`, net `N` and issued cost `C`, with `r` already returned by standing returns and `q` returned now (`r + q ≤ Q`):

- net now = `round_half_up(N × (r + q) / Q)` − net already returned
- cost now = `round_half_up(C × (r + q) / Q)` − cost already restored

Use `round_paisa` from `review.py`. Reversed returns do not count. Several lines in one request may name the same original line (some resalable, some damaged): apply them in order, each seeing the one before.

A sales return's value reduces the sale's outstanding amount first; only the rest is refunded, and the refund tenders must sum to it exactly. A supplier return works the same way against the bill. The owner sees both parts before approving.

### 3.5 Allocations

`amount_paisa <> 0`. Outstanding = `due_paisa` − sum of allocations, for every document.

| Kind | Allocation |
| --- | --- |
| customer_receipt | positive, to a sale or a customer opening debt |
| supplier_payment | positive, to a purchase or a supplier opening debt |
| sales_return, purchase_return | positive, `credit_paisa`, to `original_event_id` only |
| reversal of a document | positive, its full `due_paisa`, to itself (closes it) |
| reversal of anything that allocated | negative copies of those allocations (reopens them) |

### 3.6 Corrections

- **A reversal is a draft of its own** (`draft_type: "reversal"`), with its own event.
- **A replacement is an ordinary draft of the original's kind**, created with the correction, pre-filled from the original's approved revision, and marked by `ledger_drafts.replaces_event_id` (set at insert; no update grant). It is edited in its usual card. On its own it cannot be confirmed (409).
- **Both are confirmed by one request** on the reversal draft: `{version, key, replacement: {draft_id, version}}`. Under the shop lock, the reversal posts first, then the replacement with key `<key>:replacement`, in one transaction.
- **Replay.** The same key returns the same receipt, including the replacement's. The same key with another draft, version or replacement is 409.
- **A replacement's preview** is computed inside `conn.transaction(force_rollback=True)` after really inserting the reversal, so stock and tenders are right. Checked on a throwaway database: the outer transaction stays usable.
- **Dependents** come from one SQL function, `qwiklog_dependents(shop, event, before_seq)`, used by the preview, the confirm and the validator. It returns later standing events (not reversals, not reversed) that (a) have a line of any product the event has a line of, or (b) allocate to, or return against, the event itself, a document it allocated to, or its `original_event_id`. The validator passes the reversal's own sequence number, so the replacement is not counted as a dependent.
- Refused: reversing a reversal, reversing twice (unique index), an event with dependents.

### 3.7 Validators and guards in the database

Deferred constraint triggers on `ledger_events`, one per kind. Each checks that the draft is posted at the current version, that the journal balances, and the tables above exactly: which accounts may appear, each account's total, `inventory` equal to the sum of line values, one leg per tender with the right sign summing to `paid_paisa`, the party, and that kinds without lines or allocations have none.

| Trigger function | Also checks |
| --- | --- |
| `qwiklog_check_posting` (replaced) | sale and purchase, tenders instead of cash |
| `qwiklog_check_settlement` (replaced) | exactly one tender leg; opening debts accepted as documents; party role |
| `qwiklog_check_opening` | no party: lines or tenders or both, no earlier movement of those products by a standing event, no other standing opening for those tenders. With party: no lines, right account for the role |
| `qwiklog_check_expense` | one `operating_expense` row, category in the list |
| `qwiklog_check_sales_return` | original is a posted standing sale of the same party; each line's product matches its original line; standing returns never exceed the line's quantity, net or cost, and equal them exactly when the quantity is fully returned; a damaged line has its write-off; `credit` = min(total, outstanding before) and one allocation of it |
| `qwiklog_check_purchase_return` | the same for a purchase, with credit per line at most its remaining net |
| `qwiklog_check_stock_count` | expected = the product's quantity before this event; counted − expected = the stock change; reason present; one line per product |
| `qwiklog_check_reversal` | reason present; original is not a reversal; journal, lines and allocations are exact inverses (3.5 for documents); no dependents before this event |
| replacement check (in a small trigger for `replaces_event_id IS NOT NULL`) | a reversal of that event exists with a lower sequence number, and the kinds match |

`qwiklog_check_allocation` (replaced, runs before each insert) enforces the sources, targets and signs of 3.5: a positive amount except when a reversal copies an allocation, and only a posted, earlier document of the same party. No allocation may take a document's outstanding amount below zero or above its `due_paisa`.

Guards for every event kind that can lower them, checked over running balances from the event's own sequence number onwards, as `qwiklog_check_cash_balance` does today (keep its sealed-drafts and out-of-order reasoning and comments):

- `ledger_tender_available` (replaces `ledger_cash_available`): no tender below zero.
- `ledger_stock_available`: for each product in the event, quantity and value never below zero, and value 0 when quantity is 0.

`qwiklog_lock_posting` requires read-committed isolation for **every** kind.

All new functions: `SET search_path = pg_catalog, pg_temp`, `REVOKE ALL ... FROM PUBLIC`, `EXECUTE` granted only where the application calls it (`qwiklog_dependents` to the writer). No new table, so no new row-level security policy. The reader gets `SELECT (original_event_id)` on events and nothing else.

### 3.8 Python structure

```
services/api/qwiklog/ledger/
  posting/__init__.py    HANDLERS, confirm(), insert_event()
  posting/base.py        Posting, stock_on_hand(), issue_cost(), tenders(), payments()
  posting/merchandise.py sale, purchase (moved from posting.py)
  posting/settlement.py  receipts and payments
  posting/opening.py     posting/expense.py     posting/stock_count.py
  posting/returns.py     sales_return, purchase_return
  posting/reversal.py    reversal and the replacement link
  entries.py             create_entry(), edit_entry(), effects()
  balances.py            lock_shop(), available(conn, shop) -> {"cash": n, "bank": n, "wallet": n}
  reports.py             profit, tender book, stock valuation, trial balance, event list
  drafts.py review.py reporting.py settlements.py statements.py   (as today, extended)
```

```python
@dataclass(frozen=True)
class Posting:
    kind: str
    total: int
    paid: int = 0
    due: int = 0
    credit: int = 0
    party_id: str | None = None
    lines: tuple[dict, ...] = ()               # ledger_lines columns
    journal: tuple[tuple, ...] = ()            # (account, delta_paisa, party_id, category)
    allocations: tuple[tuple[str, int], ...] = ()
    original_event_id: str | None = None
    reason: str | None = None
    reference_date: date | None = None

# each handler module:
def prepare(conn, shop_id, body: dict) -> tuple[list[str], Posting | None]: ...
```

`prepare` returns issues (sentences for the card) and the posting when it can be computed. It raises `Problem` only for malformed input or unknown IDs. **Preview and confirm call the same `prepare`.** `confirm()` does no accounting: it locks the shop, checks the key, loads the revision, calls the handler, refuses issues with 422, inserts the posting, marks the draft posted.

**Stored revision for the new kinds:** `{"draft_type": <kind>, "input": {...}, "preview": {...}}`. At confirm the posting is recomputed and compared with the stored preview (lines, journal, allocations). Any difference is 409 "The figures changed. Refresh the preview." Sale and purchase keep today's behaviour (the cost may change; the confirm checks stock). Settlements keep their own comparison.

**Draft text:** the owner's note, or a fixed label ("Stock count").

### 3.9 Payments on a sale or purchase

`payments: [{tender, amount_paisa}]`, optional. `paid_paisa` stays and is the total paid.

- Present: each tender at most once, amounts > 0, sum = `paid_paisa`, and `paid_source` must be absent. Otherwise an issue.
- Absent: all of `paid_paisa` is cash. The entry graph emits only `paid_paisa`, so `capture/` needs no change. This is a silent default and goes in the fallback register.

Receipts and supplier payments get one `tender`, default `cash` (also for drafts saved before the upgrade).

Availability: a purchase, payment, expense, refund or reversal may not take a tender below zero. Python gives a clear message; the guard enforces it.

### 3.10 API

All bodies extend `Body` (strict, no extra fields). Drafting needs `entry.draft`, confirming `ledger.post`, reading `shop.read`. A viewer can read every report.

| Route | Purpose |
| --- | --- |
| `POST /api/entries` | New draft of a new kind. Body is a union on `kind`. Returns an `EntryPreview` |
| `PUT /api/entries/{draft_id}` | `{version, entry}`; same kind only |
| `POST /api/events/{id}/correction` | `{reason, replace: bool}` → `{reversal: EntryPreview, replacement: draft or null}` |
| `POST /api/drafts/{id}/confirm` | As today, plus optional `replacement: {draft_id, version}` |
| `GET /api/events` | Paged list. Filters: `kind`, `account`, `category`, `product_id`, `party_id`, `start`, `end`. Newest first |
| `GET /api/events/{id}` | As today, plus `payments`, `journal`, `reason`, `reference_date`, `category`, `original_event_id`, `replaces_event_id`, `reversed_by`, `replaced_by`, `returnable` (for a sale or purchase: per line, remaining quantity) |
| `GET /api/parties/{id}/statement` | Adds `through`, `before`, `limit` |
| `GET /api/reports/profit?start&end` | 3.11 |
| `GET /api/reports/tenders/{tender}?start&end` | Opening balance, entries, closing balance, paged |
| `GET /api/reports/stock` | Per product: quantity, value, average cost; total |
| `GET /api/reports/trial-balance?through` | Per account; total must be 0 |
| `GET /api/summary` | Adds `bank_paisa`, `wallet_paisa`; `net_sales_paisa` and `cogs_paisa` net of returns and reversals; `recent` stays at 20 |

Entry inputs (`payments` items as in 3.9; every input may carry `reason` and `reference_date`):

| `kind` | Fields |
| --- | --- |
| `opening` | either `stock: [{product_id, quantity, cost_paisa}]` and `tenders: [{tender, amount_paisa}]`, at least one item in all; or `party_id, amount_paisa`. A stock line with no cost is an issue, not a refusal |
| `expense` | `category, amount_paisa, payments, note` |
| `sales_return` | `original_event_id, lines: [{original_line_no, quantity, condition}], payments` |
| `purchase_return` | `original_event_id, lines: [{original_line_no, quantity, credit_paisa}], payments` |
| `stock_count` | `reason, lines: [{product_id, counted_quantity, value_paisa?}]` (`value_paisa` for a surplus) |

`EntryPreview`: `id, version, kind, status, input, issues, total_paisa, effects`, where `effects` holds `stock: [{product_id, name, unit, before, change, after}]`, `tenders: [{tender, before, change, after}]`, `party: {id, name, before, change, after} | null`, `credit_paisa`, `refund_paisa`, `dependents: [{event_id, kind, business_date}]`, and for a count's surplus lines `average_value_paisa`. `effects()` computes it from the `Posting`, for every kind. The merchandise draft response gains `effects.stock`.

**Paging:** `?limit=` (default 50, at most 100) and `?before=<posting_seq>`; the response has `next` (a sequence number or null). Order is by `posting_seq` everywhere. Migrated opening events have sequence 0.

### 3.11 Profit report

| Line | From the journal, in the date range |
| --- | --- |
| Gross sales | −`sales` |
| Sales returns | `sales_returns` |
| **Net sales** | gross − returns |
| Cost of goods sold | `cogs` |
| **Gross profit** | net sales − cogs |
| Expenses, by category | `operating_expense` |
| Shrinkage, damage, purchase-return variance | their accounts |
| Count gains | −`count_gain` |
| **Operating profit** | gross profit − expenses − shrinkage − damage − variance + count gains |

Each line carries the filter for its `GET /api/events` drill-down. The response says the profit depends on the costs and expenses entered. A reversal counts on the day it was posted.

### 3.12 Out of scope

Exchanges (D6), backdating, unpaid expenses, advances and store credit, pack conversions, discarding drafts (2.5), taxes, expiry, owner-made categories, catalogue edits, Ask metrics beyond D1 (gross and returned figures separately: Phase 4 task 1), any language capture of the new kinds, hosting.

---

## 4. What already works and must stay working

- All 510 backend tests. Change an existing test only where this table says so, and say why in the commit.
- Replays by key, drafts saved before the upgrade, and settlement drafts without a tender.
- Saved-reply evaluation floors and the research pilot output.
- `report_stock_moves` and `report_customer_entries` are unchanged; `report_sale_lines` keeps its columns and types.

| Existing test | Why it changes |
| --- | --- |
| `tests/platform/test_settlement_upgrade.py` | Seeds with current code at schema 3 and confirms after migrating only 004 and 005. Build the old shop with raw SQL, and migrate to the latest before confirming |
| `tests/platform/conftest.py` | Inserts `opening_cash_paisa`. Call `qwiklog_post_opening_cash` or drop the amount if unused; teardown must also delete the event rows if it posts one |
| `tests/platform/test_settlement_constraints.py` | Raw sales have no stock (the new guard refuses them): the helper needs opening stock first. The trigger's name changes in one test |
| `tests/ledger/test_posting.py`, `test_settlements.py` | Exact receipt and statement dictionaries gain fields. `recent` now includes the opening event |
| `tests/system/test_shop.py`, `apps/web/e2e/*` | Assert an empty `recent` on a seeded shop, which now has its opening event. Assert the opening event instead |

---

## 5. Tasks

Every task ends with: its tests pass, the full backend suite passes, lint passes, a short report to the lead (what changed, what was run with its real output, anything skipped or doubtful).

### P0. Baseline and ADR 002 (lead)

- Create the worktrees. Run the full gate (6.4) on `origin/main` and record the numbers in the phase log, `docs/implementation/phases/phase-1-log.md`.
- Write `docs/decisions/002-ledger.md` from section 3 and the owner's answers to section 2.

### P1. Migration 009 (agent: database)

**Files:** `db/migrations/009_ledger_completion.sql`, `services/api/qwiklog/platform/manage.py` (seed, create_shop), `tests/platform/`, `db/README.md` (upgrade section).

1. Start from appendix A, which ran on a throwaway database over 001 to 008 with posted data.
2. Add the functions, triggers and guards of 3.7.
3. `seed()` posts PKR 1,000 through `qwiklog_post_opening_cash` only when it created the shop (re-running must not post twice). `create_shop()` posts nothing.
4. `payload_hash` for an opening posted by the SQL function is the marker `migration-009`, because `confirm()`'s digest is computed over Python's JSON text. Document it in ADR 002.

**Tests** (`tests/platform/test_ledger_constraints.py`, raw inserts as the writer, following `test_settlement_constraints.py`):

- For every kind: one valid posting commits.
- For every kind, refused and with no effect: unbalanced journal; wrong account; wrong tender sign; amounts that break 3.1; missing or foreign party; unsealed draft; extra line or allocation where none belongs.
- Tender guard per tender; stock guard (quantity, value, value left at zero quantity); both with an out-of-order sequence in one transaction.
- Returns: over-quantity, over-net, over-cost, exact full recovery, wrong original line, reversed original, credit not taken first.
- Reversal: not an exact inverse (journal, line, allocation, category), second reversal, reversal of a reversal, dependents present, dependents that were themselves reversed.
- Replacement without a reversal, or of another kind.
- A viewer's credential, another shop's IDs, and repeatable-read isolation are refused.
- **Upgrade test:** schema 8 with opening cash, a purchase, a sale and a receipt; migrate; cash, stock, statements and trial balance are unchanged, the opening event has sequence 0 and the earliest business date, and a pre-upgrade unposted draft still confirms. Also a shop with opening cash and no events, and one with neither.

**Exit:** those pass, and the migration applies on a fresh database and on schema 8 with data.

### P2. Posting handlers, tenders, settlements (agent: ledger core)

**Files:** `ledger/posting/`, `ledger/balances.py`, `drafts.py`, `review.py`, `settlements.py`, `statements.py` (journal-based), `reporting.py`, `entries.py`, `api_models.py` (every input and preview model in 3.10, at once, so later tasks do not collide), `main.py`, the one message in `capture/guard.py`.

1. **First commit:** move `posting.py` into the package with no behaviour change. All tests pass untouched.
2. Handlers for sale, purchase and settlement; `Posting`, `insert_event`, shared helpers.
3. Payments (3.9), tender on settlements, `available()` per tender.
4. `POST` and `PUT /api/entries`, `effects()`, stored preview and its comparison. Each unbuilt kind is absent from `HANDLERS`, and the route answers 422 for it.
5. `lock_revision` takes the expected draft type, so no editor can open another kind's draft.
6. Statement from the journal, with `through`, `before`, `limit`; a document's outstanding amount as at the cutoff.
7. `reason` and `reference_date` on merchandise drafts (added to `FIELDS`).
8. `capture/guard.py`: "Only cash can be recorded: enter the cash amount, or 0." is no longer true. New wording: "Your words mention a digital or bank payment. Enter how much was paid and how." Logic unchanged. Re-score saved replies.

**Tests:** split cash, bank and wallet on a sale and a purchase; wrong sum, duplicate tender, zero leg, unknown tender; insufficient bank while cash is enough; receipts and payments per tender; a pre-upgrade draft without `payments` or `tender`; preview equals posting; stale preview refused; concurrent confirmations (existing pattern); statement cutoff and paging with correct running balances.

### P3. Opening and expenses (agent: kinds A)

**Files:** `posting/opening.py`, `posting/expense.py`, `tests/ledger/test_opening.py`, `test_expense.py`.

Opening stock, tenders, customer and supplier debts (3.2, 3.3, D8); settle an opening debt with a payment; a stock line without a cost blocks approval. Expenses per D2, split tenders, not enough money, "other" without a note.

### P4. Returns (agent: kinds B)

**Files:** `posting/returns.py`, `tests/ledger/test_returns.py`.

3.4 in full. Tests: the sugar numbers; several partial returns recovering exact totals with awkward rounding (for example 7 units, net 1,000, cost 333); damaged and resalable from one line in one return; credit then refund; refund tenders that do not match; more than entitled; an anonymous cash sale; a discounted multi-line invoice; a supplier return with variance both ways, more than on hand, more than received, credit above entitlement; two competing returns for the last unit; a return against a reversed sale.

### P5. Stock counts (agent: kinds A, after P3)

**Files:** `posting/stock_count.py`, `tests/ledger/test_stock_count.py`.

Shortage, surplus with and without current value, several products, nothing differs (an issue, nothing posts), a sale between preview and confirm (409), counted zero, missing reason, missing surplus value.

### P6. Reports (agent: kinds B, after P4; may start with the SQL after P1)

**Files:** `ledger/reports.py`, `main.py` routes, `reporting/answer.py` (D1 label), `tests/ledger/test_reports.py`.

Tests: every figure against a hand-computed book; date edges; drill-down events sum to the line; paging visits every event once, also while new ones post; trial balance zero at any `through`; stock total equals the inventory account; Ask's net sales equals the report's; another shop's data never appears.

### P7. Corrections (agent: ledger core, after P3 to P5)

**Files:** `posting/reversal.py`, `entries.py`, `posting/__init__.py` (two-part confirm), `main.py`, `tests/ledger/test_corrections.py`.

Tests: reverse each kind; reverse and replace each kind; dependents listed and refused, then allowed after reversing them newest first; a fully settled sale; a migrated opening entry; a replacement confirmed alone (409); a stale reversal or replacement version; replay, replay with another replacement, lost response; a replacement that fails (for example not enough stock) leaves no reversal either; two corrections of one event at once; a tender that would go negative.

### W1. Split `ShopTools.tsx` (agent: web, alongside P1)

Move code only: `Catalogue.tsx`, `Balances.tsx`, `Receipt.tsx`, `Questions.tsx`, shared `errorMessage`. No behaviour change; browser tests pass untouched. Delete `ShopTools.tsx`.

### W2. Entry forms and review (agent: web, after P2's contracts)

- `lib/api.ts`: types for 3.10, labels for every kind.
- `useApproval` hook and `EntryReview.tsx`: preview, issues, **"Stock will change by"**, money and party before and after, confirm. The same lost-reply rules as `PaymentReview.tsx` (save before sending, lock, retry with the same key, clear on 404, 409 or 422). Leave the two existing confirm implementations as they are.
- "Other entries" page: opening balances, expense, stock count.
- `Capture.tsx`: bank and wallet rows beside cash, stock change. If a non-cash row exists, send `payments` and clear `paidSource`. A spoken amount still belongs to the cash field.
- `PaymentReview.tsx`: tender choice.

### W3. Receipts, returns, corrections, reports (agent: web, after W2, P4, P6, P7)

- Receipt shows every kind, its payments, reason, links both ways (original, reversal, replacement), and has "Return items" (sale, purchase) and "Correct this entry", each shown only to someone who can post.
- Correction: reason, reverse only or reverse and replace; the replacement opens in its usual card; one approval for both; dependents listed as receipt links.
- Reports page: profit, tender book, stock valuation, trial balance, all entries (paged). Every figure opens its events.
- Statements: cutoff date and paging. Balances: bank and wallet.

Web rules: keyboard and screen-reader labels as in the existing components, no new dependency, no money arithmetic beyond what `lineAmount` already does. Show only what the API returned.

**Browser tests** (`apps/web/e2e/`): opening to first sale on a shop with nothing; split payment; expense; count; return with refund; correction with replacement; lost reply on a new-kind approval; viewer cannot draft but can read reports; report drill-down. Each asserts the API's figures as well as the page.

### P8. Acceptance (agent: verifier, fresh, did not build any task)

**Files:** `tests/system/test_phase1_acceptance.py`, `tests/ledger/test_invariants.py`.

1. Sugar fixture, refund branch, correction branch and milk fixture, through HTTP on fresh shops, checking **every row** of the specification's table and the replays.
2. **Invariants:** fixed seeds, at least 5 runs of 60 random valid and invalid operations across all kinds, including returns, reversals and replacements. After each: trial balance 0; no negative tender, stock quantity or value; inventory account = stock value per product sum; receivable and payable per party = open documents; a refused operation changed no row in the five ledger tables. Prove the test can fail: break one handler locally, see it fail, restore.
3. An adversarial read of 009 and the handlers against section 3, reported as findings. The verifier does not fix code.

### P9. Close (lead)

- Real-backend pass in a browser through the main workflows, with screenshots kept outside git.
- Code review of the whole diff; fix real findings.
- README, `db/README.md`, ADR 002, phase log; build plan sections 1, 3 (register), 6, 8 (ticks), 16, 17, 18, 19 and its PDF; stale notices where this phase outdates a document.

---

## 6. Running the team

### 6.1 Waves

| Wave | Work | Who | Starts when |
| --- | --- | --- | --- |
| 0 | P0 | Lead | Owner approves |
| 1 | **P1** and **W1** in parallel | Database; web | P0 done |
| 2 | **P2** | Ledger core | P1 merged into the integration branch |
| 3 | **P3 then P5**; **P4 then P6**; **W2** in parallel | Kinds A; kinds B; web | P2 merged |
| 4 | **P7** | Ledger core | P3, P4, P5 merged |
| 5 | **W3** | Web | P6, P7, W2 merged |
| 6 | **P8** | Verifier | all merged |
| 7 | P9 | Lead | P8 clean |

At most three agents at once. Do not split further: the tasks share `api_models.py`, `main.py` and the posting package.

### 6.2 Shared files

| File | Rule |
| --- | --- |
| `009_ledger_completion.sql` | Database agent owns it. Others report a defect to the lead, who resumes that agent |
| `api_models.py`, `main.py` | P2 writes all entry models and generic routes. Later tasks add only their own route |
| `posting/__init__.py` | Each kind adds one import and one `HANDLERS` line. P7 alone changes `confirm()` |
| `lib/api.ts` | Web agent only |
| `capture/`, `ai/`, `research/` | Nobody, except P2's message |

### 6.3 Gates (stop and report to the owner)

1. **Before P1:** decisions in section 2 answered, ADR 002 written.
2. **After wave 2:** 009, posting core and the split are done. This is the first point worth a pull request. Report what is ready; push only if told.
3. **After wave 4:** all backend kinds and corrections.
4. **After P9:** everything. Merging is the owner's decision. Before it, the owner should take a copy of the `qwiklog` database (`pg_dump`), because 009 drops a column (D4).

Also stop if: a specification question has no answer here; a test on `main` fails before any change; a fixture's numbers cannot be met; the plan's schema proves wrong in a way that changes section 3.

### 6.4 Full gate

```bash
cd <worktree>; set -a; . ./.env; set +a; export PYTHONPATH="$PWD/services/api"
.venv/bin/python -m pytest --rootdir=. -c services/api/pyproject.toml tests
.venv/bin/ruff check --config services/api/pyproject.toml services tests research scripts evals
.venv/bin/python -m research.pilot | diff research/results/dev-pilot-1-offline.json -
npm test --prefix apps/web && npm run typecheck --prefix apps/web && npm run build --prefix apps/web
CHROME_BIN=$(command -v google-chrome) npm run e2e --prefix apps/web      # one agent at a time
scripts/check_commits.sh origin/main
```

A skipped database test is a failure: start PostgreSQL. Report real counts.

### 6.5 What each subagent prompt contains

1. Its worktree path and branch; "read sections 0, 3, 4 and task X of the plan", with the plan's path.
2. The files it may change, and those it may not.
3. "Write the failing test first for each rule you implement. Keep the existing code's style. Add nothing the task does not name."
4. "Run the suite yourself and paste the last lines. If something cannot be made to work, say so; do not weaken a test or a check."
5. The authorship rule and "do not push".

The lead reads each diff against section 3 before merging, reruns the suite on the integration branch after every merge, and records the result in the phase log. A task that fails review goes back to the same agent.

---

## 7. Risks

| Risk | Handling |
| --- | --- |
| A wrong validator passes wrong books | Raw-insert tests per rule (P1), a verifier who built nothing (P8), the invariant test |
| Migration damages existing shops | Upgrade test with data; backup before applying (gate 4); balances compared before and after |
| The handler refactor changes behaviour | Move-only commit first, tests untouched |
| Collision with Phase 3A | 6.2; `payments` optional; merge `origin/main` into the integration branch at each gate and rerun the gate |
| Corrections feel too strict (D3) | Dependents are listed with links. Revisit with real use |
| Running-balance triggers get slow on long histories | Same shape as today's cash check. Mark with a `shortcut:` comment; revisit with the release work |
| CI minutes on a private repository | Push only at gates |

## 8. Fallback register entries to add

| Fallback | Where | Why |
| --- | --- | --- |
| A sale or purchase with no `payments` list: everything paid is cash | `ledger/review.py` | The entry graph reports cash only; drafts saved before the upgrade |
| A receipt or supplier payment with no tender is cash | `api_models.py`, `ledger/settlements.py` | Drafts saved before the upgrade, and API callers that do not choose |
| Opening cash from before 009 is recorded under the all-zero actor | Migration 009 | No person approved it |

Anything else an agent adds is reported and listed, or removed.

## 9. Exit checks

- [ ] Sugar fixture, refund branch, correction branch and milk fixture pass through HTTP, every row.
- [ ] The invariant test passes on all seeds, and was seen to fail on a broken handler.
- [ ] Every kind has constraint tests by raw insert, and a browser test or a listed reason for not having one.
- [ ] The upgrade from schema 8 with data keeps every balance.
- [ ] Ask's figures equal the reports' for the same period.
- [ ] Full gate passes on the integration branch after merging `origin/main`; pilot output identical; evaluation floors hold.
- [ ] ADR 002, README, `db/README.md`, build plan (with register and PDF) and phase log are current.
- [ ] No Groq call was made. No co-author on any commit.

---

## Appendix A. Structural SQL that has been run

Run on 2 December 2026 on a throwaway database (PostgreSQL, schema 8, one shop with PKR 1,000 opening cash, a purchase and a credit sale). Confirmed: the constraint names are the real ones; the migration applies in one transaction; cash is unchanged at PKR 995; the opening event gets sequence 0; the reader can read the new view; the view's column types are accepted by `CREATE OR REPLACE`.

**Not yet exercised:** the view's return and reversal branches, and everything in 3.7 (not written here). Category values (D2) and comments still to be added.

```sql
ALTER TABLE public.ledger_events
    DROP CONSTRAINT ledger_events_kind_check,
    DROP CONSTRAINT ledger_events_check,          -- due = total - paid; check1 (due needs a party) stays
    ADD CONSTRAINT ledger_events_kind_check CHECK (kind IN ('purchase','sale','customer_receipt',
        'supplier_payment','opening','expense','sales_return','purchase_return','stock_count','reversal')),
    ADD COLUMN credit_paisa bigint NOT NULL DEFAULT 0 CHECK (credit_paisa >= 0),
    ADD COLUMN original_event_id uuid,
    ADD COLUMN replaces_event_id uuid,
    ADD COLUMN reason text CHECK (btrim(reason) <> '' AND length(reason) <= 500),
    ADD COLUMN reference_date date,
    ADD FOREIGN KEY (shop_id, original_event_id) REFERENCES public.ledger_events(shop_id, id),
    ADD FOREIGN KEY (shop_id, replaces_event_id) REFERENCES public.ledger_events(shop_id, id),
    ADD CONSTRAINT ledger_events_amounts CHECK (CASE
        WHEN kind IN ('sale','purchase') THEN total_paisa = paid_paisa + due_paisa AND credit_paisa = 0
        WHEN kind IN ('customer_receipt','supplier_payment')
            THEN total_paisa = paid_paisa AND due_paisa = 0 AND credit_paisa = 0
        WHEN kind = 'opening' THEN paid_paisa = 0 AND credit_paisa = 0
            AND due_paisa = CASE WHEN party_id IS NULL THEN 0 ELSE total_paisa END
        WHEN kind = 'expense' THEN total_paisa = paid_paisa AND total_paisa > 0 AND due_paisa = 0
            AND credit_paisa = 0 AND party_id IS NULL
        WHEN kind IN ('sales_return','purchase_return')
            THEN total_paisa = paid_paisa + credit_paisa AND due_paisa = 0
        ELSE paid_paisa = 0 AND due_paisa = 0 AND credit_paisa = 0 END),
    ADD CONSTRAINT ledger_events_original CHECK (
        (kind IN ('sales_return','purchase_return','reversal')) = (original_event_id IS NOT NULL)),
    ADD CONSTRAINT ledger_events_reference CHECK (
        reference_date IS NULL OR (reference_date <= business_date AND reason IS NOT NULL));
CREATE UNIQUE INDEX ledger_events_one_reversal
    ON public.ledger_events (shop_id, original_event_id) WHERE kind = 'reversal';
CREATE UNIQUE INDEX ledger_events_one_replacement ON public.ledger_events (shop_id, replaces_event_id);

ALTER TABLE public.ledger_lines
    ADD COLUMN original_line_no integer,
    ADD COLUMN condition text CHECK (condition IN ('resalable','damaged')),
    ADD COLUMN counted_quantity numeric(18,6),
    ADD COLUMN expected_quantity numeric(18,6);

ALTER TABLE public.ledger_journal
    DROP CONSTRAINT ledger_journal_account_check,
    ADD COLUMN category text,
    ADD CONSTRAINT ledger_journal_account_check CHECK (account IN ('cash','bank','wallet','inventory',
        'receivable','payable','sales','cogs','opening_equity','sales_returns','operating_expense',
        'shrinkage','count_gain','damage','purchase_return_variance')),
    ADD CONSTRAINT ledger_journal_category CHECK ((account = 'operating_expense') = (category IS NOT NULL));

ALTER TABLE public.ledger_allocations
    DROP CONSTRAINT ledger_allocations_amount_paisa_check,
    ADD CONSTRAINT ledger_allocations_amount_paisa_check CHECK (amount_paisa <> 0);

ALTER TABLE public.ledger_drafts
    ADD COLUMN replaces_event_id uuid,
    ADD FOREIGN KEY (shop_id, replaces_event_id) REFERENCES public.ledger_events(shop_id, id);

CREATE OR REPLACE VIEW public.report_sale_lines WITH (security_invoker = true) AS
SELECT e.shop_id, e.id AS event_id, e.business_date, l.product_id,
       (CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.quantity
             ELSE -l.quantity END)::numeric(18,6) AS quantity,       -- the cast is required
       CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.net_paisa ELSE -l.net_paisa END AS net_paisa
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id, l.event_id) = (e.shop_id, e.id)
LEFT JOIN public.ledger_events o ON e.kind = 'reversal' AND (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE e.kind = 'sale'
   OR (e.kind = 'sales_return' AND l.stock_delta > 0)                 -- not the damaged write-off
   OR (e.kind = 'reversal' AND (o.kind = 'sale' OR (o.kind = 'sales_return' AND l.stock_delta < 0)));
GRANT SELECT (original_event_id) ON public.ledger_events TO qwiklog_reader;

CREATE FUNCTION public.qwiklog_post_opening_cash(p_shop uuid, p_actor uuid, p_paisa bigint, p_date date, p_seq bigint)
RETURNS uuid LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d uuid := gen_random_uuid();
    e uuid := gen_random_uuid();
    payload jsonb := jsonb_build_object('draft_type', 'opening', 'input', jsonb_build_object(
        'kind', 'opening', 'stock', '[]'::jsonb,
        'tenders', jsonb_build_array(jsonb_build_object('tender', 'cash', 'amount_paisa', p_paisa))));
BEGIN
    INSERT INTO public.ledger_drafts (shop_id, id, text, actor_id) VALUES (p_shop, d, 'Opening cash', p_actor);
    INSERT INTO public.ledger_revisions (shop_id, draft_id, version, payload, actor_id)
        VALUES (p_shop, d, 1, payload, p_actor);
    IF p_seq IS NULL THEN                                             -- seeding a new shop
        INSERT INTO public.ledger_events (shop_id, id, draft_id, draft_version, idempotency_key, payload_hash,
            actor_id, kind, total_paisa, due_paisa, paid_paisa, business_date)
        VALUES (p_shop, e, d, 1, 'opening-cash', 'migration-009', p_actor, 'opening', p_paisa, 0, 0, p_date);
    ELSE                                                              -- an existing shop: before everything
        INSERT INTO public.ledger_events (shop_id, id, draft_id, draft_version, idempotency_key, payload_hash,
            actor_id, kind, total_paisa, due_paisa, paid_paisa, business_date, posting_seq)
        OVERRIDING SYSTEM VALUE
        VALUES (p_shop, e, d, 1, 'opening-cash', 'migration-009', p_actor, 'opening', p_paisa, 0, 0, p_date, p_seq);
    END IF;
    INSERT INTO public.ledger_journal (shop_id, event_id, line_no, account, delta_paisa)
        VALUES (p_shop, e, 1, 'cash', p_paisa), (p_shop, e, 2, 'opening_equity', -p_paisa);
    UPDATE public.ledger_drafts SET status = 'posted' WHERE (shop_id, id) = (p_shop, d);
    RETURN e;
END
$$;
REVOKE ALL ON FUNCTION public.qwiklog_post_opening_cash(uuid, uuid, bigint, date, bigint) FROM PUBLIC;

-- ... validators and guards (3.7) go here, before the data step, so the migrated events are checked ...

DO $$
DECLARE s record;
BEGIN
    FOR s IN SELECT sh.id, sh.opening_cash_paisa AS paisa,
                    (SELECT min(business_date) FROM public.ledger_events e WHERE e.shop_id = sh.id) AS first_day
             FROM public.shops sh WHERE sh.opening_cash_paisa > 0
    LOOP
        PERFORM public.qwiklog_post_opening_cash(s.id, '00000000-0000-0000-0000-000000000000', s.paisa,
            coalesce(s.first_day, (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date), 0);
    END LOOP;
END
$$;
SET CONSTRAINTS ALL IMMEDIATE;    -- or the next line fails: pending trigger events
ALTER TABLE public.shops DROP COLUMN opening_cash_paisa;
```

Two traps in the data step: the sequence-0 event is checked by the opening validator (its "no earlier movement" rule passes, since nothing is earlier), and the tender guard must not be re-run for old events.
