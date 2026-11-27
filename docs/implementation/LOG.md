# Qwiklog implementation log · 27 November 2026

A reviewer used the browser to post a purchase and a credit sale against PostgreSQL. The resulting stock and customer balance matched the ledger fixture. This log links the observed workflow to the decisions and checks behind it.

## Fresh checkout and repository handoff

The orchestrator cloned commit `bc53223` into a fresh directory, ran `make setup` with the Python and npm lockfiles, and started native PostgreSQL on a second port. The first `make init-db` applied the migrations. The second reported that they were up to date. All 188 Python tests and both web tests passed, and the web production build succeeded. The offline pilot reproduced the checked-in result byte for byte. [Reference result](../../research/results/dev-pilot-1-offline.json)

The orchestrator created the private GitHub repository and pushed `main`. [Qwiklog repository](https://github.com/AhmedLaiq34/qwiklog)

## Integrated workflow

The orchestrator ran the complete Python suite against PostgreSQL and observed 188 passing tests. In Chrome, the Next.js workflow reached FastAPI and PostgreSQL. The reviewer entered ten bottles at PKR 100 each, supplied the missing cash payment and approved the purchase. A two-bottle Roman Urdu credit sale to Aslam posted once. A repeated confirmation returned the same event. The browser showed eight bottles and PKR 300 due. [System test](../../tests/system/test_shop.py) · [Web evidence](teams/web.md)

On a 390-pixel-wide Chrome viewport, the question “aaj Aslam ka kitna udhaar baqi hai?” returned PKR 300. Opening its receipt showed two bottles at PKR 150 each and zero cash paid. Escape closed the receipt. A second question returned two bottles sold that day. [Browser evidence](teams/web.md)

The web lead ran `NEXT_TELEMETRY_DISABLED=1 npm run build && npm test` in `apps/web`, then served the resulting build on port 3100. Chromium authenticated against the demo API and opened all five views at widths of 1220, 390 and 320 pixels. The lead observed zero page errors or horizontal overflow at those sizes. An axe-core scan reported zero WCAG 2.0/2.1 A/AA violations on desktop sign-in and the five connected views. [Web production checks](teams/web.md)

## Decisions at kickoff

| Owner | Decision | Reason |
| --- | --- | --- |
| Orchestrator | Build the reviewed purchase and sale first. Use the same transaction records for reports and questions. | The team can reconcile stock, cash, cost and credit against one small fixture. |
| Orchestrator and platform | Each request derives its shop and actor from a bearer credential. The API owns the transaction. Research uses a separately authorized reader. | Tenant scope and rollback apply across module boundaries. |
| Orchestrator and ledger | Exchange money as integer paisa, quantities as decimal strings and dates on the Asia/Karachi business calendar. | Browser values, ledger arithmetic and dated evidence have a common interpretation. |
| Orchestrator and research | Start with an explicitly identified offline development run. Keep gold answers out of prompts. | A reviewer can distinguish executable correctness checks from claims about a live model or human evaluation. |

The plan assigns five implementation teams and a logger in each. Module loggers report to their lead and the master logger. The orchestrator owns HTTP integration and the final checkout and browser verification. [Plan and acceptance checks](PLAN.md)

## Module records

Each logger opened a record under its lead. These records identify individual assignments, changed paths and module checks.

| Module | Evidence |
| --- | --- |
| Platform | [Database roles, tenant context and repeatable setup](teams/platform.md) |
| Ledger | [Draft revisions, accounting and posting concurrency](teams/ledger.md) |
| Capture | [Language handling, draft fields and provider boundaries](teams/capture.md) |
| Research | [Question handling, bounded reporting queries and development pilot](teams/research.md) |
| Web | [Shop session, capture and review, reporting and build](teams/web.md) |

## Implementation milestones

- After work resumed, the platform logger verified in source that credential digest and shop context both participate in the tenant policy and that setup checks migration digests. The ledger lead took over confirmation after the posting worker reached its usage limit. The ledger migration and test workers retained their assignments. [Platform](teams/platform.md) · [Ledger](teams/ledger.md)
- The Docker daemon was unavailable and the orchestrator lacked sudo access. The orchestrator started PostgreSQL 16.16 on loopback using temporary binaries and successfully ran `provision`, `migrate` (001 and 002) and `seed`. The orchestrator later packaged a pinned Linux x86-64 PostgreSQL fallback. Migrations 001–003 initialized a fresh, persistent demo in `.local/pgdata`. A separate database held the synthetic postings from verification, preserving the demo's opening state. [Local setup](../../README.md#run-the-shop) · [PostgreSQL helper](../../scripts/local_postgres.py)
- Platform passed 16 tests on PostgreSQL. Repeated setup followed by seeding a second tenant yielded two shops, two credentials, two products and four parties. An edited copy of an applied migration was rejected. An authenticated reader that changed its shop ID to the other tenant saw zero rows. Writers used read committed isolation so a balance check after a lock could see a competing posting. [Platform checks](teams/platform.md)
- Capture passed 84 tests across its offline grammar, mocked providers and package entry points after adding the exact purchase wording from the browser placeholder. The offline path handles one-item statements in English, Roman Urdu and Urdu. Ambiguous aliases, pack sizes and price bases hold the draft for review. Live transcription and speaker accuracy remain unmeasured. [Capture checks](teams/capture.md)
- Ledger passed 17 tests on PostgreSQL after adding simultaneous receipt replay, foreign catalogue references, incorrect party roles and a tenant-scoped receipt detail check. Two concurrent sales of the last unit produced one receipt and one refusal. Replaying a successful confirmation returned the original receipt. A one-paisa journal imbalance rolled back. The reference purchase and sale left eight bottles worth PKR 800, zero cash, PKR 300 receivable, PKR 300 in sales and PKR 200 in cost of goods sold. [Ledger checks](teams/ledger.md)
- The orchestrator added a third migration for the original voice transcript. The ledger receipt now shows the corrected text alongside the original transcript, line items, discounts, payment and balance due. Requests for a foreign receipt and an unknown ID both returned 404. [Migration](../../db/migrations/003_voice_source.sql) · [Ledger receipt checks](teams/ledger.md)
- Research passed 69 module tests. The offline pilot ran 12 question families in four language forms across three query arms. All 144 attempts matched expected results on both synthetic SQLite fixtures, giving 288 fixture checks. Each arm contributed 48 attempts. Identical offline outcomes provide no estimate of live model performance or comparative accuracy. The AI-drafted language forms await independent bilingual review. [Research checks and reproduction commands](teams/research.md)
- The research lead then ran three local model calls on one Roman Urdu balance question, using Qwen2.5-0.5B-Instruct Q4_K_M. All three candidates failed validation. Two returned incomplete JSON and the third omitted the action and SQL. The service withheld all six fixture answers before query execution. The three calls used 3,046 prompt and 1,087 completion tokens. A full live pilot remains open. [Pinned model, per-arm outputs and timings](teams/research.md#local-model-transport-check-27-november-2026)
- The web workers exercised capture and reporting in Chrome against HTTP fixtures. After a simulated 503, the browser retained the confirmation key and replayed the approved revision. Voice upload and retry used synthetic inputs. Strict TypeScript checks and both web unit tests passed. [Web checks](teams/web.md)

## Remaining proposal work

The next accounting increment covers allocations, receipts and settlements, original-cost returns, expenses, stock counts and reversals. The evaluation still needs consented recordings, independent bilingual review, and a frozen held-out study. Expanded channel support and deployment checks have their own acceptance criteria. [Follow-on work and dependencies](PLAN.md#path-to-the-complete-proposal)
