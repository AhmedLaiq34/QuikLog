# ADR 003: Accounts, sessions and who may use which credential

Status: **accepted, 6 December 2026.** The project lead confirmed that the owner agrees and asked for the work to go ahead, so the recommendations of the [Phase 2 plan](../implementation/phases/phase-2-accounts.md), section 4, are the decisions (its section 13 questions 1, 2 and 5 take the defaults: D10, D6 and D12 below). Step 1 built the credential type; step 2 builds the accounts, sessions and migration 012; steps 4 to 6 build shops, members, invitations and tokens on migration 013. An owner's answer that differs later changes this ADR first.

## Context

Today a shop is made by a command, which prints a bearer token. Every request carries that token. `platform/db.py` hashes it, `public.qwiklog_authenticate` finds the shop and the actor, and row-level security reads `app.shop_id` and `app.token_hash`. There are no people, no passwords and no sign-in. A person cannot see whether they are the owner, and a leaked token is the whole shop.

Phase 2 adds people (owners and viewers), sessions, several shops per person, invitations and API tokens. It must also keep three properties:
- zero spend: nothing is sent by email or SMS
- the reader role stays read-only
- a leaked API token cannot mint more access

## Options considered

- **Bearer tokens for everyone, kept in the page.** This is today's model. It is rejected for people: a token in page storage can be read by any script on the page, and it cannot be told apart from an API client's token.
- **Signed stateless tokens (JWT).** Rejected: they cannot be revoked before they expire, and revocation is needed on sign-out, on a password change and when a member is removed.
- **An opaque session ID in an HttpOnly cookie, with only its digest stored.** Chosen. It is the same pattern as today's bearer tokens, revocable, and invisible to page scripts.

## Decision

| # | Point | Decision |
| --- | --- | --- |
| D1 | Who uses which credential | People use a session cookie. A bearer token is only for API clients and Telegram linking. **A bearer token cannot manage members, invitations or tokens**, so a leaked API token cannot mint more access. `/api/telegram/*` (Phase 6) is exempt, because it takes its own scoped link tokens |
| D2 | Session token and storage | An opaque 256-bit random value (`secrets.token_urlsafe(32)`). Only its SHA-256 digest is stored, in `user_sessions`, as for bearer tokens today. Stateless tokens are refused because they cannot be revoked |
| D3 | Lifetime and revocation | Sessions expire absolutely after 7 days (`QWIKLOG_SESSION_HOURS=168`). **There is no sliding renewal**, because renewing would write on every read and break the read-only reader role. Each sign-in makes a new session. A session is revoked on sign-out, on a password change (all other sessions), when the member is removed, and by "sign out everywhere" |
| D4 | Cookie | The cookie is `qwiklog_session` with `HttpOnly; SameSite=Lax; Path=/; Max-Age`. It is `Secure` unless `QWIKLOG_COOKIE_SECURE=0` (local `http`). The page and the API share one origin through the Next.js rewrite (`apps/web/next.config.mjs`) |
| D5 | Password hashing | Argon2id with `argon2-cffi` (free, MIT), using the library's default parameters (RFC 9106 low-memory profile). A hash is redone at sign-in when `check_needs_rehash` says so. Passwords are 10 to 128 characters, with no composition rules and no common-password list (that would be a word list). An unknown identifier is checked against a fixed dummy hash, so timing does not show which identifiers exist. This adds a dependency, so `uv.lock` is updated and CI runs `pip-audit` |
| D6 | Identifier, verification and reset (**owner question 2**) | The identifier is an email address or a phone number, shape-checked only: an `@` and a plausible form, or 7 to 15 digits with an optional `+`. It is stored normalised (email lowercased, phone as digits). **There is no verification and no reset by email or SMS** (zero spend). **Registration does not reveal whether an identifier is taken.** **Invitations use a one-time code that the owner hands over, never a match on the identifier.** A lost password is reset by the operator: `manage.py reset-password` prints a one-time code, shown once, which is redeemed at `POST /api/auth/reset`. Invitation and reset codes carry at least 128 bits. Only their digests are stored, and redeeming them is rate limited (D8) |
| D7 | CSRF | Every cookie request that is not GET, HEAD or OPTIONS must pass three checks: `SameSite=Lax`, an `Origin` in `QWIKLOG_ALLOWED_ORIGINS` (default `http://127.0.0.1:3000,http://localhost:3000`), and an `X-CSRF-Token` header equal to the token stored on the session row. That token comes from `GET /api/session` and is kept in page memory, never in storage. Bearer requests are exempt, because they carry no ambient credential. Sign-in and register have no session yet, so they get the Origin check and JSON-only bodies |
| D8 | Rate limiting | Limits are kept in PostgreSQL (`auth_events`), so several API workers agree. Identifiers and IPs are stored as digests. The limits, per 15 minutes unless stated:<br>• sign-in: 5 failures per identifier (then 429 with `Retry-After`) and 30 failures per IP<br>• register: 5 per IP per hour<br>• invitation accept and reset redeem: 10 failures per IP each<br>The IP is the first `X-Forwarded-For` entry only when `QWIKLOG_TRUST_FORWARDED=1`. The default is off |
| D9 | Database trust | `users`, `user_sessions`, `auth_events`, `password_resets` and `invitations` have no grant for `qwiklog_writer` or `qwiklog_reader`. They are reached only through `SECURITY DEFINER` functions with a pinned `search_path`, like `qwiklog_authenticate` today. A function that acts for a person takes the session digest and checks it again inside. Row policies read `app.session_hash` beside `app.token_hash` |
| D10 | Roles, capabilities, Ask (**owner question 1**) | The roles stay owner and viewer, and a shop may have several owners. A new capability, `members.manage`, is for owners using a session credential only. **Viewers cannot ask:** Ask needs `model.use`, which only owners have, and every question spends the shop's allowance. Viewers read the books (`shop.read`). Revisit only if a viewer need appears. **Final (step 6):** `ROLE_PERMISSIONS["viewer"]` stays `{"shop.read"}`; `tests/system/test_members_api.py` checks a viewer gets 403 on Ask, drafts, entries, products, corrections, tokens, invitations and members, and 200 on the read endpoints |
| D11 | More than one shop | A person may belong to several shops. The session row holds the active shop (`shop_id`), which is null until one is chosen or created. `POST /api/session/shop` switches it |
| D12 | Shops made before Phase 2 (**owner question 5**) | The operator links an existing shop to a person with `manage.py adopt-shop --shop-id --identifier`, which adds the person as an owner member. There is no claim screen in the browser. The old token actor stays an owner, and actors with no user keep working with their bearer token |
| D13 | Audit | `auth_events` gets a row for each of these: register, sign-in (succeeded or failed), sign-out, password change, invitation accept, member removal, and token issue or revoke. `purge-audit` also deletes events older than the retention days |
| D14 | Telegram linking | Not decided here; it belongs to Phase 6. Tokens carry `label` and `created_by` so that a link can be traced. D1 exempts `/api/telegram/*` from the bearer rule |

## What step 1 builds (no behaviour change)

- `platform/db.py`:
  - `Credential(kind, secret)`, a frozen dataclass. `kind` is `"bearer"` or `"session"`. It has a `digest` (SHA-256 hex), and its `repr` never shows the secret.
  - `session(credential, ...)` also takes a plain `str` and treats it as a bearer token, so older callers keep working. It sets `app.token_hash` or `app.session_hash` (the unused one is the empty string), and also `app.actor_id`.
  - A session credential is refused with 401 until step 2 adds `user_sessions`.
- `main.py`: the `Token` dependency becomes `Cred = Annotated[Credential, Depends(credential)]`. `credential()` returns the bearer form only, until step 3 reads the cookie.
- `ai/audit.py`: `interpretation(cred, ...)` and `question(cred, ...)` pass the credential through.

Phase 4's `AskReader`, `answer` and the thread take a `Credential`. They do not take a token string.

## Consequences

- One new dependency (`argon2-cffi`, step 2). No paid service.
- A lost password needs the operator, which is acceptable for development. Before a public release, the owner decides whether to add a paid email or SMS reset, which would be a new ADR.
- Every query path must set both hashes, and policies must accept either one. Step 2's tests cover the session path for every policy function, and Phase 2 step 7 tests the Ask handshake for both credential forms.
- No sliding renewal means a person signs in again after 7 days, even when active.
