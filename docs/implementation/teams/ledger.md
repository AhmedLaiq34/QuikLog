# Ledger implementation log · 27 November 2026

The purchase and sale workflow passed 17 PostgreSQL regression cases. A separate check of the stored ledger reproduced the handoff fixture. Buying ten bottles for PKR 100 each with PKR 1,000 cash and selling two on credit at PKR 150 each left eight bottles, zero cash, PKR 300 receivable and PKR 200 cost of goods sold. [Acceptance targets](../PLAN.md)

## Ownership and decisions

| Owner | Responsibility |
| --- | --- |
| Ledger lead | Implement draft creation, validation and revisions. Took over confirmation from the posting worker. Coordinate interfaces with capture, platform and the HTTP layer. |
| Ledger storage worker | Own the ledger migration, tenant-scoped records, security-invoker reporting views and shop summary. |
| Ledger posting worker | Initially assigned confirmation, including version, stock and tender checks, moving weighted-average cost, balanced entries and replay. |
| Ledger tests worker | Exercise review, retries, stale revisions, insufficient stock or cash, concurrent confirmations and tenant isolation. |
| Ledger logger | Maintain this handoff and relay evidence to the ledger lead and master logger. |

The orchestrator and ledger lead agreed to use integer paisa, decimal quantity strings and the Asia/Karachi business date. The API authenticates the shop and actor and owns the transaction. The shop's opening cash is an input backed by opening equity.

## Delivery evidence

The ledger lead implemented original-text retention and append-only draft revisions in `services/api/qwiklog/ledger/drafts.py`. A stale edit or an edit to a posted draft returns a conflict. Omitting the issues field during an edit carries forward the previous review blockers. In `review.py`, each extended line price rounds half up to whole paisa. Invoice discounts are distributed in proportion to gross line amounts by largest remainder, with line order breaking ties.

The ledger lead took over confirmation at 20:16 PKT and implemented `services/api/qwiklog/ledger/posting.py`. A transaction-scoped lock serializes confirmations per shop before checking cash and stock. Platform explicitly selects READ COMMITTED for writer transactions, so a waiting confirmation sees the preceding commit after it acquires the lock. The platform team verified this with a connection configured to default to repeatable read. Sales issue stock at moving weighted-average cost, rounded half up to whole paisa. Confirmation records the actor, revision and payload hash. A retry with the same shop, key, draft and revision returns the original receipt. Reusing the key for another draft or revision returns a conflict.

The storage worker added `db/migrations/002_ledger.sql`, including tables for drafts, revisions, events, lines and journal entries. At commit, a deferred check reconciles each event's line and journal totals. Three security-invoker views expose signed stock movements, positive sale quantities and customer balance changes. In `services/api/qwiklog/ledger/reporting.py`, one SQL statement reads balances, quantities and the 20 most recently posted receipts from one snapshot.

The ledger lead added the shop-scoped `receipt_detail` lookup in `reporting.py` and exported it from the ledger package. A posted receipt shows the party, line items, discounts, amount paid and balance due. The orchestrator added `db/migrations/003_voice_source.sql` and the optional `original_transcript` draft argument so the receipt can show the original voice transcript alongside the owner's corrected entry.

The tests worker added `tests/ledger/conftest.py` and `tests/ledger/test_posting.py`. The fixtures create a temporary PostgreSQL database per module and independent shops per test. Service calls use writer and reader accounts.

## Verification

| Owner | Command and environment | Result |
| --- | --- | --- |
| Storage worker | On isolated PostgreSQL 16.16, ran `.venv/bin/python -m qwiklog.platform.manage` with `provision`, `migrate`, `migrate`, then `seed`. | All succeeded. The second migration made no changes. |
| Storage worker | `source /tmp/qwiklog-ledger-storage.nAI6Vx/env && .venv/bin/python /tmp/qwiklog-ledger-storage.nAI6Vx/check.py` (temporary direct-SQL fixture) | Writer posted ten bottles at PKR 100 and a two-bottle credit sale at PKR 150 each. Summary yielded eight bottles, zero cash, PKR 800 inventory, PKR 200 cost of goods sold, PKR 300 receivable and PKR 300 sales. Appending a late fact failed. A one-paisa discrepancy rolled back. Reader queried all three views and a spoofed shop context returned zero rows. |
| Tests worker | `.venv/bin/python -m compileall -q tests/ledger` | Passed. |
| Ledger lead | `set -a && . .env && .venv/bin/python -m pytest tests/ledger -q` on PostgreSQL 16.16 | 16 passed in 4.38 seconds. The cases exercise revision checks, issue retention, receipt replay and key conflict, fractional quantities, discounts and final stock cost, insufficient cash, overdrawn stock, concurrent sales of the last unit and shop isolation. |
| Tests worker | `set -a; source .env; set +a; .venv/bin/python -m pytest -q tests/ledger` on PostgreSQL 16.16 | All 16 cases passed in 4.45 seconds. Simultaneous confirmations with one key returned the same event. Concurrent sales of the last unit produced one posting and one refusal. Cross-shop product and supplier references and customer/supplier role mismatches on both transaction types blocked posting. A second shop saw zero matching rows in all three reporting views. |
| Ledger lead, after receipt detail | `set -a && . ./.env && set +a && .venv/bin/python -m pytest -q tests/ledger` | All 17 cases passed in 4.59 seconds. The receipt test checked the corrected text, original transcript and posted amounts. Looking up another shop’s real receipt returned the same 404 as an unknown ID. |

To rerun the suite, provision the PostgreSQL cluster and configure the writer, reader and migrator connection strings in `.env`. The migrator needs permission to create the temporary test database.

## Later scope

Subsequent increments add customer payment receipts, supplier settlements, document allocations, original-cost returns, expenses, stock counts, reversals and replacements. The full PKR 10 profit fixture belongs to that lifecycle work. [Delivery sequence](../PLAN.md)
