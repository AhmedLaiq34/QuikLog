# Haris Azhar's QuikLog contributions

Haris Azhar (GitHub: `Harris-05`) reported the following work with the QuikLog team for Assignment 4. He estimates his share at 30% of the project work. The references point to the team implementation and design records.

## Phase 2: Accounts, catalogue and vocabulary

### 1. Accounts and sessions

Contributed to account and session work using Argon2id password hashes, HttpOnly session cookies, sign-in rate limits, and CSRF checks for cookie-authenticated requests that change state. [Password hashing](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/platform/passwords.py) [Session and sign-in code](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/platform/auth.py) [Authentication tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/system/test_auth_api.py)

### 2. Shop vocabulary

Worked on the design for an owner to choose "remember this name in my shop" after a record selection. The Phase 2 plan defines alias revisions, retirement, and a per-shop vocabulary version that can be used as a snapshot ID. The versioned workflow was deferred for submission. [Phase 2 alias revisions and snapshots](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/phase-2-accounts.md#step-15-aliases-table-versions-snapshot-23) [Remember this name workflow](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/phase-2-accounts.md#step-16-remember-this-name-collisions-affected-receipts-23)

### 3. Pack conversions

Worked on the design for versioned catalogue conversions, such as one carton equalling 12 bottles. A posted line would retain its pack version and conversion factor so a later catalogue change would preserve its recorded quantity. This workflow was deferred for submission. [Phase 2 pack conversion design](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/phase-2-accounts.md#step-20-pack-conversions-tables-api-line-columns-24) [Receipt and posting design](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/phase-2-accounts.md#step-21-pack-lines-through-preview-posting-reversal-and-receipts-24)

## Phase 3: Language entry and the Gateway

### 4. Main language-entry graph

Contributed to the LangGraph pipeline that reads the entry, looks up catalogue matches, reads numbers, reviews the draft, and runs guards. The resulting draft goes to the review card for owner confirmation before ledger posting. [Entry graph](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/capture/graph.py) [Entry review card](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/apps/web/components/EntryReview.tsx)

### 5. Gateway G1

Worked on Qwen's JSON-object response mode, where application code validates the reply against the expected shape. The gateway allows one re-ask after a refused or invalid Qwen response on this path. [Gateway implementation](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ai/gateway.py) [JSON-mode tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ai/test_gateway_json_mode.py)

### 6. Gateway G2 and G3

Worked on model selection per role and the common call path that accepts a message history. The gateway can request native tool calls or a structured JSON reply depending on the caller. [Gateway G2 and G3 design](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/task-g-gateway.md) [Role-selection tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ai/test_gateway_roles.py) [Native tool-call tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ai/test_gateway_tools.py)

### 7. Phase 3A entry cost package

Worked on the cost package covering offered-label limits, a shorter number-reader prompt based on the scripts present in the input, and broader prompt trimming. The label limit shipped. The shorter number-reader prompt is on the A3 branch, and the broader A4 trims were deferred. The phase plan set a target of at least 200 entries per day on measured token use. [Label validation tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/capture/test_review_labels.py) [A3 number-reader implementation](https://github.com/AhmedLaiq34/QuikLog/blob/c45a93d2864124035945227233e6c82b637dcfcb/services/api/qwiklog/capture/numbers.py) [Phase 3A plan](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/docs/implementation/phases/phase-3-entry.md)

## Phase 4: Ask, the reading agent

### 8. Ask views and read-only access

Contributed to migration 010's Ask views and the read-only `qwiklog_ask_reader` boundary. The views expose the current shop's data, with isolation and privilege tests for cross-shop access. [Migration 010](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/db/migrations/010_ask_views.sql) [Reader isolation tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ask/test_views_isolation.py) [Reader privilege tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ask/test_views_privileges.py)

### 9. Fixed read tools

Worked on the fixed tools the Ask agent can call, including `find_records`, `balance`, `stock`, `sales`, `ranking`, and `difference`. The application runs defined queries and PostgreSQL computes the ledger figures the tool results cite. [Fixed tool implementation](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/tools.py) [Tool schema tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ask/test_tool_schemas.py)

### 10. Guarded SQL search

Worked on the guarded, read-only SQL tool. A result derived from the search is classified as unchecked. Application code attaches the fixed notice to the answer and its flagged cards so users can verify the underlying entries. [SQL guard](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/sqlguard.py) [Response marker](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/response.py) [Marker tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ask/test_response.py)

### 11. Typed periods

Worked on converting typed requests such as `last_week` into explicit date ranges in code. The conversion uses Asia/Karachi business dates and Monday as the start of the week. [Period calculations](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/periods.py) [Period boundary tests](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/tests/ask/test_periods.py)

### 12. Ask agent graph

Worked on the path from question intake through the LangGraph step and tool-run loop to the reply. The loop caps model calls at six, including refused calls. The service then builds the reply and its supporting cards. [Ask agent loop](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/graph.py) [Intake and reply orchestration](https://github.com/AhmedLaiq34/QuikLog/blob/2f35e58ae20752723140b8d6208e734104a3f086/services/api/qwiklog/ask/service.py)
