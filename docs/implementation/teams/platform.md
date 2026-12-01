> **Stale, marked 2 December 2026.** Written 27 November 2026; newer changes have since made it out of date. It is a stream report from the first increment, before Phase 0, the Groq gateway, the removal of offline mode and the entry graph. For the current state, see [the build plan](../../../QWIKLOG_BUILD_PLAN.md).

# Platform implementation log · 27 November 2026

The platform team verified repeatable setup and credential-bound shop isolation on PostgreSQL 16.16. All 16 platform integration tests passed on the root team's PostgreSQL 16 instance. [Implementation plan](../PLAN.md)

## Decisions

| Owner | Decision | Reason |
| --- | --- | --- |
| Platform lead | Migration 001 grants separate writer and reader roles. The migration credential handles setup. | The API can open a reader connection for questions and a writer connection for catalogue changes and posting. |
| Platform lead and schema worker | Authenticate bearer tokens against privately stored hashes. Force row-level security on shops, products and parties. Each policy checks the transaction's shop ID and token digest against the credential record. | Changing the shop setting alone cannot authorize access to another shop. [Migration 001](../../../db/migrations/001_platform.sql) |
| Platform lead | Provide command-line provisioning, ordered migrations and a repeatable demo seed. Exercise isolation with two fictional shops. | A developer can initialize a clean database and check the shop boundary locally. |
| Platform lead | Each reader operation uses a repeatable-read, read-only transaction with a five-second statement timeout. Both session types enforce the expected runtime role and use the Asia/Karachi time zone. | A report reads one consistent snapshot and has a bounded query time. [Session factory](../../../services/api/qwiklog/platform/db.py) |
| Ledger and platform leads | Open writer sessions with explicit `READ COMMITTED, READ WRITE` settings. | After waiting for the shop lock, a posting transaction can read the stock and cash balances committed by the preceding writer. [Session factory](../../../services/api/qwiklog/platform/db.py) |
| Capture team and platform setup worker | Add Urdu aliases for milk (دودھ), Aslam (اسلم) and Noor (نور) to newly seeded shops. Preserve existing catalogue aliases when the seed runs again. | Urdu-script input can resolve against the demo catalogue, and operators retain their existing vocabulary. [Seed](../../../services/api/qwiklog/platform/manage.py) |
| Platform lead | Validate catalogue names, units, aliases, integer paisa and customer or supplier roles. A duplicate product name within a shop, or a duplicate party name within its shop and role, returns HTTP 409. | Operators can identify conflicting catalogue entries before posting. [Catalogue](../../../services/api/qwiklog/platform/catalog.py) |

## Implementation and verification

The setup worker added a transaction-level advisory lock for provisioning, migration and seeding. The migration command records a SHA-256 digest for each applied file and rejects changes to the applied history. The seed uses stable record IDs and faults if the requested token already belongs to another shop or actor. [Setup CLI](../../../services/api/qwiklog/platform/manage.py)

After an interruption, the platform lead resumed the module handoff. The schema, setup and test workers reported the following results.

| Owner | Check | Observed outcome |
| --- | --- | --- |
| Setup worker | Run `python -m qwiklog.platform.manage provision`, `migrate` and `seed` twice each, then seed a second shop. | The first migration applied 001 and 002. The second reported “Migrations up to date.” Database counts after seeding were two shops, two credentials, two products and four parties. A separate trial with an edited copy of an applied migration was rejected. |
| Schema and setup workers | Check role privileges, authentication, case-insensitive catalogue names and shop-scoped reads on PostgreSQL 16.16. | A reader without tenant context saw zero rows. A reader authenticated for shop A saw A's rows. Setting its shop ID to B exposed zero rows. The reader's product and customer term views respected shop scope and excluded suppliers from customer terms. |
| Test worker | Run the platform integration suite on the root-provisioned PostgreSQL 16 instance. | 16 tests passed in 1.51 seconds, covering credentials, reader write rejection, creation and rollback, cross-shop reads and inserts, and reporting terms. [Tests and fixtures](../../../tests/platform/) |
| Platform lead | Rerun the migration and authenticate the seeded shop through the reader session. | The migration was up to date. The connection reported `qwiklog_reader`, repeatable read, read-only mode and a five-second statement timeout. The catalogue contained Full Cream Milk 1 L, customer Aslam and supplier Noor. |
| Platform lead | Start a PostgreSQL 16 writer session with `PGOPTIONS` setting the default transaction isolation to repeatable read. | The writer transaction reported read committed. |
| Setup worker | Seed a new shop with the Urdu aliases and rerun the seed against an existing catalogue. | The new shop contained all three aliases. The existing shop retained its prior alias lists. |
| Platform team | Try a valid and an invalid SCRAM password for each PostgreSQL runtime login. | Both reader and writer accepted their valid passwords and rejected the invalid passwords. |

These checks cover the local PostgreSQL deployment. The integration plan assigns HTTP and browser acceptance to the orchestrator.

## Second increment · Customer receipts and supplier payments · 27 November 2026

The platform lead owns migration 004 and the database constraint tests. Existing credit sales and purchases must remain available as allocation targets after upgrade. The bookkeeping annex requires each cash instalment to identify which documents it settles. [Increment plan](../PLAN.md#second-increment--customer-receipts-and-supplier-payments) · [Posting contracts](../../../refinement/bookkeeping.md#posting-contracts)

| Platform lead decision | Reason |
| --- | --- |
| Give each allocation a primary key covering the shop, payment event and original document. Include the shop in both event foreign keys. | A payment can allocate once to each of several documents. Both ends of every allocation must belong to the same shop. |
| Accept allocation inserts only while the payment draft is open, and make posted allocations immutable. | A later write cannot change the documents shown on a confirmed receipt. |
| Use the same per-shop posting lock for settlements and merchandise. | Concurrent posts must see the preceding writer’s cash and outstanding debt before committing a payment. |
| Use a separate deferred validator for settlement events and retain the original merchandise invariants. | The database can check the completed payment journal and its allocations at transaction end while sales and purchases still have to reconcile their lines, stock and journal. |

Migration 004 grants the writer permission to read and insert allocations under the shop’s row-level policy. Each receipt needs one cash debit and an equal credit to the customer’s receivable. Each supplier payment reverses the cash direction and debits that supplier’s payable. Allocations must sum to the payment and cannot exceed each original document’s debt across all payments. A deferred cash check also covers paid purchases, which can compete with a supplier payment for the same cash. [Migration 004](../../../db/migrations/004_settlements.sql)

The schema worker limited the cash calculation to journals whose drafts are posted and checked the running balance at every affected posting sequence. Settlement writers need a fresh statement snapshot after waiting for the shop lock. The platform lead froze migration 004 with SHA-256 `47aeb95c6d5e7989c67d4f87b0e7f831d87bd0a18ac65711af857e4082ef0795`. [Database upgrade guide](../../../db/README.md)

The database test worker exercised partial and split payments in both directions. Two competing receipts of 60 paisa against a 100-paisa sale left one allocation of 60 and 40 paisa receivable. PostgreSQL rejected a foreign invoice, a wrong party, malformed journal entries, insufficient supplier cash and edits to posted allocations. The lead added two timing cases. Checking cash immediately, before journal insertion, could not authorize an unfunded payment. A receipt later in the same transaction could not fund an earlier payment. Both attempts rolled back. [Database constraint tests](../../../tests/platform/test_settlement_constraints.py)

The upgrade test created a purchase draft under migrations 001–003 and applied 004. A second migration run had nothing to apply, and the three previous migration records matched their original rows. The shop then confirmed the pre-upgrade draft for PKR 100. Replaying its confirmation returned the same receipt, and the merchandise posting created zero allocations. [In-flight draft upgrade test](../../../tests/platform/test_settlement_upgrade.py)

With the configured PostgreSQL credentials, the platform logger ran `.venv/bin/python -m pytest -q -p no:cacheprovider tests/platform`. All 44 cases passed in 2.40 seconds, covering 16 existing platform cases, 27 direct-writer settlement cases and the upgrade. The platform lead ran `.venv/bin/pytest -q tests/platform tests/ledger` and observed 82 passes in 6.13 seconds, including all 38 ledger cases. [Platform tests](../../../tests/platform/) · [Ledger tests](../../../tests/ledger/)
