# Qwiklog architecture

Qwiklog is a digital khata (ledger) for kiryana shops. This page describes the system as it is on `main`. Sources: [README](../../README.md), [build plan](../../QWIKLOG_BUILD_PLAN.md) sections 1, 2 and 6, [ADR 003](../decisions/003-accounts.md), [ADR 004](../decisions/004-entry-graph.md), [ADR 006](../decisions/006-ask-agent.md), `db/migrations/`, `services/api/qwiklog/`, `compose.yaml`.

The trust boundary, word for word from the build plan:

> **The model interprets words, Python validates, PostgreSQL computes every amount, and a human approves every posting. Ask never writes to the books.**

## 1. Diagram

```mermaid
flowchart LR
    U[Shop owner / viewer<br/>browser] --> P[Caddy proxy<br/>HTTPS]
    P --> W[Next.js dashboard<br/>apps/web]
    P -->|/api/*| A[FastAPI service<br/>services/api/qwiklog]
    W -->|fetch /api| A

    subgraph API[FastAPI service]
        A --> AUTH[platform: auth, sessions,<br/>CSRF, rate limits, roles]
        A --> EG[Entry graph - LangGraph<br/>capture/graph.py<br/>read, lookup, numbers, review, guard]
        A --> ASK[Ask agent - LangGraph<br/>ask/graph.py, ask/service.py<br/>ask_step, tools, finish, ask_reply, guard]
        A --> LQ[Legacy Ask<br/>question + clarify roles]
        A --> LED[Ledger - deterministic<br/>drafts, posting, balances,<br/>statements, reports]
        A --> TR[Transcription<br/>ai/audio_gateway.py]
        EG --> GW
        ASK --> GW
        LQ --> GW
        GW[Model gateway<br/>ai/gateway.py<br/>model allow-list, quotas,<br/>schema checks, one re-ask]
        ASK --> HELP[Help search<br/>ask/help_index.py<br/>local BGE-M3 embeddings]
    end

    GW -->|HTTPS| GROQ[(Groq API<br/>qwen/qwen3.8-27b<br/>openai/gpt-oss-20b)]
    TR -->|HTTPS| WH[(Groq Whisper<br/>whisper-large-v3-turbo)]
    GW --> QS[(SQLite gateway store<br/>reservations, cooldowns,<br/>redacted call log)]

    subgraph PG[PostgreSQL 16 - row-level security per shop]
        DB1[(ledger_* tables<br/>shops, products, parties)]
        DB2[(audit store<br/>interpretations,<br/>interpretation_steps, questions)]
        DB3[(ask.* views<br/>report_* views)]
    end

    LED -->|qwiklog_writer| DB1
    EG -->|qwiklog_writer| DB2
    ASK -->|qwiklog_reader then<br/>SET LOCAL ROLE qwiklog_ask_reader<br/>read-only transaction| DB3
    LED -->|qwiklog_reader| DB3
```

## 2. Components and responsibilities

| Component | Where | Responsibility |
| --- | --- | --- |
| Dashboard | `apps/web` (Next.js) | Capture (typed and recorded audio), draft review card, receipts, statements, payments, other entries (opening balances, expenses, stock count), returns, corrections, reports, catalogue, questions. `AskPanel` and `FigureCard` for the Ask agent are built; the panel is mounted by Phase 4 step 21 |
| API | `services/api/qwiklog/main.py` (FastAPI) | HTTP routes (`/api/entries`, `/api/drafts/{id}/confirm`, `/api/settlements`, `/api/reports/*`, `/api/ask`, `/api/transcribe`, `/api/auth/*`, `/api/shops`, `/api/members`, `/api/invitations`, `/api/tokens`, `/api/health`, `/api/ready`) |
| Platform | `qwiklog/platform/` | Accounts, password hashing, sessions, CSRF, login rate limits, shop tokens, members and invitations ([ADR 003](../decisions/003-accounts.md)); opens every database session for one shop and one actor |
| Entry graph | `qwiklog/capture/` | LangGraph pipeline with code-set edges: **read** (model), **lookup** (code, `pg_trgm`, up to eight candidates), **numbers** (model, only when a number is said in words), **review** (model, different prompt), **guard** (code). Produces a draft card; never posts ([ADR 004](../decisions/004-entry-graph.md)) |
| Ask agent | `qwiklog/ask/` | Reading agent ([ADR 006](../decisions/006-ask-agent.md)): the `ask_step` model chooses one read-only tool at a time (`find_records`, `balance`, `stock`, `sales`, `profit`, `ranking`, `query` with the SQL guard, `search_help`, `finish` and others); code runs every tool over the `ask.*` views and returns labels (`r` records, `f` figures, `d` dates, `u` unchecked figures, `h` help); the `ask_reply` model writes the sentence with label placeholders; code rejects any digit outside a label and fills the figures. At most 6 model calls a question (`MAX_CALLS` in `ask/graph.py`) |
| Legacy Ask | `ask/questions.py`, `reporting/` | The `/api/ask` route on `main` today: one `question` call fills a fixed plan for four measures; a `clarify` call reads a short reply. Replaced by the agent in Phase 4 step 21 and removed in step 22 |
| Model gateway | `qwiklog/ai/gateway.py` | Only path to Groq. Model allow-list, per-role model choice, Free-plan confirmation, local quotas (account, shop, actor, research), JSON-object mode with code-side schema checks for Qwen and strict mode for `gpt-oss`, one re-ask on a refused or wrong-shaped reply, then a clear error |
| Audio gateway | `qwiklog/ai/audio_gateway.py` | Decodes a clip to 16 kHz mono with local FFmpeg (at most 120 s, 10 MiB), reserves audio quota, calls Groq Whisper. Off unless `QWIKLOG_TRANSCRIPTION_MODE=groq` |
| Ledger | `qwiklog/ledger/` and the database | Drafts, revisions, idempotent confirmation, posting, balances, settlements, statements, reports. All arithmetic in Python integers (paisa) and PostgreSQL |
| Audit store | `interpretations`, `interpretation_steps`, `questions` tables; `ai/audit.py` | Words saved before any model call; every step's input, model, prompt and schema hashes, raw reply, parsed result, tokens, latency and status. Insert-once; raw replies kept 180 days |
| Gateway store | SQLite (`QWIKLOG_GATEWAY_DB`) | Model-call reservations, cooldowns and redacted call metadata (never shop words) |
| Packaging | `compose.yaml`, `ops/` | `db`, `migrate`, `api`, `web`, `proxy` (Caddy HTTPS), `manage`; non-root, read-only API file system, secrets only from `.env` |
| Evaluation | `evals/`, `research/` | Saved model replies and offline scorers (entry, graph, ask, periods); the frozen research pilot |

## 3. Data model

Money is integer paisa, quantities are decimal strings, IDs are UUIDs, the business calendar is Asia/Karachi with weeks starting on Monday.

| Table or view | Migration | Holds |
| --- | --- | --- |
| `shops`, `shop_credentials` | 001 | A shop and the digest of its bearer tokens |
| `shop_actors` | 005 | Each actor's role in a shop (owner or viewer) |
| `users`, `user_sessions`, `password_resets`, `auth_events` | 012 | Accounts, sign-in sessions, password resets, sign-in audit |
| `invitations` | 013 | Viewer invitations (013 also adds shops, members and API tokens for accounts) |
| `products`, `parties` | 001 | Catalogue: products (unit, sale price, aliases) and parties (customer or supplier) |
| `ledger_drafts`, `ledger_revisions` | 002 | A draft and each saved version of it; approval names a revision, so a stale approval is refused |
| `ledger_events`, `ledger_lines`, `ledger_journal` | 002 (extended by 009) | Posted documents, their item lines and double-entry journal lines. Posted rows are never edited; corrections are reversals |
| `ledger_allocations` | 004 | How a receipt, payment or return settles credit documents |
| `questions`, `interpretations` | 006 | Each question (reply, plan, disposition, answer, SQL, parameters, evidence IDs) and each entry or Ask turn |
| `interpretation_steps` | 007 (extended by 011) | One row per model step, tool run and guard |
| `ask.entries`, `ask.entry_lines`, `ask.journal`, `ask.parties`, `ask.products`, `ask.sale_lines` | 010 | Security-barrier views, the only relations the Ask agent can read |
| `report_*` views | 001, 002 | Reporting and name-search views (`security_invoker`) |

**Tenant isolation.** Every shop table has row-level security enabled and forced; policies read the shop bound to the connection (`app.shop_id`). The API connects as `qwiklog_writer` (writes) or `qwiklog_reader` (read-only by default); the migrator login is used only for setup. Ask runs in a read-only transaction and switches to `qwiklog_ask_reader` with `SET LOCAL ROLE`; that role can read only the `ask.*` views, which are owned by `qwiklog_ask_owner` under its own row-level policy ([db/README.md](../../db/README.md)). A tenant is bound by the database, never by a predicate a model writes.

## 4. What uses AI and what is deterministic code

The course rules (and the project's own rule 1: no code interprets the user's language) put language reading in model steps and every computation in code. **No model does arithmetic or date calculation.** The model never adds, never posts and never sees a figure it could change.

| Part | AI or code | Model / mechanism | Notes |
| --- | --- | --- | --- |
| Entry **read** step | AI | `qwen/qwen3.8-27b` (role `entry`) | Reads the transaction, quotes each name and number, gives search words |
| Entry **numbers** reader | AI | `qwen/qwen3.8-27b` (role `numbers`) | Second reading of numbers said in words; its value is **offered** on the card, never filled silently |
| Entry **review** | AI | `qwen/qwen3.8-27b` (role `review`) | Checks the draft against the words, answers only with offered labels; never fills a field |
| Legacy Ask **question** and **clarify** | AI | `qwen/qwen3.8-27b` | Fill a fixed plan; code builds the SQL |
| Ask agent **step** | AI | `openai/gpt-oss-20b` (role `ask_step`) | Chooses a read-only tool and arguments; may write a SQL query that the guard checks |
| Ask agent **reply** | AI | `openai/gpt-oss-20b` (role `ask_reply`) | Writes the sentence with label placeholders; never sees or writes a figure |
| Speech transcription | AI | `whisper-large-v3-turbo` on Groq | Transcript is shown for review before an entry is created |
| Help retrieval | AI (embeddings, local) | `BAAI/bge-m3` via sentence-transformers | Runs locally, not on Groq; off unless `QWIKLOG_ASK_HELP_INDEX` is set |
| Candidate **lookup** | Code | PostgreSQL `pg_trgm` | Up to eight products and parties |
| **Guard** (entry) | Code | `capture/guard.py` | Quotes present in the words, digits, offered labels, agreement between readings, arithmetic, invoice total, catalogue price marking |
| Ledger posting | Code | `ledger/posting`, database triggers and validators | Double entry, balance validators, oversale and posting-lock checks, idempotent confirmation |
| Balances, statements, profit, stock value, trial balance | Code | SQL over the journal | No balance is stored; every figure is computed |
| Dates and periods | Code | `ask/periods.py`, Asia/Karachi calendar | A model names a period; code turns it into dates |
| Ask tools and figure filling | Code | `ask/tools.py`, `ask/reply.py` | Every figure comes from SQL; any digit the model writes outside a label is rejected |
| SQL guard | Code | `ask/sqlguard.py` (sqlglot) | One SELECT over allowed relations, row limit; writes, `COPY`, `SET`, locks rejected |
| Quotas and model allow-list | Code | `ai/gateway.py`, SQLite store | Account, shop, actor and research allowances |
| Auth, sessions, CSRF, rate limits, roles | Code | `platform/` | Owner or viewer; model use, catalogue edits and confirmations need owner |
| Tenant isolation | Code (database) | Row-level security, role grants | Per shop, enforced by PostgreSQL |
| Approval | Human | Draft card | Nothing is posted until the owner approves a revision |
