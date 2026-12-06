# Engineering evidence

What a reviewer can check in this repository for continuous integration, packaging, secrets, observability and
deployment. Every claim names the file that shows it. Written 6 December 2026 (Asia/Karachi).

## 1. Continuous integration

One workflow, `.github/workflows/ci.yml`, runs on every pull request and every push to `main`. It uses free-plan
features only: standard `ubuntu-24.04` runners and no repository secrets. Pull requests are merged only when it
is green.

| Job | Steps |
| --- | --- |
| `verify` | PostgreSQL 16 as a service container; `scripts/check_commits.sh` (migrations are append-only, one author per commit); `uv sync --locked` and `npm ci`; `ruff check`; dependency audits (`pip-audit`, `npm audit --audit-level=high`); `manage provision` and `manage migrate` (roles and schema from scratch); the backend test suite (`pytest`, unit, database and system tests); the research pilot output compared byte for byte with `research/results/dev-pilot-1-offline.json`; web unit tests, production build and `tsc` type check; Playwright browser tests against the real API and a throwaway database |
| `images` | Runs when packaging inputs change (`ops/`, `services/`, `apps/web/`, `db/`, `compose.yaml`, `.dockerignore`, the workflow). Builds both images, starts the whole Compose stack with `docker compose up -d --wait --build`, runs `ops/smoke.sh`, prints logs on failure, and removes the stack with `docker compose down -v` |

No test calls Groq. Model calls are answered by recorded replies (`tests/replies.json`, `tests/groq_stub.py`) or
by a scripted agent (`tests/ask/scripted.py`), which stub the HTTP call below the gateway, so the gateway's quota
store and the audit rows still run for real.

## 2. One-command start (Docker Compose)

`compose.yaml` at the repository root packages the product: PostgreSQL 16, a one-shot `migrate` service (roles,
then migrations), the API (`ops/Dockerfile.api`), the Next.js dashboard (`ops/Dockerfile.web`) and a Caddy HTTPS
proxy (`ops/Caddyfile`).

```sh
python3 scripts/configure.py        # once: writes .env (mode 0600) with fresh passwords and a shop token
docker compose up -d --wait         # builds the images on first run, then waits for every health check
ops/smoke.sh                        # optional end-to-end check
# open https://localhost:8443
```

Hardening in the Compose file: every service drops all Linux capabilities and sets `no-new-privileges`; the API,
dashboard, proxy and migrate containers have read-only root file systems; only the proxy publishes ports, and on
`127.0.0.1` unless `QWIKLOG_BIND_ADDRESS` says otherwise; the API has a memory limit; each service has a health
check, and the proxy starts only when the API reports ready (`/api/ready`: database, quota store and follow-up key).

## 3. Secrets

- `.env` holds every secret (database passwords, the Groq key, the demo shop token). It is in `.gitignore` and
  `.dockerignore`. `.env.example` lists every setting with empty values and the comment "Never commit .env or put
  a key in this file".
- No secret is in `compose.yaml` or in an image. Each service lists the variables it receives (no `env_file`), so
  the database never sees the model key and the dashboard sees no secret. `ops/smoke.sh` checks that no `.env` is
  inside either image.
- CI has no secrets: its database password is a throwaway value for the service container.
- History scan, run on 6 December 2026 over every commit on every branch:
  `git log -p --all | grep -ciE "gsk_[A-Za-z0-9]{20}"` gives **0** (no Groq key pattern anywhere in history).
- Credentials in the database are stored as digests only: shop API tokens and invitation codes as SHA-256, passwords
  with a slow hash (`services/api/qwiklog/platform/passwords.py`; `tests/system/test_members_api.py` checks that
  an invitation code is stored only as its digest).

## 4. Observability

Model calls go through one module, `services/api/qwiklog/ai/gateway.py`. Two stores record them.

**The gateway store** (SQLite, `QWIKLOG_GATEWAY_DB`, file mode 0600, shared by every API worker on the host):

| Table | What it holds |
| --- | --- |
| `calls` | one row per request reserved or sent: model, start time, tokens reserved and then used, output tokens, shop, actor, and whether it was product or research spending. It drives the per-minute and per-day limits (Groq's free-plan ceilings and the shop's own allowances) and survives a crash |
| `cooldowns` | per model, until when Groq said to wait after a 429 |
| `events` | an operational log keyed by a trace id, shop and actor. `gateway.audit()` accepts only a static event name and an allow-list of fields (status, role, model, reason, tool, prompt version, counts, `latency_ms`, `tokens`, `http_status`, record ids). It never stores the person's words |

Each call also records latency, total tokens, and, when Groq reports them, cached input tokens and reasoning tokens
(3A step A2).

**The audit store** (PostgreSQL, `services/api/qwiklog/ai/audit.py`, migrations 006, 007 and 011):

| Table | What it holds |
| --- | --- |
| `interpretations` | one row for each reading of words (an entry or an Ask question): workflow, the input text, the code version (a digest of the running package), model, `prompt_hash`, `schema_hash`, raw model output, the parsed result, issues, status (`ok` or `failed`) and the error. The words are committed before the model is called, so a failed call still leaves its row |
| `interpretation_steps` | one row per step of the entry graph or the Ask agent: node, input, model, prompt and schema hashes, raw output, parsed result, tokens, latency in milliseconds, status, error, and for Ask the tool name and a hash of its arguments |
| `questions` | one row per Ask turn: the question, the selection, the previous turn's id (a follow-up chain), the disposition (`answered`, `answered_unverified`, `clarify`, `refused`, `failed`), the plan, the evidence and the reply |

The audit tables are insert-only for the application role, protected by row-level security per shop, and a trigger
lets a row be completed once and never changed afterwards (`qwiklog_audit_once`, migration 006).
`manage purge-audit --days N` clears raw model replies and step inputs older than the retention period.

## 5. Public deployment

There is no permanent public deployment. The product runs from the Compose stack on one machine. For the demo, a
Cloudflare quick tunnel can expose the local proxy (`cloudflared tunnel --url https://localhost:8443`); its URL is
temporary, changes on every start, and works only while the laptop and the stack are running.

Status on 6 December 2026: the Compose stack is proven on every packaging change by CI's `images` job (build, start
with `--wait`, `ops/smoke.sh`). On the demo laptop, Docker Desktop 29.6.2 was started and the build was run with

```sh
docker compose --env-file <separate env file> up -d --build --wait
```

using a separate env file outside the repository (fresh database passwords, a new shop token, the Groq key), so the
development `.env` was not changed. The first build on the laptop was slow (the API image's `apt-get` step over a
slow connection), so a public tunnel URL is not recorded here; any URL given for the demo is temporary.
