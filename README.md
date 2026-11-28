# Qwiklog

Qwiklog is a kiryana shop ledger with a Next.js dashboard, a FastAPI service and PostgreSQL. An owner can turn an English, Roman Urdu or Urdu entry into a draft, correct its fields, confirm a purchase or sale, and ask a question about the posted records. Each balance answer links to the receipts used to compute it.

The ledger covers cash and credit purchases and sales, multi-line review, invoice discounts and moving-average inventory valuation. Party statements show customer receipts, supplier payments and the remaining amount on each credit document. The default language and question paths run locally without a model key. The bounded offline entry grammar recognizes single-item statements. The editor accepts multiple lines, and the optional structured model can propose them from one utterance.

## Run the shop

Use Python 3.12, uv, Node.js 22.13+ and npm. Run these commands from the repository root. Setup uses the API lockfile in `services/api/` and installs Python packages in the root `.venv/`.

```bash
make -C ops setup
make -C ops local-db       # Linux x86-64, downloads pinned PostgreSQL binaries on first use
make -C ops init-db
make -C ops api
```

On other platforms, or to use Docker on Linux, run `make -C ops compose-db` in place of `make -C ops local-db`. Both options use port 55432 on loopback. For an existing PostgreSQL 16+ installation, configure a dedicated database and roles using the [database guide](db/README.md).

In a second terminal, run `make -C ops web`. Open [the shop dashboard](http://127.0.0.1:3000) and enter the token printed by `make -s -C ops shop-token` in your local terminal. The [local API reference](http://127.0.0.1:8000/docs) lists the routes. Credentials and database files stay outside Git.

The seeded shop starts with PKR 1,000 cash, zero stock, one milk product, customer Aslam and supplier Noor. Re-running setup, migrations or the seed preserves posted entries. The native database stores its files under `.local/pgdata`. Use `make -C ops stop-local-db` and `make -C ops local-db` to stop and restart it. Compose stores data in its named volume and can be stopped with `make -C ops stop-compose-db`.

## Reconcile a purchase and a credit sale

| In the dashboard | What to check |
| --- | --- |
| Choose **New entry**. Enter `Bought 10 bottles of milk from Noor at PKR 100 each` and create a draft. | The draft shows PKR 1,000 total and requests the missing payment. The books still show zero stock. |
| Enter 1000 in **Cash paid (PKR)**, mark the payment issue resolved, save the revision and approve it. | The receipt shows ten bottles purchased. Cash is zero and inventory is worth PKR 1,000. |
| Start a new entry with `Aslam ko do botal doodh udhaar diye.` Inspect the two bottles at the catalogue price of PKR 150, then approve. Retry confirmation. | Both confirmations return the same event. Stock is eight bottles worth PKR 800. Net sales are PKR 300, cost of goods sold is PKR 200 and Aslam owes PKR 300. |
| In **Ask Qwiklog**, ask `aaj Aslam ka kitna udhaar baqi hai?` or `How many bottles of milk were sold today?` | The answer includes the business date, amount or quantity, and a link to the posted sale. Open that link to inspect the source wording, prices and payment. |

The figures assume the fresh seeded shop. Additional products, aliases and customer or supplier accounts can be created under **Catalogue**. Each receipt retains the confirmed draft version. A stale approval, an oversale or an unresolved credit party prevents posting.

## Receive a customer payment or pay a supplier

After the two-bottle sale above, open **Statements** and choose Aslam. Enter PKR 100 as cash received and preview it. The preview identifies the credit sale and shows how the payment will reduce his balance from PKR 300 to PKR 200. Confirm the revision, then open the dated payment receipt from the statement. Asking the same udhaar question now returns PKR 200, with links to both the sale and the receipt.

For a supplier with an open credit purchase, choose their statement and enter the cash amount paid. Review how much will go against each bill. For either role, the default applies cash to the oldest outstanding documents first. Selecting one document limits the payment to its outstanding amount. If another posting changes the reviewed party balance or allocation, refresh the preview before confirming.

To reproduce the two-party example on a fresh shop, enter `Bought 10 bottles of milk from Noor at PKR 100 each on credit`, confirm the same credit sale to Aslam, receive PKR 100 from Aslam and pay Noor PKR 400. The ledger ends with PKR 700 cash, PKR 200 receivable and PKR 600 payable. The eight bottles still carry PKR 800 of inventory value.

For an existing checkout, run `make -C ops init-db` and restart the API after updating the code. Migration 004 makes earlier credit sales and purchases available for settlement. Cash payments are entered through the structured statement form.

## Model and voice settings

Add settings to the untracked `.env` and restart the API. The web client needs only the shop token.

| Capability | Configuration |
| --- | --- |
| Structured extraction | Set `QWIKLOG_CAPTURE_MODE=openai` and `OPENAI_API_KEY`. The default model is `gpt-4o-mini`; override it with `QWIKLOG_CAPTURE_MODEL`. Extracted mentions are matched to local catalogue IDs and the owner reviews the result. |
| Voice entry | Set `QWIKLOG_TRANSCRIPTION_MODE=openai` and `OPENAI_API_KEY`. The default transcription model is `whisper-1`; override it with `QWIKLOG_TRANSCRIPTION_MODEL`. Record or upload a consented clip, transcribe it, edit the text and create a draft. The receipt preserves the source transcript and reviewed wording. |
| Model-generated questions | Set `QWIKLOG_QUERY_MODE=model`, `QWIKLOG_QUERY_MODEL` and `QWIKLOG_QUERY_API_KEY`. An optional `QWIKLOG_QUERY_BASE_URL` selects a compatible endpoint. Values and graph paths supplied to that endpoint depend on the selected arm. |

The setup is for local development with fictional shops. The shop token identifies the tenant and actor. PostgreSQL enforces tenant scope. A separate read-only account, a reporting registry, parameter binding, query limits and semantic checks constrain answers. Live providers receive the inputs needed for their enabled operation. The consented speech study and independent bilingual review remain outstanding.

## Verification and research

```bash
make -C ops test
npm test --prefix apps/web
npm run build --prefix apps/web
.venv/bin/python -m research.pilot
```

Run the database setup first to exercise the PostgreSQL integration tests. The test runner creates temporary databases or unique test shops. The pilot scores 12 development families in four language forms across three retrieval conditions, replaying each decision on two synthetic snapshots. It can also write per-attempt traces. The [pilot protocol and commands](research/README.md) distinguish the deterministic regression check from model inference.

The [browser retry check](apps/web/tests/payment-retry.smoke.mjs) exercises a lost payment confirmation response followed by a page reload. It uses a running dashboard, Chromium, Playwright and synthetic API responses. The script header documents how to run it with a local browser installation.

## Repository map

| Path | Ownership |
| --- | --- |
| [ops](ops) | Local development commands and Docker Compose configuration |
| [services/api](services/api) | Python project manifest, dependency lockfile and API package |
| [apps/web](apps/web) | Dashboard, entry review, audio capture, receipt inspection and questions |
| [services/api/qwiklog](services/api/qwiklog) | FastAPI routes and the platform, capture, ledger and research packages |
| [db/migrations](db/migrations) | Ordered database schema, tenant policies, ledger constraints and reporting views |
| [research](research) | Frozen development questions, synthetic fixtures, reference results and pilot runner |
| [tests](tests) | Module tests and the public HTTP purchase-to-evidence workflow |
| [docs/proposals](docs/proposals) | Initial and refined proposals, plus supervisor feedback |
| [docs/course/assignment-3](docs/course/assignment-3) | Official assignment brief and evaluation rubric |
| [docs/assessment](docs/assessment) | Milestone readiness guide and narrated project overview |
| [docs/implementation](docs/implementation/PLAN.md) | Implementation plan, team ownership, acceptance criteria and later release work |

The [refined proposal](docs/proposals/Qwiklog_Refined_Proposal.md) defines the full product. Later milestones include returns, expenses, correction entries, natural-language settlement capture, Telegram linking and the held-out research study. The [master log](docs/implementation/LOG.md) links the team logs and records what has been verified.
