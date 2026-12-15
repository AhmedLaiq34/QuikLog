# Phase 2 plan: accounts, catalogue and vocabulary

> **Cut for submission (owner, 6 December 2026).** The [submission plan](../../../NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until submission. Steps 1 to 6 are merged (PRs 30, 52 to 54; migrations 012 and 013) and stay. **Steps 7 to 29 (web sign-in pages, catalogue, vocabulary, packs) are cut until after submission.** This plan is kept for then; the rest of it is unchanged.

Written 5 December 2026 for build plan section 9 (`QWIKLOG_BUILD_PLAN.md`). The build plan is approved. This plan details it and does not change it. Where the plan and the code disagree, section 12 says so. Every claim about code was checked on branch `plan/rebuild` (main at `12a858a`).

## 1. Summary

Today Aslam gets a shop only when someone runs a command and hands him a token. He pastes the token into the page, and the page cannot tell him whether he is the owner. After Phase 2, Aslam registers with his phone number and a password, creates "Aslam General Store", adds sugar and milk and the supplier Noor, enters opening balances and posts a sale, all in the browser. He invites his nephew Bilal with a one-time link. Bilal can read the books but cannot post, cannot ask questions and does not see forms he cannot use. Aslam renames "Full Cream Milk 1 L", retires a product he no longer sells (old receipts still show what was posted), adds his own expense category "Tea for guests", and tells the shop that "laal patti" means Lipton Yellow Label. He also tells it that one peti of oil is 12 bottles. When he types "Noor se do petiyan tel liya 1200 peti", the draft holds 24 bottles, the card shows the price basis for him to tap, and a later change to the pack size never rewrites that receipt. Drafts he abandoned are listed, resumed or discarded.

## 2. Entry conditions and hand-offs

**Entry conditions.** Phases 0 and 1 are merged (met). Phase 2 needs neither G nor Phase 4. Its migrations are numbered 012 to 023 (section 5) and apply in number order, so 010 and 011 merge before the first of them. Three steps (13, 19, 22) update the `ask` views that task 4.1 creates, so they wait until 010 has merged. Step 1 merges before Phase 4 step 7, which takes its `Credential` type. Steps 26 to 28 touch `capture/`, which task 3.1 and 3.2 (3A) also change. They are Stream A's work (section 11), started after 3.1 and 3.2 merge.

**What this phase hands on**

| To | What |
| --- | --- |
| Phase 4 (Ask) | `session()` sets `app.shop_id` for session credentials exactly as for bearer ones, and the `SET LOCAL ROLE qwiklog_ask_reader` handshake is tested for both (step 7). Updated `ask` views (retired flag, expense categories, entered quantity and unit, aliases) with tests (steps 13, 19, 22). `vocabulary.snapshot.current(conn, shop_id) -> int`, which Ask records in its audit for each question. `Credential` (step 1): Phase 4's `AskReader`, `answer` and the thread take `cred: Credential`, not a token string, and Ask's session path is tested (step 7). `qwiklog/text.py` (step 15), which Phase 4's `find_records` imports. The user ID is the actor ID, so the per-person allowance is per user. Viewers cannot ask (step 6, recorded). Expense categories per shop for the `expenses` tool (a string checked per request against the shop's categories, step 13), and a note for the knowledge base author (4.8): the categories passage and its fact check change (step 12) |
| 3A and 3B | Lookup records carry `packs` and the matched alias ID. The guard uses packs and aliases (steps 26, 27). `qwiklog/text.py` (step 15; case-fold, Unicode form and whitespace only) is the one home of text normalising: Phase 3 B2 imports it and B11 deletes `capture/vocab.normalize`. `qwiklog/units.py` (Phase 3 B2) is a time-limited word list that **step 27 removes**, once its base-unit spellings are owner-confirmed pack names (section 9, risk 8) |
| Phase 5 | Nothing needed. Voice goes through the same session |
| Phase 6 | Users, sessions, the token API with a `label` (step 4), `GET /api/drafts/{id}` (step 24) and `shops` in the session response. Phase 6's entry conditions list steps 4 and 24. D1 exempts `/api/telegram/*` from the bearer rule; Phase 6 designs the link tokens (migration 026) |
| R1 to R3 | `vocabulary_version` per shop and `as of` lookups: research can freeze a vocabulary |
| Track E | 6 new entry cases (aliases, packs) added in steps 26 and 27, on Track E's catalogue `dev-3` (the three teas) |

## 3. How the work is ordered

```
1 ADR + credential type
 └ 2 accounts + sessions + RLS ─ 3 auth endpoints ─┬ 4 API tokens
                                                   └ 5 shops/members ─ 6 invitations + viewer ─ 7 reader role
                                                        3 ─ 8 web sign-in ─ 9 web shop/members/tokens (needs 5, 6)
10 edit + history ─ 11 retire + duplicates ─ 12 expense categories ─ 14 web catalogue
                         13 ask views (2.2)  [after 010 and 11, 12]
15 aliases ─ 16 remember/collisions ─ 17 web aliases + phrases ─ 18 number phrases (API; 16 first)
                         19 ask view aliases [after 010 and 15]
20 packs DB + API ─ 21 pack lines in posting ─ 23 web packs
                         22 ask view entered qty [after 010 and 21]
24 drafts API ─ 25 web drafts
26 entry aliases [after 15, 16] ─ 27 entry packs [after 21, 26] ─ 28 number phrases in the graph [after 18, 27 and 3.1]
29 acceptance and close [after all]
```

Streams (build plan section 4): **A** = steps 1 to 7, 10 to 13, 15, 16, 18 to 22, 24, 26 to 28 (26 to 28 moved here from Stream B). **C** = steps 8, 9, 14, 17, 23, 25, 29. Stream A's first weeks: week 1 Phase 4 steps 5 (010), 4 and 6; week 2 step 1, then Phase 4 step 7; weeks 3 and 4 Phase 4 steps 8 to 11; steps 2 to 7 from week 5 (012 needs 010 and 011 merged first). Streams A and C can interleave: C starts step 8 once step 3 is merged. Steps 10 to 14, 15 to 19, 20 to 23 and 24 to 25 do not depend on each other (except as drawn) and can run in any order after step 7, so a blocked step does not stop the stream.

**Notes on the order**
- The build plan puts "row-level security keys on the session" in 2.1c. It is built in **step 2**, because a session cannot read anything until the policy functions accept it. Step 7 does the rest of 2.1c.
- "Edit aliases" is part of 2.2 in the plan. It is delivered by step 16 and the web step 17, because aliases move to their own table in step 15. Step 10's edit does not accept `aliases`.

**How to run a test.** In every exit check, `T path` means the command that `make -C ops test` uses, narrowed to a path (the database must be running: `make -C ops local-db`):

```
cd "$ROOT" && set -a && . ./.env && set +a && .venv/bin/python -m pytest --rootdir=. -c services/api/pyproject.toml PATH
```

`make -C ops test` runs the whole backend suite. Web: `npm test --prefix apps/web`, `npm run typecheck --prefix apps/web`, `make -C ops e2e`. Lint: `make -C ops lint`.

**Rules that apply to every step.** Never edit an applied migration. Apply a new migration to the shared database only after it merges, and copy the data first (`pg_dump`, or a throwaway database from `make -C ops local-db`). Each migration step that adds a table adds its newest table to the `readiness._database` probe. New tables touched by the `ask` views need a SELECT policy for the role that owns those views (section 9, risk 6). No code interprets the user's language: every match below is an exact comparison against text the owner typed or a record the owner confirmed.

## 4. ADR 003: the decisions the builder writes (step 1)

ADR 003 is written in `docs/decisions/003-accounts.md` (context, options, decision, consequences). It must record each point below. The recommendation is the default if the owner does not object. Items marked **Q** are also in section 13.

| # | Decision point | Options | Recommendation |
| --- | --- | --- | --- |
| D1 | Who uses which credential | cookie for people and bearer for API clients; or bearer for all | Session cookie for people. Bearer only for API clients and Telegram linking. **A bearer token cannot manage members, invitations or tokens**: a leaked API token must not mint more access. **Exempt: `/api/telegram/*`** (Phase 6), which takes its own scoped link tokens |
| D2 | Session token and storage | opaque random value kept server-side; or a signed stateless token (JWT) | Opaque 256-bit random value (`secrets.token_urlsafe(32)`). Only its SHA-256 digest is stored, in `user_sessions`, as bearer tokens are today. Stateless tokens are refused: they cannot be revoked |
| D3 | Lifetime and revocation | sliding, absolute, or both | Absolute expiry, 7 days (`QWIKLOG_SESSION_HOURS=168`). **No sliding renewal**: renewing writes on every read, which breaks the read-only reader role (step 7). New session at each sign-in. Revoked on sign-out, on password change (all others), when the member is removed, and by "sign out everywhere" |
| D4 | Cookie | name and attributes | `qwiklog_session`, `HttpOnly; SameSite=Lax; Path=/; Max-Age`, `Secure` unless `QWIKLOG_COOKIE_SECURE=0` (local `http`). The page and the API share one origin through the Next.js rewrite (`apps/web/next.config.mjs`) |
| D5 | Password hashing | `argon2-cffi` (free, MIT, Argon2id); stdlib `hashlib.scrypt`; bcrypt | **Argon2id by `argon2-cffi`**, the library's default parameters (RFC 9106 low-memory profile). Rehash at sign-in when `check_needs_rehash`. Length 10 to 128, no composition rules, no common-password list (it would be a word list). Verify against a fixed dummy hash when the identifier is unknown, so timing does not show which identifiers exist. Adds a dependency: update `uv.lock`, run `pip-audit` (CI does) |
| D6 | Identifier, verification and reset **Q** | email or phone; verified or not; reset how | Email or phone, shape-checked only (an `@` and a plausible form, or 7 to 15 digits with an optional `+`), stored normalised (email lowercased, phone as digits). **No verification and no reset by email or SMS** (zero spend, nothing is sent). **Registration does not reveal whether an identifier is taken** (step 3). **Invitations use a one-time code the owner hands over, never a match on the identifier**, so nobody gains access by registering a stranger's address. A lost password is reset by the operator: `manage.py reset-password` prints a one-time code shown once; it is redeemed at `POST /api/auth/reset`, whose first use sets a new password. Invitation and reset codes carry at least 128 bits (`secrets.token_urlsafe(16)` or longer), only their digests are stored, and redeeming is rate limited (D8) |
| D7 | CSRF | double-submit cookie; stored synchroniser token; Origin check only | **Three checks on every cookie request that is not GET, HEAD or OPTIONS:** `SameSite=Lax`; `Origin` in `QWIKLOG_ALLOWED_ORIGINS` (default `http://127.0.0.1:3000,http://localhost:3000`); header `X-CSRF-Token` equal to the token stored on the session row (returned by `GET /api/session`, held in page memory, never in storage). Bearer requests are exempt (no ambient credential). Sign-in and register have no session: Origin check and JSON-only bodies. Confirm what `Origin` the Next.js proxy forwards |
| D8 | Rate limiting | in memory; SQLite like the gateway; PostgreSQL | PostgreSQL (`auth_events`), so several API workers agree. Sign-in: 5 failures per identifier per 15 minutes, then 429 with `Retry-After`; 30 failures per IP per 15 minutes. Register: 5 per IP per hour. Invitation accept and reset redeem: 10 failures per IP per 15 minutes each. The IP is the first `X-Forwarded-For` entry only when `QWIKLOG_TRUST_FORWARDED=1` (default off: behind the proxy the peer is always 127.0.0.1). Identifiers and IPs are stored as digests |
| D9 | Database trust | tables readable by the roles, or only through functions | `users`, `user_sessions`, `auth_events`, `password_resets` and `invitations` have no grant for `qwiklog_writer` or `qwiklog_reader`. Access is through `SECURITY DEFINER` functions with a pinned `search_path`, as `qwiklog_authenticate` is today. Functions that act for a person take the session digest and check it again inside (the `qwiklog_actor_can_write` pattern). Row policies read `app.session_hash` beside `app.token_hash` |
| D10 | Roles, capabilities, Ask **Q** | viewer may or may not ask | Roles stay owner and viewer. A shop may have several owners (`adopt-shop`, D12). New capability `members.manage` (owner, session credentials only). **Viewers cannot ask.** Ask needs `model.use`, which only owners have, and every question spends the shop's allowance. Viewers read the books (`shop.read`). Record this as an ADR row and in build plan section 17. Revisit only if a viewer need appears |
| D11 | More than one shop | one shop per user; or several | Several memberships; the session row holds the active shop (`shop_id`, null until one is chosen or created). `POST /api/session/shop` switches |
| D12 | Shops made before Phase 2 | claim in the browser; or by the operator | Operator command `manage.py adopt-shop --shop-id --identifier`: adds the user as an owner member. The old token actor stays an owner. Actors with no user keep working with their bearer token (kept, section 8) |
| D13 | Audit | | `auth_events` rows for register, sign-in (ok or not), sign-out, password change, invitation accept, member removal and token issue or revoke. `purge-audit` also deletes events older than the retention days |
| D14 | Telegram linking | | Not decided here (Phase 6). Tokens carry `label` and `created_by` so a link can be traced. D1 exempts `/api/telegram/*` from the bearer rule |

## 5. Migrations

Numbers are fixed (build plan section 3): 012 to 023, after 010 `ask_views` (Phase 4 step 5) and 011 `ask_steps` (task G4b). Phase 3's `interpretations_clarify` is 024. Rules:
- `manage.migrate` (`manage.py:97`) needs the applied versions to be a contiguous prefix, so migrations merge and apply in number order. 010 merges before 011, and 011 before 012. 017, 020 and 022 alter `ask` views, so they wait for 010 (in practice they follow the ones before them).
- Renumber only a file that was never applied anywhere.
- Each migration step adds its newest table to the `readiness._database` probe.
- `provision` (and restore) create the NOLOGIN roles `qwiklog_ask_owner` and `qwiklog_ask_reader` and the membership 010 needs, so a database made for the tests has them before steps 13, 19 and 22.
- Whichever of 011 and 024 merges second lists every node name.

Listed in build order.

| # | Name | Purpose | Tables touched | Step |
| --- | --- | --- | --- | --- |
| M1 (012) | `accounts_and_sessions` | Users, sessions, auth events, password reset codes. Revoked and removed filters. Replaces `qwiklog_authenticate`, `qwiklog_current_shop`, `qwiklog_actor_can_write` so they accept a session | new `users`, `user_sessions`, `auth_events`, `password_resets`; `shop_credentials` (+`id`, `label`, `created_by`, `created_at`, `revoked_at`); `shop_actors` (+`removed_at`) | 2 |
| M2 (013) | `shops_and_members` | `qwiklog_create_shop`, invitations, member removal, token issue and revoke, all as definer functions | new `invitations`; functions only otherwise | 5, 6, 4 |
| M3 (014) | `reader_grants` | Column grants and `tenant_reader` policies so the read endpoints run as `qwiklog_reader`; owner-only policy for open drafts | `ledger_events`, `ledger_lines`, `ledger_journal`, `ledger_allocations`, `ledger_drafts`, `ledger_revisions`, `products`, `parties` | 7 |
| M4 (015) | `catalogue_maintenance` | Revision and retired columns, history table filled by a trigger, narrow UPDATE grants, unit lock after movements | `products`, `parties`; new `catalogue_history` | 10, 11 |
| M5 (016) | `expense_categories` | Per-shop categories (nine built in), a composite foreign key from the journal replaces the fixed check | new `expense_categories`; `ledger_journal`; `shops` (insert trigger seeds nine) | 12 |
| M6 (017) | `ask_views_catalogue` | **After 010.** `retired` on `ask.products` and `ask.parties`; new `ask.expense_categories` | `ask` views | 13 |
| M7 (018) | `aliases` | Alias table, per-shop vocabulary version, derived `aliases` arrays kept by trigger, backfill from the arrays | new `aliases`, `shop_vocabulary`; `products`, `parties` | 15 |
| M8 (019) | `number_phrases` | Remembered number phrases | new `number_phrases` | 18 |
| M9 (020) | `ask_view_aliases` | **After 010.** `ask.aliases` (active aliases only) | `ask` views | 19 |
| M10 (021) | `packs` | Packs, immutable versions, the stored entered quantity and unit on lines, checks | new `product_packs`, `pack_versions`; `ledger_lines` | 20 |
| M11 (022) | `ask_views_packs` | **After 010.** Entered quantity, unit, factor on `ask.entry_lines` | `ask` views | 22 |
| M12 (023) | `draft_discard` | Status `discarded`, transition rule, who and when | `ledger_drafts` | 24 |

Each migration comes with its own constraint tests (build plan section 5). Trailing columns have defaults, so existing tests that insert `shop_actors` or `shop_credentials` positionally still work.

## 6. Steps

Sizes aim at 400 lines of diff or less. Step 8 is mostly one-line edits across 14 files and may exceed it.

### Step 1. ADR 003 and the credential type (2.1a)

**Goal.** Record the decisions of section 4 and make every endpoint ready for a second kind of credential without changing behaviour.

**Files.** Create `docs/decisions/003-accounts.md`. Change `services/api/qwiklog/platform/db.py`, `services/api/qwiklog/main.py`, `services/api/qwiklog/ai/audit.py`.

**Contract.**
- `platform/db.py`: `@dataclass(frozen=True) class Credential: kind: Literal["bearer","session"]; secret: str`, with `digest` (SHA-256 hex). `session(credential: str | Credential, *, readonly=False, capability=None)` still takes a plain `str` and treats it as a bearer token, so tests and `ai/audit.py` callers keep working. It sets `app.token_hash` and `app.session_hash` (the unused one is the empty string) and `app.actor_id`.
- `main.py`: the `Token` dependency becomes `Cred = Annotated[Credential, Depends(credential)]`. For now `credential()` returns only the bearer form. Handler bodies change `token` to `cred` and nothing else.
- `ai/audit.py`: `interpretation(cred, ...)` and `question(cred, ...)` pass it through.

**Tests.** The full existing suite passes unchanged. New `tests/platform/test_credential.py`: a `str`, a `Credential("bearer", x)` and the same digest open the same session; the two settings are set as above.

**Exit check.** `make -C ops test` passes with no changed expectation. ADR 003 lists D1 to D14 with a decision for each.

**Stream.** A. **Depends on.** Owner's reading of section 13 questions 1, 2, 5.

### Step 2. Accounts, sessions and row-level security (2.1a, 2.1c part 1)

**Goal.** Store users and sessions, and let the row policies accept a session.

**Files.** Create migration M1 (012); `services/api/qwiklog/platform/accounts.py`, `services/api/qwiklog/platform/passwords.py`. Change `services/api/pyproject.toml` and `services/api/uv.lock` (add `argon2-cffi`), `platform/db.py`, `platform/manage.py` (`purge-audit` also clears `auth_events`).

**Contract.**
- Tables (all with no grant for the writer or reader):
  - `users(id uuid pk, kind text check in ('email','phone'), identifier text not null unique, display_name text, password_hash text not null, created_at timestamptz, disabled_at timestamptz)`.
  - `user_sessions(id uuid pk, user_id uuid fk, shop_id uuid null fk shops, token_hash text unique check ^[0-9a-f]{64}$, csrf_token text not null, created_at, expires_at timestamptz not null, revoked_at timestamptz)`.
  - `password_resets(id uuid pk, user_id uuid fk, code_hash text unique check ^[0-9a-f]{64}$, created_at, expires_at timestamptz not null, used_at timestamptz)`.
  - `auth_events(id bigint identity, at timestamptz default statement_timestamp(), kind text, ok boolean, user_id uuid, identifier_hash text, ip_hash text)`.
- Definer functions (pinned `search_path`, `REVOKE ALL FROM PUBLIC`, `GRANT EXECUTE` to the writer; `qwiklog_authenticate_session` also to the reader):
  - `qwiklog_register_user(kind, identifier, password_hash, display_name) -> uuid | null` (null when the identifier exists; Python answers the same either way, step 3)
  - `qwiklog_login_record(identifier) -> (user_id, password_hash)`
  - `qwiklog_create_session(user_id, token_hash, csrf_token, expires_at, shop_id) -> uuid`
  - `qwiklog_authenticate_session(digest) -> (user_id, shop_id, actor_id, actor_role, csrf_token, expires_at)`: the row exists only if not revoked, not expired, user not disabled, and (when `shop_id` is set) the member is not removed. `actor_id` is the user ID.
  - `qwiklog_revoke_session(digest)`, `qwiklog_revoke_user_sessions(user_id, except_digest)`
  - `qwiklog_issue_reset(identifier, code_hash, expires_at)` (for `manage.py reset-password`) and `qwiklog_redeem_reset(code_hash, password_hash) -> uuid` (one transaction: checks the code is unused and unexpired, sets the hash, marks it used, revokes all the user's sessions; a bad code raises the same error as a used one)
  - `qwiklog_record_auth_event(...)`, `qwiklog_auth_failures(identifier_hash, ip_hash, since) -> (by_identifier, by_ip)`.
- Replaced (`CREATE OR REPLACE`, same signatures): `qwiklog_authenticate` (adds `revoked_at IS NULL` and `removed_at IS NULL`), `qwiklog_current_shop()` and `qwiklog_actor_can_write()` (each accepts a bearer digest in `app.token_hash` or a session digest in `app.session_hash`, and still requires `shop_id::text = app.shop_id`). `CREATE OR REPLACE` keeps existing grants, so the `EXECUTE` that task 4.1 gives `qwiklog_ask_owner` and `qwiklog_ask_reader` on `qwiklog_current_shop()` survives; the function must not take new arguments.
- `platform/passwords.py`: `hash(password: str) -> str`, `verify(stored: str | None, password: str) -> tuple[bool, str | None]` (second item is a new hash when a rehash is due; `stored=None` verifies against a fixed dummy hash and returns `False`), `check_shape(password)` (length 10 to 128 as in D5).
- `platform/accounts.py`: `normalise_identifier(raw) -> tuple[kind, value]` (shape only, raises `Problem(422)`), `register`, `login`, `logout`, `session_for(digest)`.
- `platform/db.py`: `session()` with a session credential calls `qwiklog_authenticate_session`, requires a non-null shop for shop-scoped capabilities (`Problem(403, "Create a shop or choose one first.")`), and sets the same `app.shop_id` as for a bearer.

**Tests.** `tests/platform/test_accounts_db.py`: duplicate identifier gives null and changes nothing; a reset code works once, expires, and ends every session; a session is refused when expired, revoked, user disabled or member removed; a bearer token of a removed member stops working; with a session credential an owner reads and inserts in its shop and nothing in another; a viewer session cannot insert (the `owner_insert` policy); the roles have no direct grant on the five new tables (`has_table_privilege` false). `tests/platform/test_password.py`: hash is Argon2id; a wrong password fails; an unknown identifier still runs a verify; a hash with old parameters returns a new one.

**Exit check.** `T tests/platform/test_accounts_db.py tests/platform/test_password.py tests/platform/test_actor_roles.py` pass, and `make -C ops test` still passes.

**Stream.** A. **Depends on.** 1.

### Step 3. Auth endpoints, cookie, CSRF, rate limits and the role in the session response (2.1a, 2.1b)

**Goal.** A person can register, sign in and out over HTTP, and the page can ask who they are and what role they hold (Phase 1 issue 6).

**Files.** Create `services/api/qwiklog/platform/csrf.py`, `services/api/qwiklog/platform/ratelimit.py`. Change `main.py`, `api_models.py`, `platform/db.py`.

**Contract.**

| Route | Body | Reply |
| --- | --- | --- |
| `POST /api/auth/register` | `{identifier, password, display_name?}` | 202 and one fixed text ("If that identifier is free, the account is made. Sign in to continue."), the same status, body and rough timing whether or not the identifier exists (the password is hashed first). No cookie: the page signs in next |
| `POST /api/auth/login` | `{identifier, password}` | 200, `Set-Cookie`, session body. 401 "The identifier or password is wrong." (same text for both). 429 + `Retry-After` |
| `POST /api/auth/reset` | `{code, new_password}` | 204. Redeems an operator code (D6): sets the password, ends all the user's sessions. A wrong, used or expired code is one 404 text. Rate limited (D8) |
| `POST /api/auth/logout` | `{all?: bool}` | 204, cookie cleared |
| `GET /api/session` | none | session body. 401 when not signed in |
| `POST /api/account/password` | `{current, new}` | 204. Revokes the user's other sessions |

Session body (also returned for a bearer credential, with `user` and `csrf_token` null, so API clients and the page can see their role):

```json
{"user": {"id": "…", "identifier": "03001234567", "kind": "phone"},
 "shop": {"id": "…", "name": "Aslam General Store", "role": "owner"},
 "shops": [{"id": "…", "name": "Aslam General Store", "role": "owner"}],
 "capabilities": ["shop.read", "entry.draft", "ledger.post", "catalogue.write", "model.use", "audit.write", "members.manage"],
 "csrf_token": "…", "expires_at": "2026-12-12T09:00:00+05:00"}
```

- `credential()` in `main.py`: an `Authorization: Bearer` header wins; otherwise the `qwiklog_session` cookie; otherwise 401 "Sign in to continue." For a session credential on a method other than GET, HEAD, OPTIONS it checks Origin and `X-CSRF-Token` (D7) and answers 403 "The request did not come from the Enterlogue page. Reload and try again." Compare with `secrets.compare_digest`.
- `ROLE_PERMISSIONS` gains `members.manage` for owner. `capabilities` is derived from it. Viewer stays `{"shop.read"}`.
- Settings (all in `.env` documentation, none secret): `QWIKLOG_SESSION_HOURS=168`, `QWIKLOG_COOKIE_SECURE=1`, `QWIKLOG_ALLOWED_ORIGINS`, `QWIKLOG_TRUST_FORWARDED=0`, `QWIKLOG_LOGIN_MAX_FAILURES=5`, `QWIKLOG_LOGIN_WINDOW_MINUTES=15`, `QWIKLOG_RESET_HOURS=24`.
- Rate limits and the `auth_events` rows as in D8 and D13.

**Tests.** `tests/system/test_auth_api.py` (client without a bearer): register an identifier twice and get the same status and body with no cookie (and one account); sign in, then `GET /api/session` with the cookie; a reset code made with `qwiklog_issue_reset` works once at `/api/auth/reset`, ends the other sessions, and a wrong code is the same 404 text, with the eleventh failure from one IP a 429; wrong password is 401 and the same text for an unknown identifier; the sixth failure is 429 with `Retry-After`, and a correct password is also refused while locked; the login cookie has `HttpOnly`, `SameSite=Lax`, `Path=/` and `Secure` unless the setting is `0`; a cookie POST with no `X-CSRF-Token`, a wrong one, or a foreign `Origin` is 403, and a bearer POST needs none; logout makes the cookie useless and `all` ends every session; a password change ends the other sessions; the session body of an owner, a viewer and a bearer holds the right role and capabilities (a viewer has only `shop.read`). `tests/system/test_shop.py` and the rest of the suite pass unchanged (they use bearer).

**Exit check.** `T tests/system/test_auth_api.py` passes. Phase 1 issue 6 is answered at the API: `GET /api/session` returns `shop.role`.

**Stream.** A. **Depends on.** 2.

### Step 4. API tokens: create, list, rotate, revoke (2.1a)

**Goal.** An owner manages the bearer tokens that API clients and (later) Telegram use.

**Files.** Part of migration M2 (the token functions). Change `main.py`, `api_models.py`; create `services/api/qwiklog/platform/tokens.py`.

**Contract.** All need a **session** credential with `members.manage`. A bearer credential gets 403 (D1).
- `POST /api/tokens {label}` -> 201 `{id, label, token}` (the token is shown once; only its digest is stored).
- `GET /api/tokens` -> `[{id, label, created_at, revoked_at}]`.
- `POST /api/tokens/{id}/rotate` -> 201 as create; the old one is revoked in the same transaction.
- `DELETE /api/tokens/{id}` -> 204.
- Functions `qwiklog_issue_token(session_digest, label, token_hash) -> uuid`, `qwiklog_revoke_token(session_digest, id)`. A token's `actor_id` is the creating user, so removing that user from the shop stops it.

**Tests.** `tests/system/test_tokens_api.py`: create, use, rotate (old fails, new works), revoke (fails at once, also on a reader connection); a bearer cannot create one; a viewer cannot; one shop cannot revoke another's token. DB part in `tests/platform/test_accounts_db.py`.

**Exit check.** `T tests/system/test_tokens_api.py`.

**Stream.** A. **Depends on.** 3.

### Step 5. Shops and membership (2.1b)

**Goal.** A signed-in user creates a shop and becomes its owner, and can switch shops.

**Files.** Part of M2 (013). Change `main.py`, `platform/accounts.py`, `platform/manage.py`.

**Contract.**
- `POST /api/shops {name}` -> 201 session body with the new shop active. Function `qwiklog_create_shop(session_digest, name) -> uuid` inserts the shop and an owner `shop_actors` row for the user (the writer has no INSERT on `shops`).
- `POST /api/session/shop {shop_id}` -> session body. 403 if the user is not an active member.
- `GET /api/members` (owner) -> `[{actor_id, identifier|null, role, since}]`.
- `manage.py adopt-shop --shop-id --identifier` and `manage.py reset-password --identifier` (D6, D12). Both print what they did. `reset-password` prints a code of at least 128 bits, shown once, valid `QWIKLOG_RESET_HOURS`, redeemed at `POST /api/auth/reset` (step 3). `create-shop` and `seed-demo` stay (API clients, tests).

**Tests.** `tests/system/test_shops_api.py`: Aslam registers, creates a shop, sees an empty catalogue and summary; a second user cannot see it; switching to a shop one does not belong to is 403; a user with no shop gets the 403 text on a shop endpoint. `tests/platform/test_manage_accounts.py`: `adopt-shop` makes a second owner; `reset-password` makes a code of at least 128 bits that works once at the redeem route.

**Exit check.** `T tests/system/test_shops_api.py tests/platform/test_manage_accounts.py`.

**Stream.** A. **Depends on.** 3.

### Step 6. Invitations, members and the viewer decision (2.1b)

**Goal.** An owner invites a viewer with a one-time link, removes a viewer, and the viewer and Ask rule is enforced and recorded.

**Files.** Part of M2. Change `main.py`, `api_models.py`; create `services/api/qwiklog/platform/members.py`. Edit `docs/decisions/003-accounts.md` (D10 final) and, at close, build plan section 17.

**Contract.**
- `invitations(id, shop_id, code_hash, role check = 'viewer', label, created_by, created_at, expires_at, used_at, used_by)`.
- `POST /api/invitations {label?}` -> 201 `{id, code, expires_at}` (code shown once, at least 128 bits (`secrets.token_urlsafe(16)` or longer), only its digest stored; 7 days, `QWIKLOG_INVITE_DAYS`). `GET /api/invitations`. `DELETE /api/invitations/{id}`.
- `POST /api/invitations/accept {code}` (any signed-in user) -> session body with that shop active and role viewer. A used, expired or revoked code gives the same 404 text. Failures are rate limited (D8).
- `DELETE /api/members/{actor_id}` (owner): sets `removed_at`, revokes that user's sessions for the shop and stops their tokens. 409 when it would remove the last owner or the owner's own membership.
- **Viewer and Ask (D10).** `ROLE_PERMISSIONS["viewer"]` stays `{"shop.read"}`. A test makes the rule explicit: a viewer gets 403 on `POST /api/ask`, `/api/drafts`, `/api/entries`, `/api/products`, `/api/events/{id}/correction`, `/api/tokens` and `/api/invitations`, and 200 on the read endpoints.

**Tests.** `tests/system/test_members_api.py` covers the sentence above, plus: Bilal accepts the code and reads the summary but cannot post; a code works once, is at least 128 bits and is stored only as a digest; an expired code fails; the eleventh failure per IP is 429; removing Bilal ends his session and token; an owner cannot remove the last owner; a viewer cannot read open drafts (checked again in step 24); another shop's invitation code does not work here.

**Exit check.** `T tests/system/test_members_api.py`. The decision is written in ADR 003 and listed for section 17.

**Stream.** A. **Depends on.** 5.

### Step 7. The reader role for read endpoints, and the Ask handshake (2.1c)

**Goal.** Endpoints that only read run as `qwiklog_reader`, and a session sets everything the `ask` views need.

**Files.** Migration M3 (014). Change `main.py` (the `session(...)` calls for `catalog`, `party_statement`, `event_detail`, `list_events`, the four `reports/*`, `summary` become `readonly=True`), `platform/db.py` (`capability == "shop.read"` implies the reader).

**Contract.** Today `session(token, capability="shop.read")` opens the **writer** role in a read-only transaction (`platform/db.py`, `target = "READER" if readonly else "WRITER"`). The reader has column grants on only four `ledger_events` columns, a few `ledger_lines` and `ledger_journal` columns (not `category`), and nothing on drafts, revisions or allocations (migrations 002 and 009). M3 grants exactly the columns the read endpoints select (`statements.py`, `reporting.py`, `reports.py`, `balances.py`), with `tenant_reader` policies on the same tables. Open drafts are not readable by the reader unless the caller is an owner: `qwiklog_actor_is_owner()` (definer, granted to both roles) is part of the drafts and revisions policy; posted drafts' text stays readable (receipts show it).
- For the Ask handshake: the 010 views filter on `qwiklog_current_shop()`, which step 2 makes accept a session digest, and `session()` has already set `app.shop_id` and `app.session_hash`. Nothing more is built. This step adds a test that runs `SET LOCAL ROLE qwiklog_ask_reader` and selects from `ask.products` with a **session** credential. **Whichever of this step and task 4.1 merges second adds that test** (it needs migration 010).

**Tests.** `tests/platform/test_reader_endpoints.py`: for every endpoint above, run it with `QWIKLOG_WRITER_DSN` pointing at a role with no write grant (use the reader DSN) and compare the response with a golden run on the writer; a reader cannot insert or update any table; a viewer cannot read open drafts through the reader; two shops stay apart.

**Exit check.** `T tests/platform/test_reader_endpoints.py` and the full suite. In `grep "capability=\"shop.read\"" services/api/qwiklog/main.py` every match has `readonly=True`.

**Stream.** A. **Depends on.** 2. (Does not need 3 to 6.)

### Step 8. Web: session client, sign-in and register (2.1d)

**Goal.** The page signs in with a password and no longer asks for a shop token.

**Files.** Create `apps/web/lib/session.ts`, `apps/web/components/SignIn.tsx`, `apps/web/components/Register.tsx`, `apps/web/tests/session.test.mjs`. Change `apps/web/app/page.tsx`, `apps/web/lib/api.ts`, and every caller of `api(token, ...)`: `components/Adjust.tsx`, `AudioCapture.tsx`, `Balances.tsx`, `Catalogue.tsx`, `Correction.tsx`, `EntryReview.tsx`, `Statements.tsx`, `Capture.tsx`, `ReturnItems.tsx`, `OtherEntries.tsx`, `PaymentReview.tsx`, `Questions.tsx`, `Reports.tsx`, `Receipt.tsx`, `lib/useApproval.ts`. Update `apps/web/e2e/fixtures.mjs` (`signIn`) and `tests/e2e/serve.py` (`/api/e2e/shop` also makes a user: it returns `{token, identifier, password}`, so API-style e2e helpers keep using the token).

**Contract.**
- `api<T>(path, options)`: same-origin `fetch`, `credentials: "same-origin"`, `X-CSRF-Token` on non-GET from `lib/session.ts`, no `Authorization` header. The `token` argument and the `token` props are removed.
- `lib/session.ts`: `loadSession(): Promise<SessionBody | null>`, `signIn`, `register` (it posts to register, then signs in with the same identifier and password, because register sets no cookie), `signOut`, `csrf()`; the CSRF token lives in module memory only.
- `page.tsx`: on load calls `loadSession()`. No session shows `SignIn` with a link to `Register`. A session with no shop shows step 9's shop screen. A `?invite=CODE` query is kept through sign-in (step 9 accepts it).
- The "Shop token" screen and `sessionStorage` use are removed. **This removes the fallback "browser storage blocked, sign-in not remembered" (section 8)**: today it is a silent `catch {}` around the storage calls in `page.tsx` (lines 119 to 169). A notice is added in its place: if the cookie is refused, `loadSession()` finds no session after a sign-in and the page says "Sign-in was not kept. Allow cookies for this site and sign in again."

**Tests.** `apps/web/tests/session.test.mjs` (mocked `fetch`): CSRF header is sent on POST and not on GET; a 401 on `/api/session` is "signed out"; errors show the API text. `tests/api.test.mjs` updated for the new signature. Existing browser specs pass with the new `signIn`. New `e2e/auth.spec.mjs`: register (then signed in by the page), reload (still signed in), sign out, sign in, wrong password shows the message, registering a taken identifier shows the same screen as a new one and then fails at sign-in with the wrong-password message, and a refused cookie shows the notice.

**Exit check.** `npm test --prefix apps/web`, `npm run typecheck --prefix apps/web`, `make -C ops e2e` pass.

**Stream.** C. **Depends on.** 3. Merge in one step: the signature change touches every component and cannot be split without a broken build.

### Step 9. Web: shop, members, tokens and the viewer's page (2.1d)

**Goal.** Create a shop, invite and remove viewers, manage tokens, and hide forms a viewer cannot use.

**Files.** Create `apps/web/components/ShopSetup.tsx`, `Members.tsx`, `AccessTokens.tsx`. Change `app/page.tsx` (new page "Shop and people", sign-out button, shop switcher when `shops.length > 1`), `Overview.tsx`, `Capture.tsx`, `OtherEntries.tsx`, `Receipt.tsx`, `Correction.tsx`, `ReturnItems.tsx`, `Catalogue.tsx`, `Questions.tsx`, `lib/api.ts` (types: `SessionBody`, `Capability`).

**Contract.** Components receive `can: (capability: string) => boolean` from the session body. Rules: no `entry.draft` hides New entry, Other entries, Returns and corrections, and the "Return items" and "Correct this entry" buttons on a receipt; no `catalogue.write` hides the add forms; no `model.use` hides Ask Enterlogue; no `members.manage` hides Members and tokens. A viewer sees Overview, Balances, Statements, Reports, a read-only Catalogue and receipts. A token or invitation code is shown once, with a copy button and a warning.

**Tests.** New `e2e/members.spec.mjs`: Aslam registers, creates a shop, posts an opening and a sale, creates an invitation, Bilal (a second browser context) registers and accepts, sees the books and none of the write forms and no Ask page, and is refused by a hand-made POST; Aslam removes Bilal and Bilal's next request is 401. `apps/web/tests/session.test.mjs` gets one test for `can()`.

**Exit check.** `make -C ops e2e`, `npm run typecheck --prefix apps/web`. Phase 1 issue 6 is closed in the page.

**Stream.** C. **Depends on.** 8, 6.

### Step 10. Catalogue maintenance: edit, history, receipts as posted (2.2)

**Goal.** The owner renames a product or party and changes a price, with every earlier version kept and old receipts unchanged.

**Files.** Migration M4 (015, first half). Change `platform/catalog.py`, `main.py`, `api_models.py`, `ledger/reporting.py`, `ledger/reports.py`.

**Contract.**
- `products` and `parties` gain `revision int not null default 1` and `retired_at timestamptz`. `catalogue_history(shop_id, entity_type check in ('product','party'), entity_id, revision, name, unit, sale_price_paisa, role, retired boolean, changed_by uuid, changed_at timestamptz, primary key (shop_id, entity_type, entity_id, revision))`. An `AFTER INSERT OR UPDATE` trigger on both tables writes the history row (definer; `changed_by` from `app.actor_id`). Existing rows get revision 1 with `changed_at = '-infinity'`, so a receipt posted before the first edit finds it.
- Writer grants: `UPDATE (name, sale_price_paisa, unit, revision, retired_at)` on `products`, `UPDATE (name, revision, retired_at)` on `parties`, with an `owner_update` restrictive policy as on drafts. A `BEFORE UPDATE OF unit` trigger refuses when any `ledger_lines` row exists for the product (error code `23514`). The role of a party never changes (no grant).
- `PATCH /api/products/{id}` `{expected_revision, name?, sale_price_paisa?, unit?}`; `PATCH /api/parties/{id}` `{expected_revision, name?}`; both return the record with `revision`, `retired`. 409 when `expected_revision` is stale, when the name clashes (existing unique indexes), or for a unit change after movements. `GET /api/products/{id}/history`, `GET /api/parties/{id}/history`. The PATCH does **not** accept `aliases` (step 16).
- **Receipts show the name as posted.** `reporting.receipt_detail` and the `events` list take product and party names from `catalogue_history` as of the event's `recorded_at` (the latest row with `changed_at <= recorded_at`). Reports, statements and Ask use current names.
- `GET /api/catalog` rows gain `revision` and `retired`. Aliases stay `list[str]` there.

**Tests.** `tests/platform/test_catalogue_maintenance.py`: every update writes a history row; a raw writer UPDATE of another column (for example `shop_id`) is refused; the unit lock; a viewer cannot update; two shops apart. `tests/system/test_catalogue_api.py`: Aslam posts a sale of "Full Cream Milk 1 L", renames it and changes its price; the old receipt still shows the old name and price, the new sale the new; a stale `expected_revision` is 409. `tests/ledger/test_receipts_as_posted.py`: the same for a party name on a statement receipt.

**Exit check.** `T tests/platform/test_catalogue_maintenance.py tests/system/test_catalogue_api.py tests/ledger/test_receipts_as_posted.py`; the whole suite; the migration applies to a copy of the shared database.

**Stream.** A. **Depends on.** 2.

### Step 11. Retire, reactivate, and duplicate warnings (2.2)

**Goal.** Retired records leave the pickers but stay in history, and the owner is warned of look-alike records.

**Files.** Part of M4 (a trigger and an index). Change `platform/catalog.py`, `vocabulary/lookup.py`, `ledger/review.py`, `main.py`, `api_models.py`.

**Contract.**
- `POST /api/products/{id}/retire` and `/reactivate`; same for `/api/parties/{id}`. Retire needs `{expected_revision}`.
- **Rules (decision, section 13 question 3).** A product with stock on hand (the sum of `ledger_lines.stock_delta`) is not retired (409 "Count the stock to zero first."). A party whose balance is not zero is not retired (409 "Settle the balance first."). Reactivating needs no condition and fails with 409 if the name is now taken by an active record of the same role.
- **Merging parties is not supported.** To fold a duplicate into another, retire it (balance zero) and add its names to the other party as aliases (step 16). History keeps both ids.
- `GET /api/catalog?include_retired=true` includes them with `retired: true`; the default leaves them out. `lookup.find` skips retired records (they cannot be sold). `ledger.review.inspect_payload` adds the issue "Line n: {name} is retired." for a sale or purchase line. Returns, reversals and stock counts of a retired product still work.
- **Duplicates.** `POST /api/products` and `POST /api/parties` take `allow_similar: bool = false`. When an active record of the same role (product: all products) has an exact normalised name match (the unique index already refuses it, 409) or a `pg_trgm` similarity of at least 0.5 (the lookup's score, `vocabulary/lookup.py`), the call is refused with 409 and `{"detail": "...", "similar": [{id, name, exact}]}` and creates nothing. With `allow_similar: true` it creates. The search only warns; it never chooses a record. It is a fixed lookup, a registered word-list exception of the same kind as the guard's (section 8).

**Tests.** `tests/ledger/test_retired_products.py`: a retired product cannot be sold or bought (issue), is not offered by `lookup.find`, still appears on an old receipt, in the stock report with zero, and can be returned and counted; retire refuses with stock; reactivate works. `tests/system/test_catalogue_api.py`: party retire refuses with a balance; duplicate warning for "Aslam Khan" next to "Aslam Khan" and "Aslam Khaan"; `allow_similar` creates; roles are separate (customer Malik and supplier Malik do not warn); the warning never changes, links or selects a record (a refused call leaves every row as it was, and nothing is chosen from `similar` by code).

**Exit check.** `T tests/ledger/test_retired_products.py tests/system/test_catalogue_api.py`.

**Stream.** A. **Depends on.** 10.

### Step 12. Owner-made expense categories (2.2)

**Goal.** Beside the nine fixed categories, an owner adds his own, and the books, reports and Ask offer them.

**Files.** Migration M5 (016). Change `ledger/posting/expense.py` (`CATEGORIES`), `ledger/reports.py` (`CATEGORIES`, `_choice`, the `array_position(%(order)s…)` in `profit`), `api_models.py` (`ExpenseInput.category` is now `ShortText`), `main.py`, `apps/web/lib/api.ts` (`expenseCategories`, `categoryLabel`); create `services/api/qwiklog/ledger/categories.py`.

**Contract.**
- `expense_categories(shop_id, key text, label text, builtin boolean, state check in ('active','retired'), position int, created_by uuid, created_at, primary key (shop_id, key))`. `key` is the label NFC-normalised, case-folded, whitespace collapsed (the same function as aliases: `qwiklog.text.normalize`, step 15). Nine builtin rows per shop (`rent`, `utilities`, `wages`, `transport`, `cleaning`, `packaging`, `repairs`, `fees`, `other`, positions 1 to 9), added for every existing shop in the migration and for each new shop by an `AFTER INSERT ON shops` definer trigger (so `create-shop` and `qwiklog_create_shop` both get them).
- `ledger_journal`: drop `ledger_journal_category` (009) and add `CHECK ((account = 'operating_expense') = (category IS NOT NULL))` plus `FOREIGN KEY (shop_id, category) REFERENCES expense_categories (shop_id, key)`. A null category skips the foreign key. A reversal copies the category, so a retired category still reverses.
- `GET /api/expense-categories?include_retired` -> `[{key, label, builtin, state}]`; `POST /api/expense-categories {label}` -> 201 (409 when the key exists, which includes "Rent"); `POST /api/expense-categories/{key}/retire` and `/reactivate`; built-in ones cannot be retired.
- `expense.prepare` checks the category against the shop's **active** categories (422 "Choose an expense category from the list." as today). The "other needs a note" rule stays on `other` only.
- Reports: `profit`'s category order is `position` for builtin ones, then the owner's by label; `events(category=…)` accepts any key of the shop. `GET /api/expense-categories` is what the web and (step 13) Ask read.
- **Knowledge base (4.8).** `ask-knowledge-base-plan.md` has a fact check of "the nine expense categories against `api_models.ExpenseInput`". After this step the check compares against `ledger.categories.BUILTIN` and the passage says "nine built in, and the owner's own". Tell the 4.8 author when this merges.

**Tests.** `tests/ledger/test_expense_categories.py`: an owner category posts an expense and shows in `profit` after the nine, with its filter; a retired category is refused for a new expense and still reverses; "Rent" and "rent " clash; the foreign key refuses a raw insert of an unknown category and another shop's category; built-in ones cannot be retired; two shops apart. Existing `tests/ledger/test_expense.py` and `test_reports.py` pass.

**Exit check.** `T tests/ledger/test_expense_categories.py tests/ledger/test_expense.py tests/ledger/test_reports.py`; the migration applies to a copy of the shared database with expenses in it.

**Stream.** A. **Depends on.** 2 (for roles). Independent of 10 and 11.

### Step 13. Ask views: catalogue changes (2.2)

**Goal.** Ask sees retired records and the shop's categories. **Wait for migration 010.**

**Files.** Migration M6 (017); the Ask view tests `tests/ask/test_views_*.py` (this step edits them, and the exact-column test follows M6 and M11); if `qwiklog/ask/tools.py` exists, its `expenses` tool.

**Contract.**
- `CREATE OR REPLACE VIEW ask.products` and `ask.parties` with `retired boolean` **appended as the last column** (a view can only gain columns at the end), `WITH (security_barrier = true)` repeated (a replaced view loses its options if they are not repeated), same `app.shop_id` filter. Retired rows stay (history questions must find them). `find_records` prefers active ones: it orders by `retired`.
- New `ask.expense_categories(key, label, builtin, state)`, same filter, `SELECT` to `qwiklog_ask_reader`.
- **How 010 reads the base tables** (`phase-4-ask.md`, task 4.1): views are `security_barrier`, owned by `qwiklog_ask_owner`, and filtered by `shop_id = (SELECT public.qwiklog_current_shop())`. That function is replaced in step 2 so it accepts a session, so the views work for session credentials with no change. For every new table or column a view reads, M6 grants `qwiklog_ask_owner` column-level `SELECT` (`products.retired_at`, `parties.retired_at`, all of `expense_categories`) and adds the policy `tenant_ask ... FOR SELECT TO qwiklog_ask_owner USING (shop_id = (SELECT public.qwiklog_current_shop()))` on `expense_categories`.
- The `expenses` tool takes the category as a string and checks it per request against `ask.expense_categories` (the shop's categories), not against an enum (`ask/tools.py`, 4.3c).
- **If 010 was written before 2.2 merged**, 010 has no `retired` column; this step adds it. **If this step is ready first**, hold it until 010 merges; its number (017) is fixed and does not move before 010.

**Tests.** In `tests/ask/test_views_*.py`: a retired product and party appear with `retired = true`; the other shop's never appear; the view's `reloptions` still contain `security_barrier=true`; `ask.expense_categories` shows only this shop's rows, including an owner-made one; the role can still read nothing outside `ask`. A tool test (if the tool exists): "Tea for guests" is offered and totals correctly.

**Exit check.** `T tests/ask`. Isolation test of 4.1 still passes.

**Stream.** A. **Depends on.** 010 merged, 11, 12.

### Step 14. Web: catalogue maintenance and categories (2.2)

**Goal.** Edit, retire, reactivate, see history, get duplicate warnings, and manage expense categories in the page.

**Files.** Change `apps/web/components/Catalogue.tsx` (285 lines; split a `CatalogueRecord.tsx` for the edit panel), `OtherEntries.tsx` (the expense form reads categories from the API), `Reports.tsx` (profit categories come from the report, already listed), `lib/api.ts` (types `revision`, `retired`, `ExpenseCategory` as `{key,label,builtin,state}`; `categoryLabel` uses the label), `app/page.tsx` (catalog fetch with `include_retired` for the Catalogue page only). Create `components/ExpenseCategories.tsx`.

**Contract.** The edit panel sends `expected_revision` and shows "Someone changed this. Reload." on 409. A duplicate warning shows the similar records and an "Add anyway" button that resends with `allow_similar: true`. Retired rows are greyed with Reactivate. The unit field is disabled once the API says the product has movements (the API answers 409; the panel explains it). Viewers see the list without actions.

**Tests.** `e2e/catalogue.spec.mjs`: rename and re-price, old receipt unchanged; retire refused with stock, then count to zero and retire; the retired product is not in the New entry picker; duplicate warning and "Add anyway"; add "Tea for guests", post an expense, see it in the profit report. Component tests as the existing ones.

**Exit check.** `make -C ops e2e`, `npm test --prefix apps/web`, `npm run typecheck --prefix apps/web`.

**Stream.** C. **Depends on.** 11, 12, 9.

### Step 15. Aliases: table, versions, snapshot (2.3)

**Goal.** The shop's own names for its records are stored with history and a vocabulary version, and nothing else changes for readers.

**Files.** Migration M7 (018). Create `services/api/qwiklog/text.py` (unless Phase 4 step 7 already created it; then only import it), `vocabulary/aliases.py`, `vocabulary/snapshot.py`. Change `capture/vocab.py` (its `normalize` stays there, unchanged, for the entry guard until Phase 3 B11 deletes it), `vocabulary/lookup.py` (import), `platform/catalog.py` (`add_product`, `add_party` write alias rows), `main.py`.

**Contract.**
- `qwiklog/text.py` is the one home of text normalising: `normalize(value) -> str` does NFC, case-fold and whitespace collapsed, and nothing else (character rules, never words; the build plan says "case-folding, Unicode form and whitespace only"). The decimal-digit step of today's `capture/vocab.normalize` is not in it; it stays in `capture/vocab.py` until Phase 3 B11 deletes that file. Phase 3 B2 adds its other character helpers to `text.py` and imports it from the guard, and Phase 4's `find_records` imports it. Lookup and the aliases code use it from this step.
- `aliases(shop_id, id uuid pk, entity_type check in ('product','customer','supplier','pack'), entity_id uuid, phrase text, key text, source check in ('catalogue','user_confirmation','import'), state check in ('active','retired'), revision int, supersedes uuid null, confirmed_by uuid, created_at, retired_at, from_version bigint, to_version bigint null)`. Partial unique index on `(shop_id, entity_type, entity_id, key) WHERE state = 'active'`. **Not** unique across entities: two entities of one role with one key are a collision (step 16).
- `shop_vocabulary(shop_id pk, version bigint not null default 0)`. A definer trigger on `aliases` (and, from steps 18 and 20, `number_phrases` and `pack_versions`) increments it. `vocabulary.snapshot.current(conn, shop_id) -> int`.
- **`products.aliases` and `parties.aliases` stay** as a list of active phrases kept by a definer trigger on `aliases` (decision: lookup, the guard, `catalog()`, the web and the 010 views already read the arrays; changing all of them at once is a large diff). The table is the truth; nobody writes the array directly after this migration. Documented in `db/README.md`. Whether to drop the arrays is decided after Phase 4 (section 9).
- Backfill: each existing array entry becomes an alias with `source='catalogue'`, `from_version=1`.
- `vocabulary/aliases.py`: `add(conn, shop_id, actor_id, entity_type, entity_id, phrase, source) -> dict`, `retire(conn, shop_id, actor_id, alias_id)`, `correct(conn, shop_id, actor_id, alias_id, new_phrase) -> dict` (retires the old row, inserts a new revision with `supersedes`), `list(conn, shop_id, entity_type=None, entity_id=None, include_retired=False)`.
- `lookup.find(conn, shop_id, requests, *, snapshot: int | None = None)`: with a snapshot it reads aliases whose `from_version <= snapshot < coalesce(to_version, infinity)`; without one, the arrays as today.
- `POST /api/products` and `/api/parties` still take `aliases: list[str]`; each becomes an alias row with source `catalogue`.

**Tests.** `tests/platform/test_aliases.py`: backfill keeps every phrase; the array equals the active phrases after add, retire and correct; the revision chain; the partial unique index; a viewer cannot write; two shops apart; version increases by one per change. `tests/platform/test_vocabulary_snapshot.py`: `find(..., snapshot=n)` returns what was true at `n` (an alias retired later still resolves at the old snapshot). `tests/platform/test_vocabulary.py` passes unchanged. `tests/test_text.py`: `normalize` folds case, Unicode form and spaces, and leaves digits and every other character alone.

**Exit check.** `T tests/platform/test_aliases.py tests/platform/test_vocabulary_snapshot.py tests/platform/test_vocabulary.py tests/test_text.py`; `tests/capture` and `tests/system` pass; the migration applies to a copy of the shared database.

**Stream.** A. **Depends on.** 2.

### Step 16. Remember this name; collisions; affected receipts (2.3)

**Goal.** After a pick, the owner can keep the name; same-role collisions are visible; a corrected alias lists the receipts that used it.

**Files.** Change `ledger/review.py` (`FIELDS`: `party_mention`, `party_alias_id`; `LINE_FIELDS`: `mention`, `alias_id`, each short text or a UUID, validated), `main.py`, `api_models.py`; nothing in `capture/` yet (step 26).

**Contract.**
- `POST /api/aliases {entity_type, entity_id, phrase, source: "user_confirmation", draft_id?}` (owner, `catalogue.write`) -> 201. If `draft_id` is given, `phrase` must appear (after normalising) in that draft's `text`: a shape check, not matching. `source: "catalogue"` is used by the catalogue form. Nothing here is ever called automatically.
- `GET /api/aliases?entity_type=&entity_id=&include_retired=` ; `POST /api/aliases/{id}/retire`; `PUT /api/aliases/{id} {phrase}` (a correction: new revision).
- `GET /api/aliases/collisions` -> `[{key, role, entities: [{id, name}]}]`: keys that are active on two or more entities of one role. The same key on a customer and a supplier is not a collision (the field being filled tells them apart).
- `GET /api/aliases/{id}/receipts` -> events whose approved revision contains that alias ID on a line or party: `ledger_revisions.payload` JSON containment on `alias_id` / `party_alias_id`. Each row `{event_id, kind, business_date, party_name}`, with `correction: "/api/events/{id}/correction"` as the pointer. Posted lines keep their original IDs; nothing is rewritten.
- Payload fields `mention`, `alias_id` and the party ones are stored on a draft so these lists work. Their absence changes nothing.

**Tests.** `tests/system/test_aliases_api.py`: add "laal patti" for Lipton Yellow Label; a phrase not in the draft's text is refused; a second product with the same alias shows in collisions; customer Malik and supplier Malik do not; retire an alias; correct an alias; the receipts list names the posted event; another shop's alias is invisible; a viewer is refused. `tests/ledger/test_entries.py`: a draft payload with the new fields validates, and with bad ones gives 422.

**Exit check.** `T tests/system/test_aliases_api.py tests/ledger`.

**Stream.** A. **Depends on.** 15.

### Step 17. Web: aliases and remembered phrases (2.3)

**Goal.** Edit aliases on the catalogue, and offer "Remember this name in my shop" and "Remember this amount" after a tap.

**Files.** Change `components/Catalogue.tsx` (or `CatalogueRecord.tsx` from step 14): alias list with add, retire, edit; a collisions banner. `components/Capture.tsx` and `EntryReview.tsx`: after the owner picks a record offered for a mention (`line.choices`, `party_choices`), a button "Remember “laal patti” as Lipton Yellow Label" that posts step 16's call with the draft ID and does nothing else; after the owner taps an offered value for a spoken amount or quantity, a button "Remember “pachpan” as PKR 55" (calls step 18's API). Receipts: "Used in N receipts" link from an alias (step 16's list).

**Contract.** Both buttons are explicit and per item. The page never calls the API for a name or phrase the owner did not choose to keep. Viewers see no buttons.

**Tests.** `e2e/aliases.spec.mjs` (recorded replies): pick, remember, a second draft resolves it; collision banner; retire an alias.

**Exit check.** `make -C ops e2e`, `npm test --prefix apps/web`, typecheck.

**Stream.** C. **Depends on.** 16, 18.

### Step 18. Remembered number phrases: store and manage (2.3)

**Goal.** The shop can keep the exact words and the value the owner confirmed for a spoken number. Nothing reads them yet (step 28).

**Files.** Migration M8 (019). Create `vocabulary/phrases.py`. Change `main.py`, `api_models.py`.

**Contract.**
- `number_phrases(shop_id, id uuid pk, field check in ('amount','quantity'), phrase text, key text, value_paisa bigint null, value_quantity numeric(18,6) null, source check in ('user_confirmation','import'), state check in ('active','retired'), revision int, supersedes uuid null, confirmed_by uuid, created_at, retired_at, from_version, to_version)`; `CHECK ((field = 'amount') = (value_paisa IS NOT NULL) AND (field = 'quantity') = (value_quantity IS NOT NULL))`; partial unique index on `(shop_id, field, key) WHERE state = 'active'`. The same version trigger as aliases.
- `POST /api/number-phrases {field, phrase, value, draft_id}` (the phrase must appear in the draft's text; `value` is a paisa integer or a decimal string), `GET`, `POST /{id}/retire`, `PUT /{id}`. Explicit owner action only. Never learned by frequency.

**Tests.** `tests/platform/test_number_phrases.py`: constraints, version bump, retire; `tests/system/test_number_phrases_api.py`: add, duplicate refused, phrase not in the text refused, viewer refused, another shop apart.

**Exit check.** `T tests/platform/test_number_phrases.py tests/system/test_number_phrases_api.py`.

**Stream.** A. **Depends on.** 15.

### Step 19. Ask view: aliases (2.3)

**Goal.** Ask's `find_records` can search aliases. **Wait for migration 010.**

**Files.** Migration M9 (020); `tests/ask/test_views_*.py`.

**Contract.** `CREATE VIEW ask.aliases (entity_type, entity_id, phrase, key)` with the `qwiklog_current_shop()` filter, `security_barrier`, owned by `qwiklog_ask_owner`, **active aliases only** (a retired alias was a mistake and must not resolve in Ask either). `SELECT` to `qwiklog_ask_reader`; column-level `SELECT` on `aliases` and the `tenant_ask` policy for `qwiklog_ask_owner`. The `products.aliases` array in `ask.products` stays and already holds the active phrases; `ask.aliases` adds the entity type and ID so one search can cover products and parties. The snapshot: `vocabulary.snapshot.current` is read by Phase 4's audit code (4.6), not here.

**Tests.** In `tests/ask/test_views_*.py` (the exact-column test follows M6 and M11): only this shop's active aliases; a retired alias is absent; the role cannot read `public.aliases`; `security_barrier` is set.

**Exit check.** `T tests/ask/test_views_*.py`.

**Stream.** A. **Depends on.** 010 merged, 15.

### Step 20. Pack conversions: tables, API, line columns (2.4)

**Goal.** An owner defines that one peti of oil is 12 bottles, with versions, and posted lines can carry the entered quantity.

**Files.** Migration M10 (021). Create `services/api/qwiklog/platform/packs.py`. Change `platform/catalog.py` (`catalog()` adds `packs` per product), `main.py`, `api_models.py`.

**Contract.**
- `product_packs(shop_id, id uuid pk, product_id, label text, key text, state check in ('active','retired'), created_by, created_at)`, unique `(shop_id, product_id, key)` while active. `pack_versions(shop_id, id uuid pk, pack_id, revision int, factor numeric(18,6) check (factor > 0), created_by, created_at, superseded_at)`, unique `(pack_id, revision)`. A version is never updated except `superseded_at`. The pack's other names ("peti", "petiyan", "پیٹی") are **aliases of entity type `pack`** (step 15), owner-entered, so they share revisions, retirement and the version counter.
- `ledger_lines` gains `entered_quantity numeric(18,6)`, `entered_unit text`, `pack_version_id uuid`, `conversion_factor numeric(18,6)`, `price_per text check in ('pack','base')`, `entered_unit_price_paisa bigint`. **All six are null together or all set**, and when set `quantity = entered_quantity * conversion_factor` exactly (the checks fix the arithmetic whatever Python does). Lines posted before this migration have no entered quantity: the receipt shows the base quantity (section 8).
- API: `POST /api/products/{id}/packs {label, factor: "12", names?: ["peti","petiyan","پیٹی"]}` -> 201 `{id, label, factor, revision: 1, names, state}`. `PUT /api/packs/{id} {factor, expected_revision}` -> new version, old superseded. `POST /api/packs/{id}/retire` and `/reactivate`. `factor` is a decimal string with at most 6 decimals, above 0 and at most 1,000,000. `GET /api/catalog` rows gain `packs: [{id, label, factor, revision, names}]` (active only).
- Example: oil `Cooking Oil 1 L`, base unit `bottle`, pack `case` factor `12`; tea `Loose Tea`, base unit `kg`, pack `pao` factor `0.25`.
- Out of this phase: returns, counts and opening stock stay in base units.

**Tests.** `tests/platform/test_packs.py`: factor checks; a new version supersedes the old one and keeps its row; the all-or-none check; `quantity = entered * factor` is enforced by the database on a raw insert; two shops apart; a viewer refused. `tests/system/test_packs_api.py`: create, change factor (revision 2), retire, names appear as aliases of type `pack`.

**Exit check.** `T tests/platform/test_packs.py tests/system/test_packs_api.py`; the migration applies to a copy of the shared database.

**Stream.** A. **Depends on.** 15, 10.

### Step 21. Pack lines through preview, posting, reversal and receipts (2.4)

**Goal.** A sale or purchase line entered in a pack posts its base quantity, stores what was entered, and is unchanged by a later change of the pack.

**Files.** Change `ledger/review.py` (`LINE_FIELDS`: `pack_version_id`, `entered_quantity`, `price_per`, `unknown_unit`), `ledger/posting/__init__.py` (`insert_event` writes the new columns), `ledger/posting/merchandise.py`, `ledger/posting/reversal.py` (the reversal copies the columns), `ledger/reporting.py` (`receipt_detail`), `ledger/posting/base.py` (`stock_effects` shows base units).

**Contract.** A pack line in a draft payload: `{"product_id", "pack_version_id", "entered_quantity": "2", "price_per": "pack" | "base" | null, "unit_price_paisa": 120000, ...}`.
- `inspect_payload` reads the version row (it must be the pack's **current** version, else the issue "The size of this pack changed to {factor}. Check the line." and the card offers the new version), takes `factor`, and **derives `quantity = entered_quantity × factor`**, overwriting what the page sent. More than 6 decimals is the issue "This quantity has too many decimal places."
- `price_per` null is the issue "Is PKR {price} per {pack label} or per {base unit}?" until chosen. `price_per = "pack"`: `gross = round_paisa(entered_quantity × unit_price_paisa)` and the line's stored `unit_price_paisa` is `round_paisa(gross / quantity)`; `entered_unit_price_paisa` keeps the price per pack. `"base"`: `gross = round_paisa(quantity × unit_price_paisa)`. The paisa rounding rule is the existing half-up (`round_paisa`). Nothing is filled: the owner chooses.
- A line with no pack fields behaves exactly as today. Money, tenders, stock and journal code is unchanged (they see `quantity` and `gross_paisa`).
- `receipt_detail` lines add `entered_quantity`, `entered_unit`, `conversion_factor`; the page shows "2 case (24 bottle)". The stock report and summary stay in base units.
- Sales returns, purchase returns and counts copy nothing from the pack columns (null): a return is in base units.
- Example (acceptance): `Cooking Oil 1 L`, pack `case` = 12, purchase "2 case at PKR 1,200 per case", paid 1,000 cash, rest credit from Malik: `quantity` 24, `entered_quantity` 2, gross 2,400, supplier owed 1,400. Change the pack to 10 afterwards: that receipt still shows 2 case = 24 bottle at factor 12.

**Tests.** `tests/ledger/test_pack_lines.py`: the example above; the `pao` example (2 pao of tea = 0.5 kg at PKR 600 per kg: 300); `price_per` null blocks approval; a client-sent `quantity` that disagrees is replaced; a changed pack makes the old draft show the issue and a new version works; a reversal copies the columns and reverses stock exactly; a return against a pack line is in base units; the specification fixtures (sugar, milk) still pass; the invariant test (`tests/ledger/test_invariants.py`) with pack lines added to its seeded operations holds.

**Exit check.** `T tests/ledger tests/system/test_entries_api.py`; the invariant test across its 6 seeds.

**Stream.** A. **Depends on.** 20.

### Step 22. Ask view: entered quantity and unit (2.4)

**Goal.** Ask's lines show what was entered beside the base quantity. **Wait for migration 010.**

**Files.** Migration M11 (022); `tests/ask/test_views_*.py`; `ask/tools.py` descriptions if the tool exists.

**Contract.** `CREATE OR REPLACE VIEW ask.entry_lines` with `entered_quantity`, `entered_unit`, `conversion_factor` appended as last columns, `security_barrier` repeated. `ask.entry_lines.quantity` and `stock_delta` stay in base units. **Ask's stock tool answers in the base unit and says so** (its description and the reply already do, 4.3a; this step adds an `entered` mention to `entry_detail`). The sales and `ask.sale_lines` view are unchanged (they use base quantity, so a pack sale counts correctly). No new table is read, but the new `ledger_lines` columns need column-level `SELECT` for `qwiklog_ask_owner` (the existing `tenant_ask` policy on `ledger_lines` already applies).

**Tests.** In `tests/ask/test_views_*.py` (the exact-column test follows M11): a pack line shows 2 case, 24 bottle, factor 12 and a non-pack line shows nulls; no other shop's line shows; `security_barrier` is set. A tool test (if it exists): stock of the oil after the purchase is 24 bottle, not 2.

**Exit check.** `T tests/ask`.

**Stream.** A. **Depends on.** 010 merged, 21.

### Step 23. Web: packs and the unknown-pack question (2.4)

**Goal.** Define packs in the catalogue, see them on the card and the receipt, and answer "How many bottles are in one carton?".

**Files.** Create `components/Packs.tsx`. Change `Catalogue.tsx` (pack list per product), `Capture.tsx`, `EntryReview.tsx` (line shows "2 case = 24 bottle", the price-basis buttons "PKR 1,200 per case = PKR 100 per bottle" and "PKR 1,200 per bottle"; for `unknown_unit` an inline form "How many {base unit} are in one {unit}?" that calls `POST /api/products/{id}/packs` with the said word as a name and then re-edits the draft), `Receipt.tsx`, `lib/api.ts`.

**Contract.** The question text is fixed English with the said word filled in. A Roman Urdu question is task 3.3's job (code-made questions and a typed reply); recorded in section 9, risk 9. Phase 3's `clarify` field `line:N:unit` (A11) names this question on a draft, so a Telegram or typed reply can use it later; the form here does not wait for it.

**Tests.** `e2e/packs.spec.mjs`: define case = 12; draft "2 petiyan" shows 24 bottles; tap per case; approve; receipt shows 2 case (24 bottle); change the pack to 10; the receipt is unchanged; an unknown "carton" asks, defines it and continues.

**Exit check.** `make -C ops e2e`, `npm test --prefix apps/web`, typecheck.

**Stream.** C. **Depends on.** 21, 14.

### Step 24. Drafts: list, resume, discard, stale (2.5)

**Goal.** The owner finds an abandoned draft, resumes it, or discards it, and a correction leaves no unusable replacement draft.

**Files.** Migration M12 (023). Create `services/api/qwiklog/ledger/open_drafts.py`. Change `ledger/drafts.py`, `ledger/entries.py`, `ledger/settlements.py`, `ledger/posting/__init__.py` (`confirm`), `main.py`, `api_models.py`.

**Contract.**
- `ledger_drafts.status` check gains `'discarded'`; new columns `discarded_at timestamptz`, `discarded_by uuid`; `qwiklog_check_draft_transition` (002) allows `draft -> discarded` and nothing out of it; the writer's `UPDATE` grant becomes `(version, status, discarded_at, discarded_by)`. Revisions are kept; nothing is deleted. A posted draft cannot be discarded.
- `GET /api/drafts?status=open` (owner, `entry.draft`) -> `[{id, version, kind, text, total_paisa, issues: n, created_at, updated_at, stale, replaces_event_id}]`, newest first. `kind` is the entry kind, `sale`, `purchase`, a settlement kind or `reversal`. `updated_at` is the newest revision's time. `stale` is true when older than `QWIKLOG_DRAFT_STALE_DAYS` (default 2). Flagged, never deleted.
- `GET /api/drafts/{id}` -> the same card body its creator returned (`Draft`, `SettlementPreview` or `EntryPreview`), recomputed against the books as they are now and **not saved** (factor the compute out of `_save_merchandise`, `_save` and the settlement preview). 404 when not open.
- `POST /api/drafts/{id}/discard {version}` -> 204; 409 when posted or the version is stale. Discarding a **reversal** draft also discards every open draft that replaces the same entry; discarding a replacement draft alone is allowed.
- `confirm()` of a reversal **without** `replacement` discards any open replacement draft of that entry in the same transaction (audit event `draft.discarded`). This closes build plan section 18 item 4 and Phase 1 issue 10.
- Audit: `gateway.audit("draft.discarded", draft_id=…, count=…)`.

**Tests.** `tests/system/test_drafts_api.py`: list shows a sale, a payment, an expense and a correction draft; a viewer gets 403; another shop's draft is invisible; stale flag after time is moved with a settings override; resume returns a card and posts after an edit; discard then confirm is 409; discarding a reversal clears its replacement; confirming a reversal without its replacement leaves no open replacement; a raw `UPDATE` to `status = 'posted'` out of `discarded` is refused. `tests/platform/test_draft_discard.py`: the transition rules and grants. `tests/ledger/test_corrections.py` passes.

**Exit check.** `T tests/system/test_drafts_api.py tests/platform/test_draft_discard.py tests/ledger/test_corrections.py`.

**Stream.** A. **Depends on.** 7 (owner-only read policy).

### Step 25. Web: the Drafts page (2.5)

**Goal.** A page that lists open drafts, flags stale ones, and resumes or discards each.

**Files.** Create `components/Drafts.tsx`. Change `app/page.tsx` (new page "Open drafts" with a count badge), `Capture.tsx`, `OtherEntries.tsx`, `PaymentReview.tsx`, `Correction.tsx` and `Adjust.tsx` (each accepts an initial server preview and opens it), `lib/api.ts`.

**Contract.** Resume routes by `kind`: a sale or purchase to New entry, a payment to its payment card, the five entry kinds to Other entries, a reversal to Returns and corrections. Discard asks once. A stale draft shows its age and "Discard" first.

**Tests.** `e2e/drafts.spec.mjs`: leave a draft, reload, find it, resume, post; discard another; leave a "reverse and replace" correction, discard it and see both gone.

**Exit check.** `make -C ops e2e`, `npm test --prefix apps/web`, typecheck.

**Stream.** C. **Depends on.** 24.

### Step 26. Entry reads aliases (2.6)

**Goal.** The entry graph uses the shop's aliases and the collision rule, records which alias matched, and offers "remember this name" its inputs.

**Files.** `services/api/qwiklog/vocabulary/lookup.py`, `capture/guard.py`, `capture/graph.py` (only the lookup node's call), `tests/capture/test_guard_aliases.py`, `tests/replies.json`, `evals/entry/dev.jsonl`. The teas come from Track E's catalogue `evals/catalog/dev-3.json` (three teas), which this step uses and does not own. **Touches files 3A changes; start after 3.1 and 3.2 merge (section 11).** No prompt or schema changes.

**Contract.**
- `lookup.find` records gain `alias_id: str | None`, the active alias that matched exactly (none when the name matched). `exact` stays as defined. The arrays already hold active aliases only, so a retired alias stops resolving with no further change. Retired records are skipped (step 11).
- `guard.draft` stores `mention` (the phrase the model quoted for the line's product) and `alias_id` on each line, and `party_mention` and `party_alias_id` on the draft, when the chosen record was found by that alias. A choice the review made for a mention that is not an exact name or alias keeps its warning (register, existing row).
- A vocabulary snapshot: `graph.run(..., snapshot=None)` passes it to `lookup.find` (research can freeze one). Default none.
- **Cases (build plan acceptance).** (1) "laal patti" with two teas that both carry it: both are exact, the card offers both with their pack sizes and no product is chosen. (2) The owner picks one and remembers the name (step 16); a later "laal patti" sentence on a catalogue where only that product holds it resolves, and the line carries `alias_id`. (3) After the alias is retired the same sentence offers the records again, and the earlier receipt still shows its product. (4) The same word in another shop changes nothing.

**Tests.** `tests/capture/test_guard_aliases.py` with recorded replies for the cases above (added to `tests/replies.json`); `tests/system/test_phase2_acceptance.py` (case 2 and 3 end to end through HTTP); `evals/entry/dev.jsonl` gets 3 cases, on the `dev-3` teas.

**Exit check.** `T tests/capture tests/system/test_phase2_acceptance.py tests/platform/test_vocabulary.py` and `python -m evals.run --suite graph --replies evals/replies/graph-smoke-run2.jsonl` still runs offline from recorded replies (the scorer's CI form; the `--replies` file stays until Track E E5 fixes the default). `run.score` skips cases with no saved reply, so the exit reads the "not run" count: it must be 0 for the cases this step adds, or their replies are added to the file.

**Stream.** A. **Depends on.** 15, 16, 11, and 3.1 and 3.2 merged.

### Step 27. Entry reads packs (2.6)

**Goal.** A unit the model quoted is matched to the product's packs by exact comparison, and the draft converts the quantity.

**Files.** `vocabulary/lookup.py` (records for products carry `packs: [{pack_version_id, label, factor, names}]`, current versions only), `capture/guard.py` (the unit block at "No unit said means the product's base unit"), `platform/catalog.py` and `ledger/review.py` (the `base_unit` calls go), `qwiklog/units.py` (deleted), `apps/web/components/Catalogue.tsx` (the unit of a new product is chosen from a fixed list, with no spelling table), `tests/capture/test_guard_packs.py`, `tests/replies.json`, `evals/entry/dev.jsonl`.

**Contract.**
- After a product is chosen, the quoted unit (`line.unit`, a phrase already checked to be in the words) is compared with the pack label and the pack's alias phrases using `normalize` equality. **Exact match only: a fixed lookup on the word the model quoted, never a search and never a choice the owner did not confirm** (a registered word-list exception, section 8). A match gives `pack_version_id` and `entered_quantity` (the quantity as the guard read it), and `quantity` is derived (step 21). Until this step, `qwiklog/units.py` (Phase 3 B2; the unit table moved out of `capture/vocab.py`) still decides "this is the base unit". **This step removes it** (a registered, time-limited word-list exception): each product's base-unit spellings must already exist as owner-confirmed pack names with factor 1 (section 9, risk 8), and the base unit is then recognised by the same exact pack match as any other unit.
- A unit that is neither the base unit nor a pack of that product keeps blocking, and the line gains `unknown_unit` (the quoted word), so the card asks "How many bottles are in one carton?" (step 23). The line's price is not filled.
- **Price basis.** For a pack line the guard never fills a price basis from the words: `price_per` stays null and the card offers the two readings for a tap (step 21). A catalogue price (no price said) is the product's sale price per base unit with `price_source = "catalogue"` and `price_per = "base"`, marked as today; this extends the existing register row.
- The review's labels and the read node's prompt are unchanged, so no model change and no re-evaluation is needed. If the owner's taps show the basis is almost always "per pack", a model-proposed basis (still a tap, never filled) is decided after Track E measures it (section 9).
- **Cases (build plan acceptance).** "Malik se tel ki do petiyan 1200 rupay peti lein, 1000 cash diye, baqi udhaar" with `case` = 12 and the names "peti", "petiyan": 24 bottles, purchase 2,400 after the tap, paid 1,000, Malik owed 1,400. "Ali ko laal patti do pao di, chhe sau kilo, cash" with two loose teas and `pao` = 0.25 kg: a choice of tea first; then 0.5 kg at PKR 600 per kg = 300 cash; only the chosen product's stock falls. "2 carton chai" with no carton pack asks the pack question.

**Tests.** `tests/capture/test_guard_packs.py` (recorded replies, never Groq); `tests/system/test_phase2_acceptance.py` (the "2 petiyan" case through HTTP, then a pack change leaves the receipt unchanged); the `pao` case in `evals/entry/dev.jsonl`.

**Exit check.** `T tests/capture tests/system/test_phase2_acceptance.py`; `python -m evals.run --suite graph --replies evals/replies/graph-smoke-run2.jsonl` offline, with the "not run" count 0 for the added cases (or their replies added); and `grep -rn base_unit services/api/qwiklog evals` (from the repository root) finds nothing.

**Stream.** A. **Depends on.** 21, 26, and Phase 3 B2 merged (it creates `units.py`) and the owner's confirmation of the base-unit pack names.

### Step 28. Entry uses remembered number phrases (2.6)

**Goal.** A spoken number whose exact words the shop remembered is offered for a tap with no number-reader call.

**Files.** `capture/graph.py` (`_numbers` node), `capture/numbers.py`, `capture/guard.py`, `tests/capture/test_graph.py`, `tests/capture/test_numbers.py`, `tests/replies.json`. **Decide the exact edit after 3.1 merges** (it rewrites the number reader). The match uses `qwiklog.text.normalize`.

**Contract.** For each field that would go to the number reader, if `normalize(quote)` equals the key of an **active** number phrase of that field in the shop, the reader call for that field is skipped and the stored value is offered as the reader's suggestion (`spoken_price` / `spoken_quantity` with `source: "remembered"`). **It is never filled.** If every field is covered the reader call is not made at all. Matching is exact string equality on the quote the read step returned; the phrase is never searched for inside other words. A retired phrase is ignored.

**Tests.** `tests/capture/test_graph.py`: with "pachpan" remembered as 5,500 paisa the graph makes no number-reader call, the card offers PKR 55 and fills nothing; "pachpan" in a longer quote does not match; a retired phrase makes the reader run; another shop's phrase does not apply. The gateway stub asserts the call count.

**Exit check.** `T tests/capture`; the recorded-reply graph scorer reports fewer reader tokens on the repeated-phrase cases.

**Stream.** A. **Depends on.** 18, 27, and 3.1 merged (or agreed).

### Step 29. Acceptance and close

**Goal.** Run the build plan's acceptance list, record the phase.

**Files.** Create `tests/system/test_phase2_acceptance.py` (the HTTP cases that are not already there), `apps/web/e2e/phase2.spec.mjs`. Edit `README.md` (sign-in instructions replace the token text; the migration 005 paragraph), `db/README.md` (derived alias arrays, roles), `QWIKLOG_BUILD_PLAN.md` (phase log row, section 17 rows, section 3 register, sections 1 and 8's "roles in the API" item), `docs/decisions/003-accounts.md` (final), `docs/Phase 2 Docs/phase-2.md` (the log).

**Contract (acceptance, from build plan section 9).**
1. A new user registers, creates a shop, adds products and parties, enters opening balances and posts a sale, all in the browser with no seed (`phase2.spec.mjs`).
2. A second user is invited as viewer, cannot post or spend quota (`/api/ask` is 403), and the page shows no forms they cannot use. **The viewer and Ask decision is recorded** (ADR 003 D10, section 17).
3. Editing a product's name or price leaves past receipts as posted (step 10). A retired product cannot be sold, appears in old reports, and can be found by Ask (step 13 view test).
4. The alias cases of `refinement/language.md` (step 26) and "2 petiyan" (step 27).
5. An abandoned draft is found, resumed and posted, or discarded (step 25).
6. An owner-made expense category is used, and Ask's expense tool offers it (steps 12, 13).

**Tests.** The two new files above plus the full suites.

**Exit check.** `make -C ops test`, `make -C ops lint`, `npm test --prefix apps/web`, `npm run typecheck --prefix apps/web`, `make -C ops e2e`, `npm run build --prefix apps/web`, and the pilot CI runs. Then a code review of the phase diff and a manual run of the six acceptance items in the browser against the real backend (build plan section 5, steps 4 and 5).

**Stream.** C with the lead. **Depends on.** all.

## 7. Live-model spend

Phase 2 builds with recorded or hand-written replies. Tests and CI never call Groq. Only two checks use a model, each needing the owner's go-ahead, run one at a time on the second account's research allowance (build plan section 18). All live runs of the build share that account's research counter: one run a day, in the build plan's order (G1 check; R0.0 qualification; Phase 4 periods; 3A L1 to L3; Ask hostile and development sets on `gpt-oss-20b`; 3A L4 to L7; R0.6; Ask on Qwen; 3B; voice; R2), and these two checks fall after the runs ahead of them.

| Run | Tokens | Model | Allowance | Days | Needs |
| --- | --- | --- | --- | --- | --- |
| Steps 26 and 27: the 6 new entry cases (3 alias, 2 pack, 1 unknown pack) through the whole graph, to confirm the guard behaves on real replies | about 15,000 (6 × 2,500) | the entry model at that time (Qwen, JSON-object mode) | `QWIKLOG_RESEARCH_DAILY_TOKENS` default 50,000 is enough | 1 | go-ahead; after step 27 |
| Step 28: 10 sentences twice, before and after remembering their phrases, to measure the reader tokens saved | about 31,000 | the entry and number-reader models | raise the research allowance to 40,000 for the day | 1 | go-ahead; after step 28 and 3.1 |

## 8. Fallbacks (register in build plan section 3)

| Fallback | Action | Trigger, what happens, why |
| --- | --- | --- |
| "If browser storage is blocked, the sign-in is silently not remembered after a reload" (a silent `catch {}` around `sessionStorage` in `apps/web/app/page.tsx`) | **Remove (step 8)** | The cookie replaces `sessionStorage`; there is nothing to fall back from. A notice is added: a refused cookie shows "Sign-in was not kept" instead of nothing |
| An actor made before Phase 2 (by `create-shop` or `seed-demo`) has no user and keeps working with its bearer token | **Add, keep** | Trigger: a request with that token. Happens: it works as an owner of its shop, with no session. Why: API clients, the test suite and the operator's shops. Sign-in for such a shop needs `adopt-shop` (D12) |
| A name, pack or unit that matches an owner-confirmed record exactly (an alias, a pack label or pack name, a unit) is taken by a fixed lookup (steps 26, 27) | **Add, keep** | Trigger: the model's quoted word equals, after `normalize`, a name the owner confirmed. Happens: the record is offered or filled as the guard already allows; no search, no guess. Why: the owner confirmed the name, so matching it is arithmetic on text, not reading language |
| A remembered number phrase (step 28) | **Add, keep** | Trigger: the model's quote equals an active phrase of that field. Happens: the number reader is skipped and the stored value is offered for a tap, never filled. Why: saves tokens on words the owner already settled |
| Word-list exceptions, registered and time-limited | **Add** | `qwiklog/units.py` (the unit table, Phase 3 B2): removed in step 27, exit grep `base_unit`. The duplicate warning by `pg_trgm` (step 11): a fixed lookup that only warns and never chooses, tested. The `aur`/`and` count in `gateway.output_cap`: Phase 3 A8 removes it (exit grep: no `aur` in `gateway.py`) |
| A posted line with no entered quantity (every line before step 20, and every line not entered in a pack) shows the base quantity | **Add, keep** | Trigger: `ledger_lines.entered_quantity` is null. Happens: receipts and Ask show the base quantity and unit. Why: old lines cannot be rebuilt, and most lines are in the base unit |
| A sale with no stated price takes the catalogue price, marked as such | **Extend the existing row** | For a pack line the price is the catalogue price per **base** unit with `price_per = "base"`, and the card still marks it. No new behaviour for lines with no pack |
| `products.aliases` and `parties.aliases` are kept as a derived list of active aliases | **Not a fallback** (a stored copy), documented in `db/README.md` | The table is the truth; readers use the copy |

No other fallback is added. A failed sign-in, an expired session, a missing CSRF token, an unknown pack, a retired product and a stale pack version each fail with a clear message and nothing is substituted. Nothing here adds a substitute for a model.

## 9. Risks, and what is decided only after an earlier result

| # | Risk | Mitigation or decision |
| --- | --- | --- |
| 1 | The credential change touches every endpoint and the audit helpers | Step 1 changes types only and keeps `str` accepted; the full suite is the check |
| 2 | Cookies behind the Next.js rewrite: which `Origin` and `X-Forwarded-For` the proxy forwards, `Secure` on plain `http` | Step 3 proves it with a test against the real dev server; `QWIKLOG_ALLOWED_ORIGINS`, `QWIKLOG_COOKIE_SECURE` and `QWIKLOG_TRUST_FORWARDED` are settings, and the packaging in Phase 6 sets them |
| 3 | `argon2-cffi` and its binary wheels on every supported Python (3.12 to 3.14); about 64 MiB per concurrent sign-in | Rate limits bound concurrent hashing; check CI and `pip-audit`; if a wheel is missing, stdlib `scrypt` is the alternative (ADR 003) |
| 4 | The reader role may miss a grant that only a rare endpoint path needs | Step 7's test runs every read endpoint on the reader and compares to the writer |
| 5 | Replacing `qwiklog_current_shop` changes the hot path of every row policy | Same signature; a before and after timing on the invariant test in step 2 |
| 6 | `ask` view migrations (steps 13, 19, 22; numbers 017, 020, 022) depend on how 4.1 reads base tables. Its design (`phase-4-ask.md`): views owned by `qwiklog_ask_owner`, filtered by `qwiklog_current_shop()`, with a `tenant_ask` policy and column-level grants per base table. Every **new** table an `ask` view reads (`expense_categories`, `aliases`) needs that policy and grant, and every **new column** (`retired_at`, the entered-quantity columns) needs a column grant, or the view fails or returns no rows | Read 010 before writing each; the view tests catch it (rows present for the right shop). Keep `security_barrier` on every replaced view (a replaced view loses options that are not repeated) |
| 7 | Price basis of a pack line cannot be known without reading the quote's unit | Owner taps in this phase (section 13, question 4). **Decide after Track E measures it** whether the review proposes the basis (still one tap), then re-evaluate that prompt change |
| 8 | `base_unit` (a word list: "botal" is a bottle) recognises a base unit today. Phase 3 B2 moves it to `qwiklog/units.py` as a registered, time-limited exception, and **step 27 removes it** | Before step 27, each product's base-unit spellings must exist as owner-confirmed pack names with factor 1. Never auto-created. **Decide with Phase 3** how the owner confirms them (a one-time list on the catalogue page is the likely form) |
| 9 | The unknown-pack question is fixed English here, not Roman Urdu | Task 3.3 (code-made questions and a typed reply) is where a question in the owner's language is built; its `clarify` field gains `line:N:unit` for this question. Not blocked |
| 10 | Merge and ordering with 3A: `capture/guard.py` and the number reader change in 3.1 and 3.2 | Steps 26 to 28 (Stream A) wait for those to merge or are done by the same person (section 11). Step 28's edit is decided after 3.1 |
| 11 | No verified identifier and no emailed reset: a forgotten password needs the operator | Accepted for development (D6). The lost-token problem for passwords is the same as today's. Revisit with Phase 6 packaging |
| 12 | Retiring needs zero stock or zero balance and may annoy an owner | The messages say what to do (count to zero, settle). Decided as in section 13, question 3 |
| 13 | Resume must route to five card types, each with its own state | Step 25 gives each card one `initial` prop; Capture.tsx is 1,029 lines, so touch only its draft state |
| 14 | History backfill dated `-infinity` and the as-posted receipt lookup | Tested in step 10 on a shop whose products were edited after posting |
| 15 | Applying 12 migrations (012 to 023) to the shared database | Apply each only after it merges, after `pg_dump`; the upgrade tests (`tests/platform/test_ledger_upgrade.py` pattern) get one for M5 (016) and M10 (021), because they change `ledger_journal` and `ledger_lines` |
| 16 | Contiguous numbering: `manage.migrate` refuses a gap, so 012 cannot merge before 010 and 011, and each later one waits for the one before. Phase 3's 024 waits for 023 | Stream A plans steps 2 to 7 from week 5, after 010 (week 1) and 011 (week 3). A migration that is ready early waits in its branch; renumber only a file never applied anywhere |
| **Decide after** | Derived alias arrays: keep or drop. **After Phase 4's views have been stable.** Session length and cookie defaults for a hosted shop: **after the first packaged run (Phase 6).** Whether `lookup.find`'s unused `snapshot` argument is wired into Ask: **in 4.6.** Reader-role speed on long histories: **Phase 6 release work** |

## 10. Test map

| Area | New files |
| --- | --- |
| Accounts and sessions | `tests/platform/test_credential.py`, `test_accounts_db.py`, `test_password.py`, `test_manage_accounts.py`, `test_reader_endpoints.py`; `tests/system/test_auth_api.py`, `test_tokens_api.py`, `test_shops_api.py`, `test_members_api.py` |
| Catalogue | `tests/platform/test_catalogue_maintenance.py`; `tests/system/test_catalogue_api.py`; `tests/ledger/test_retired_products.py`, `test_receipts_as_posted.py`, `test_expense_categories.py` |
| Vocabulary and packs | `tests/platform/test_aliases.py`, `test_vocabulary_snapshot.py`, `test_number_phrases.py`, `test_packs.py`; `tests/system/test_aliases_api.py`, `test_number_phrases_api.py`, `test_packs_api.py`; `tests/ledger/test_pack_lines.py` |
| Drafts | `tests/platform/test_draft_discard.py`; `tests/system/test_drafts_api.py` |
| Entry | `tests/capture/test_guard_aliases.py`, `test_guard_packs.py`; changes to `test_graph.py`, `test_numbers.py`; `tests/replies.json` |
| Ask views | the 4.1 view test file (steps 13, 19, 22) |
| Acceptance | `tests/system/test_phase2_acceptance.py`; `apps/web/e2e/auth.spec.mjs`, `members.spec.mjs`, `catalogue.spec.mjs`, `aliases.spec.mjs`, `packs.spec.mjs`, `drafts.spec.mjs`, `phase2.spec.mjs`; `apps/web/tests/session.test.mjs` |

## 11. Sequencing with other work

- **Phase 4 task 4.1 (010)** goes first on Stream A, so steps 13, 19, 22 are the last of their groups. Step 1 (no migration) is done in week 2, before Phase 4 step 7. Steps 2 to 12, 14 to 18, 20, 21, 23 to 25 do not need 010's content, but their migrations number after it and wait for 010 and 011 to merge (section 5).
- **3A (tasks 3.1, 3.2)** changes `capture/guard.py`, `capture/numbers.py`, `capture/review.py` and `capture/graph.py`. Steps 26 to 28 are Stream A's (moved from Stream B, 5 December). Start step 26 after 3.1 and 3.2 merge, or have the same person do both; do not run them in parallel on the same files.
- **Phase 6** needs steps 3, 4 and 24 (linking and `GET /api/drafts/{id}`) but does not wait for the rest.
- Streams A and C: steps 8 and 9 (web sign-in) block no backend step; steps 14, 17, 23, 25 need their backend step first.

## 12. Found on the code that differs from the approved plan

These do not change the plan's scope. They are work the plan did not list.

1. **2.1c needs a migration.** The reader has no grant on the drafts, revisions or allocations tables, on `ledger_journal.category`, or on most `ledger_events` and `ledger_lines` columns (002, 009). "Read-only endpoints use the reader role" cannot be done without new column grants and policies (M3, step 7). The plan lists no migration for it.
2. **Row-level security does not key on the actor today.** The policies call `qwiklog_current_shop()`, which checks a bearer digest in `app.token_hash` (001), and the owner rule calls `qwiklog_actor_can_write()` (005). Both must accept a session digest (step 2). Without this a session cannot read a single row.
3. **Owner-made expense categories touch more than the plan says.** The fixed list is in five places: the `ledger_journal_category` check (009), `ledger/posting/expense.py`, `ledger/reports.py` (including a fixed `array_position` ordering in `profit`), `api_models.ExpenseInput` and `apps/web/lib/api.ts`. The knowledge base plan also has a fact check against the nine (step 12).
4. **"Receipts show what was posted" is not true today for names.** `reporting.receipt_detail` reads the product name from the current `products` row (`ledger/reporting.py`). A rename would change old receipts. Step 10 adds the history table and an as-posted lookup. Prices are already stored on the line.
5. **`shops` and `shop_credentials` have no INSERT for the application roles**, so "shop creation" and "token issue" need definer functions (steps 4, 5).
6. **A line quantity in a pack has an unsolved price unit.** "chhe sau kilo" prices per kilo while the quantity is in pao, and "1200 rupay peti" prices per pack. The plan does not say how the unit of the price is known. Without a decision the books could be wrong by a factor of 12 with no warning. Step 21 and 27 make the owner choose (section 13, question 4).
7. **Phase 1's `base_unit` word list stays in use** (see risk 8). Phase 3 B2 moves it to `qwiklog/units.py`; removing it in step 27 breaks unit recognition unless the packs exist first.
8. **Aliases are arrays today.** `products.aliases` and `parties.aliases` are read by `lookup.py`, `catalog()`, the guard, the web and (planned) 010's views. Step 15 keeps the arrays as a derived copy so none of those change.
9. The plan's `ask.aliases` view is redundant with the array columns on `ask.products` and `ask.parties`, but it adds entity type and ID in one searchable place. Kept as planned (step 19).

## 13. Questions for the owner

1. **Viewers and Ask.** Record "viewers cannot ask; they read the books only" as the Phase 2 decision (D10, section 17)? *Recommend yes.*
2. **Passwords without email.** Accept unverified email or phone identifiers, one-time invitation links, and a password reset done by the operator (no email or SMS, zero spend)? *Recommend yes for development.*
3. **Merging and retiring.** No party merge: retire the duplicate (its balance must be zero) and move its names to the other party as aliases; a product retires only at zero stock. Agree? *Recommend yes.*
4. **Price of a pack line.** The owner taps "per case" or "per bottle" on every pack line for now; a model-proposed basis (still a tap) is considered after Track E measures it. Agree? *Recommend yes: a wrong guess is a factor-of-12 error.*
5. **Shops made by the command line.** The operator links them to a user with `adopt-shop`; there is no claim screen in the browser. Agree? *Recommend yes.*
6. **Who builds steps 26 to 28** (they touch `capture/` with 3A). Settled in the 5 December council: Stream A, after 3.1 and 3.2 merge.
