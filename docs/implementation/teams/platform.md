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
