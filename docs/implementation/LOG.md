> **Stale, marked 2 December 2026.** Written 27 November 2026, last updated 28 November 2026; newer changes have since made it out of date. It logs the first increments, before Phase 0 and the entry graph. Its statements about offline mode, the capture pipeline and the default settings no longer hold. For the current state, see [the build plan, section 19](../../QWIKLOG_BUILD_PLAN.md) and [the Phase 0 log](../Phase%200%20Docs/phase-0.md).

# Qwiklog implementation log · 27 November 2026

The first increment verified a purchase and credit sale against PostgreSQL. The second extends those records so the shop can show exactly which invoice a customer receipt or supplier payment settles.

## Second increment · Party statements and payments

On the upgraded shop, Chromium posted Aslam’s PKR 100 receipt and Noor’s PKR 400 payment. Two allocations totaled PKR 500. Cash closed at PKR 700, receivables at PKR 200 and payables at PKR 600. Eight bottles remained, valued at PKR 800, with PKR 300 in net sales and PKR 200 in cost of goods sold. The Roman Urdu balance answer returned PKR 200 and cited the sale and receipt. Both historical events, both product lines and all six original journal rows still matched their pre-upgrade snapshots byte for byte. [Payment workflow tests](../../tests/system/test_payments.py)

The orchestrator dropped the first customer approval response after the database commit. After a browser reload, retry sent the same revision and key and returned the same receipt. The ledger held exactly one customer receipt. Its allocation opened the original sale. Chromium then posted the supplier payment at a width of 390 pixels with zero horizontal overflow. The complete backend suite passed all 243 tests, and the default offline pilot reproduced the reference output byte for byte. [System checks](../../tests/system) · [Reference pilot output](../../research/results/dev-pilot-1-offline.json)

### Implementation and upgrade checks

The orchestrator selected settlements as the next ledger increment and set acceptance against both a fresh install and an upgrade with credit history. The platform team owns migration 004 and immutable allocations. The ledger team applies payments oldest first or to one selected document and rechecks the reviewed allocations under the posting lock. The web team owns the statement, preview, confirmation and payment receipt. The orchestrator owns HTTP integration, browser acceptance and verification that a post-payment balance answer cites the original sale and the receipt. [Plan and fixture](PLAN.md#second-increment--customer-receipts-and-supplier-payments)

To exercise the upgrade, the orchestrator checked out `6a07690` and applied migrations 001–003 to an isolated database. Using that version of the application, the orchestrator recorded Noor's credit bill for ten bottles at PKR 100 each and Aslam's credit sale for two at PKR 150 each. After applying 004, both historical events, both product lines and all six journal rows were byte-identical to the captured originals. The upgraded shop owed Noor PKR 1,000 and Aslam owed the shop PKR 300. Reapplying 004 reported that migrations were up to date. The stored digest matched the migration file. [Migration 004](../../db/migrations/004_settlements.sql)

All 44 platform tests passed, including 27 new direct-writer cases and one upgrade test. Competing receipts of 60 paisa against a 100-paisa sale left 40 paisa outstanding. Using a later receipt to fund an earlier cash payment failed. A purchase draft created under 003 could still post after the upgrade, and a retry returned its first receipt. The platform and ledger suites also ran together with 82 passes. [Platform evidence](teams/platform.md)

The ledger logger independently ran all 38 ledger tests. The ledger lead also ran those tests alongside six payment HTTP tests, and all 44 passed. Selecting a bill applied PKR 10 to the second bill. A later oldest-first payment applied PKR 50 to the first bill and PKR 60 to the second, leaving PKR 0 and PKR 20 respectively. A change in the reviewed allocations or displayed balance caused a 409, as did insufficient supplier cash after review. Two concurrent drafts for the same entire invoice yielded one posting and one 409. Replaying an approved payment returned its original receipt after another payment had posted. [Ledger evidence](teams/ledger.md) · [HTTP payment tests](../../tests/system/test_payments.py)

The web lead ran `NEXT_TELEMETRY_DISABLED=1 npm run build && npm test` after fixing retry behavior when tab storage is unavailable. The production build and all three web tests passed. The checked-in Chromium test reproduced a lost confirmation response across reload using controlled HTTP responses. At a width of 390 pixels, axe-core reported zero WCAG 2.0/2.1 A/AA violations on the statement, payment preview and original receipt. [Web verification](teams/web.md) · [Retry regression](../../apps/web/tests/payment-retry.smoke.mjs)

The next accounting work includes original-cost returns, expenses, stock counts, reversals and the full profit fixture. Consent-based speech testing and independent bilingual review remain open. [Proposal milestones](PLAN.md#path-to-the-complete-proposal)

## First increment · Purchase and credit sale

### Fresh checkout and repository handoff

The orchestrator cloned commit `bc53223` into a fresh directory, ran `make setup` with the Python and npm lockfiles, and started native PostgreSQL on a second port. The first `make init-db` applied the migrations. The second reported that they were up to date. All 188 Python tests and both web tests passed, and the web production build succeeded. The offline pilot reproduced the checked-in result byte for byte. [Reference result](../../research/results/dev-pilot-1-offline.json)

The orchestrator created the private GitHub repository and pushed `main`. [Qwiklog repository](https://github.com/AhmedLaiq34/qwiklog)

### Integrated workflow

The orchestrator ran the complete Python suite against PostgreSQL and observed 188 passing tests. In Chrome, the Next.js workflow reached FastAPI and PostgreSQL. The reviewer entered ten bottles at PKR 100 each, supplied the missing cash payment and approved the purchase. A two-bottle Roman Urdu credit sale to Aslam posted once. A repeated confirmation returned the same event. The browser showed eight bottles and PKR 300 due. [System test](../../tests/system/test_shop.py) · [Web evidence](teams/web.md)

On a 390-pixel-wide Chrome viewport, the question “aaj Aslam ka kitna udhaar baqi hai?” returned PKR 300. Opening its receipt showed two bottles at PKR 150 each and zero cash paid. Escape closed the receipt. A second question returned two bottles sold that day. [Browser evidence](teams/web.md)

The web lead ran `NEXT_TELEMETRY_DISABLED=1 npm run build && npm test` in `apps/web`, then served the resulting build on port 3100. Chromium authenticated against the demo API and opened all five views at widths of 1220, 390 and 320 pixels. The lead observed zero page errors or horizontal overflow at those sizes. An axe-core scan reported zero WCAG 2.0/2.1 A/AA violations on desktop sign-in and the five connected views. [Web production checks](teams/web.md)

### Decisions at kickoff

| Owner | Decision | Reason |
| --- | --- | --- |
| Orchestrator | Build the reviewed purchase and sale first. Use the same transaction records for reports and questions. | The team can reconcile stock, cash, cost and credit against one small fixture. |
| Orchestrator and platform | Each request derives its shop and actor from a bearer credential. The API owns the transaction. Research uses a separately authorized reader. | Tenant scope and rollback apply across module boundaries. |
| Orchestrator and ledger | Exchange money as integer paisa, quantities as decimal strings and dates on the Asia/Karachi business calendar. | Browser values, ledger arithmetic and dated evidence have a common interpretation. |
| Orchestrator and research | Start with an explicitly identified offline development run. Keep gold answers out of prompts. | A reviewer can distinguish executable correctness checks from claims about a live model or human evaluation. |

The plan assigns five implementation teams and a logger in each. Module loggers report to their lead and the master logger. The orchestrator owns HTTP integration and the final checkout and browser verification. [Plan and acceptance checks](PLAN.md)

### Module records

Each logger opened a record under its lead. These records identify individual assignments, changed paths and module checks.

| Module | Evidence |
| --- | --- |
| Platform | [Database roles, tenant context and repeatable setup](teams/platform.md) |
| Ledger | [Draft revisions, accounting and posting concurrency](teams/ledger.md) |
| Capture | [Language handling, draft fields and provider boundaries](teams/capture.md) |
| Research | [Question handling, bounded reporting queries and development pilot](teams/research.md) |
| Web | [Shop session, capture and review, reporting and build](teams/web.md) |

### Implementation milestones

- After work resumed, the platform logger verified in source that credential digest and shop context both participate in the tenant policy and that setup checks migration digests. The ledger lead took over confirmation after the posting worker reached its usage limit. The ledger migration and test workers retained their assignments. [Platform](teams/platform.md) · [Ledger](teams/ledger.md)
- The Docker daemon was unavailable and the orchestrator lacked sudo access. The orchestrator started PostgreSQL 16.16 on loopback using temporary binaries and successfully ran `provision`, `migrate` (001 and 002) and `seed`. The orchestrator later packaged a pinned Linux x86-64 PostgreSQL fallback. Migrations 001–003 initialized a fresh, persistent demo in `.local/pgdata`. A separate database held the synthetic postings from verification, preserving the demo's opening state. [Local setup](../../README.md#run-the-shop) · [PostgreSQL helper](../../scripts/local_postgres.py)
- Platform passed 16 tests on PostgreSQL. Repeated setup followed by seeding a second tenant yielded two shops, two credentials, two products and four parties. An edited copy of an applied migration was rejected. An authenticated reader that changed its shop ID to the other tenant saw zero rows. Writers used read committed isolation so a balance check after a lock could see a competing posting. [Platform checks](teams/platform.md)
- Capture passed 84 tests across its offline grammar, mocked providers and package entry points after adding the exact purchase wording from the browser placeholder. The offline path handles one-item statements in English, Roman Urdu and Urdu. Ambiguous aliases, pack sizes and price bases hold the draft for review. Live transcription and speaker accuracy remain unmeasured. [Capture checks](teams/capture.md)
- Ledger passed 17 tests on PostgreSQL after adding simultaneous receipt replay, foreign catalogue references, incorrect party roles and a tenant-scoped receipt detail check. Two concurrent sales of the last unit produced one receipt and one refusal. Replaying a successful confirmation returned the original receipt. A one-paisa journal imbalance rolled back. The reference purchase and sale left eight bottles worth PKR 800, zero cash, PKR 300 receivable, PKR 300 in sales and PKR 200 in cost of goods sold. [Ledger checks](teams/ledger.md)
- The orchestrator added a third migration for the original voice transcript. The ledger receipt now shows the corrected text alongside the original transcript, line items, discounts, payment and balance due. Requests for a foreign receipt and an unknown ID both returned 404. [Migration](../../db/migrations/003_voice_source.sql) · [Ledger receipt checks](teams/ledger.md)
- Research passed 69 module tests. The offline pilot ran 12 question families in four language forms across three query arms. All 144 attempts matched expected results on both synthetic SQLite fixtures, giving 288 fixture checks. Each arm contributed 48 attempts. Identical offline outcomes provide no estimate of live model performance or comparative accuracy. The AI-drafted language forms await independent bilingual review. [Research checks and reproduction commands](teams/research.md)
- The research lead then ran three local model calls on one Roman Urdu balance question, using Qwen2.5-0.5B-Instruct Q4_K_M. All three candidates failed validation. Two returned incomplete JSON and the third omitted the action and SQL. The service withheld all six fixture answers before query execution. The three calls used 3,046 prompt and 1,087 completion tokens. A full live pilot remains open. [Pinned model, per-arm outputs and timings](teams/research.md#local-model-transport-check-27-november-2026)
- The web workers exercised capture and reporting in Chrome against HTTP fixtures. After a simulated 503, the browser retained the confirmation key and replayed the approved revision. Voice upload and retry used synthetic inputs. Strict TypeScript checks and both web unit tests passed. [Web checks](teams/web.md)

### Proposal work outstanding after the first increment

The next accounting increment covers allocations, receipts and settlements, original-cost returns, expenses, stock counts and reversals. The evaluation still needs consented recordings, independent bilingual review, and a frozen held-out study. Expanded channel support and deployment checks have their own acceptance criteria. [Follow-on work and dependencies](PLAN.md#path-to-the-complete-proposal)

### Groq workflow implementation, 28 November 2026

- New Entry keeps a supplier, quantity, quoted unit and unit price while the shopkeeper identifies a missing product and supplies the payment. Ask supports four reports, signed name choices and short clarification replies. PostgreSQL supplies the answers and receipt IDs.
- The default remains offline. A Groq Free organization can enable text interpretation and optional speech. Model requests share a single-host quota store. PostgreSQL enforces shop isolation and owner or viewer permissions. The research harness keeps its three retrieval conditions separate from the product path.
- HTTP tests against disposable PostgreSQL shops reproduced Noor’s partial purchase and Aslam’s PKR 200 balance with both receipts, including a simulated provider failure. Browser verification used synthetic API responses. The offline pilot matched all 144 development attempts on both fixtures. Live multilingual quality and account-specific limits await a verified free-plan key. [Workflow guide](../guides/groq-workflows.pdf) · [HTTP workflow tests](../../tests/system/test_product_workflows.py)
