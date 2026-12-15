# Local PostgreSQL setup

Start a dedicated PostgreSQL 16+ instance and create a database for Enterlogue. Run the commands below from the repository root in the API's Python environment. The example assumes a database named `qwiklog` on port 5432. Set the host, port, database and passwords to match your instance.

```bash
export PYTHONPATH=services/api
export QWIKLOG_MIGRATOR_DSN='postgresql://postgres:local-admin-password@127.0.0.1:5432/qwiklog'
export QWIKLOG_WRITER_DSN='postgresql://qwiklog_writer:local-writer-password@127.0.0.1:5432/qwiklog'
export QWIKLOG_READER_DSN='postgresql://qwiklog_reader:local-reader-password@127.0.0.1:5432/qwiklog'
python -m qwiklog.platform.manage provision
python -m qwiklog.platform.manage migrate
QWIKLOG_DEMO_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(24))')" python -m qwiklog.platform.manage seed-demo
python -m qwiklog.platform.manage create-shop --shop-name 'Ali General Store'
```

**Use the example passwords only for local development.** `seed-demo` needs `QWIKLOG_DEMO_TOKEN` and has no default token. `create-shop` makes an empty shop and prints its owner token once. The browser uses these bearer tokens. The API needs only the writer and reader DSNs.

## Roles and migration history

Use a separate local PostgreSQL superuser for setup. Provisioning configures cluster-wide role attributes and passwords, migrations create objects in `public`, and seeding needs to insert records subject to forced row-level security. Keep the administrator DSN out of the API runtime.

`provision` reads both application DSNs. Each must explicitly include the corresponding username, password and database. Use dedicated roles that own no objects and have no memberships or unrelated grants, except the reader's one membership in `qwiklog_ask_reader`, which `provision` makes (see "Upgrade for Ask"). Provisioning creates or reconfigures the two login roles with SCRAM passwords, direct database connection privileges, and no superuser, database creation, role creation, inheritance, replication or row-security bypass privileges. The reader defaults to read-only transactions. Migrations grant access to individual application objects. Re-running provision applies the passwords currently in the two DSNs.

`migrate` applies numbered files from `db/migrations` in numeric order and records each filename and SHA-256 digest in `public.qwiklog_migrations`. A second invocation verifies existing entries and skips them. Add changes in a new, higher-numbered file. A modified, missing, renamed or reordered applied file stops the command. Each setup command uses a transaction and a database advisory lock. A failed command rolls back its own changes.

## Upgrade a shop for cash settlements

On an existing installation, run `python -m qwiklog.platform.manage migrate` with the migrator DSN before starting the updated API. Migration 004 adds the customer receipt and supplier payment event kinds and the `ledger_allocations` table. Existing credit sales and purchase bills are eligible for payment immediately. Their opening outstanding amount is their posted `due_paisa`, and each subsequent allocation reduces it. Existing shops and draft revisions carry forward without a seed run.

## Upgrade for the completed ledger

Take a copy of the database first (`pg_dump`), then run `migrate` with the migrator DSN before starting the updated API. Migration 009 cannot be undone without that copy.

- It adds the opening, expense, sales return, purchase return, stock count and reversal event kinds, the bank and wallet tenders and the other new accounts, and one database check for each kind (what each kind may post, that its journal and stock lines agree, and that returns, reversals and replacements follow the rules in [ADR 002](../docs/Phase%201%20Docs/002-ledger.md)). It also stops any tender or product going below zero.
- Each shop's `shops.opening_cash_paisa` becomes an `opening` event, and the column is dropped. The event has posting sequence 0, so it comes before everything else the shop has posted. Its business date is the shop's earliest entry, or today if it has none. No person approved it, so it is recorded under the all-zero actor ID with the words "Opening cash" and the payload hash `migration-009`. A shop with no opening cash gets no event. Cash, stock, party statements and the trial balance are unchanged.
- A draft saved before the upgrade can still be approved afterwards.

## Upgrade for the audit store

Migration 006 adds the `interpretations` and `questions` tables. Run `migrate` before starting the updated API. `purge-audit --days 180` clears model replies older than the retention period.

## Upgrade for the entry graph

Run `migrate` before starting the updated API.

- Migration 007 adds `interpretation_steps`: one row for each step of an entry's reading, private to the shop and written once. `purge-audit` also clears each old step's input and raw reply.
- Migration 008 adds the `pg_trgm` extension, which ships with PostgreSQL's contrib modules. Record lookup (`qwiklog/vocabulary/lookup.py`) uses it to offer products and parties whose name or alias resembles the search words. It needs no new grants.

**Urdu and the database locale.** `pg_trgm` takes its idea of a letter from the database's `LC_CTYPE`. In a `C` database (the local cluster made with `initdb --no-locale`) it ignores Urdu letters, so Urdu words find a record only when they equal its name or an alias. In a UTF-8 locale such as `en_US.UTF-8` or `C.UTF-8`, similar Urdu spellings are also found. Check with `SELECT similarity('دودھ', 'دودھ');`, which gives 0 in a `C` database and 1 otherwise.

**Limits on search words.** A lookup uses the first 12 search words of each request, each cut to 100 characters.

## Upgrade for Ask

Migration 010 lets the Ask agent read the books through six views in the schema `ask` (`products`, `parties`, `entries`, `entry_lines`, `journal`, `sale_lines`), and nothing else. Run `provision` before `migrate`. If the roles are missing, the migration stops with a message naming the command. `make -C ops init-db` runs both, in that order.

- `provision` creates two NOLOGIN roles. Neither has superuser, database creation, role creation, inheritance, replication or row-security bypass privileges. `qwiklog_ask_owner` owns the views. It reads exactly the base-table columns they use, under its own row-level security policy. `qwiklog_ask_reader` may read the views only.
- `provision` grants `qwiklog_ask_reader` to `qwiklog_reader` with `INHERIT FALSE, SET TRUE`. The reader connection gains nothing from it, but may `SET LOCAL ROLE qwiklog_ask_reader` inside its read-only transaction. This is the one membership `provision` allows. Any other membership of either application role still stops it.
- Every view filters by `public.qwiklog_current_shop()`, which needs both `app.shop_id` and the matching credential hash. Setting `app.shop_id` alone shows no rows.
- The migration revokes `TEMPORARY` on the database from `PUBLIC`.
- Roles belong to the whole cluster, so a second database on the same cluster migrates without running `provision` again.

## Upgrade for Ask's steps

Migration 011 lets the audit hold Ask's steps. It adds five step kinds (`ask_step`, `ask_tool`, `ask_finish`, `ask_reply`, `ask_guard`) and two columns to `interpretation_steps`: `tool`, the tool a step chose or ran, and `args_hash`, the SHA-256 of its arguments as canonical JSON. A question may now end `answered_unverified` or `refused`. Existing rows keep their values, and the new columns are empty on them. It needs 010 applied first. `purge-audit` clears an Ask step's `input` (where a search's SQL and the search words are kept) and `raw_output` as it does for every step; `tool`, `args_hash` and `parsed` stay.

## Demo records

The default shop ID is `10000000-0000-0000-0000-000000000001` and its actor ID is `20000000-0000-0000-0000-000000000001`. The shop opens with 100,000 paisa (PKR 1,000) in cash, posted as an `opening` event, and no stock. Its catalogue contains Full Cream Milk 1 L at 15,000 paisa per bottle, customer Aslam and supplier Noor. Fresh catalogue rows include the Urdu aliases دودھ, اسلم and نور respectively. Seed uses stable identifiers and preserves existing catalogue rows and transactions on repeat runs. It posts the opening event only when it creates the shop, so a repeat run never posts it twice. `create-shop` posts nothing. Credentials are stored as SHA-256 hex digests. Seeding with a new token adds a credential and keeps the previous token active.

To create another fictional shop for tenant-isolation checks, supply distinct IDs and a distinct bearer token.

```bash
QWIKLOG_DEMO_TOKEN='a second long random token' python -m qwiklog.platform.manage seed-demo \
  --shop-id 10000000-0000-0000-0000-000000000002 \
  --actor-id 20000000-0000-0000-0000-000000000002 \
  --shop-name 'Second shop'
```
