# Phase 6: Telegram, packaging and release, detailed plan

> **Cut for submission (owner, 6 December 2026).** The [submission plan](../../../NEW_PROPOSED_CUT_DOWN_PLAN.md) governs until submission. **Only unbuilt work is cut.** Steps 6.1 to 6.3 are built (PR 57, CI green) and are reviewed and merged; the demo runs from that Compose file. Steps 6.4 to 6.14 are cut until after submission. This plan is kept for then and is unchanged.

Written 5 December 2026 for build plan section 13 (approved). It details that section and does not change it. Where the plan and the code differ, the code is right and the difference is under "Found on the code" or "Questions for the owner". A plan survives only while the phase is being built; delete this file when Phase 6 closes.

**Telegram facts in this plan** (Bot API behaviour, limits, terms) are from memory and **not verified** unless a line says otherwise. Each is marked "(unverified)". Step 6.8 starts by reading the current Bot API documentation and terms.

## 1. Summary

The shop owner is out buying stock. In Telegram she sends her shop's bot "Noor se 10 kilo cheeni 150 kilo li, sab udhaar". The bot answers with the same draft card as the web: Noor, sugar, 10 kg at PKR 150, total PKR 1,500, nothing paid. She taps **Approve**; the bot replies with the receipt. Tapping twice posts once. Later she switches the bot to questions and asks "Noor ko kitne dene hain?"; the answer comes with its figure and a link to the entries behind it. The bot is only another door to the same service: it holds no database password and no model key, and unlinking it in the web app stops it at once. The second half of the phase wraps the whole system (database, API, web, bot) in one Compose file that a clean machine starts with `docker compose up`, backs it up on a schedule, proves a restore reproduces the same report figures, records a release manifest, and reviews its security.

## 2. Entry conditions and hand-off

| What | State |
| --- | --- |
| Phase 3B (entries of every kind) | Needed for the Telegram card (6.11) and the end-to-end scenario (6.14) |
| Phase 4 merged (Ask, its API as step 21 switches it on, the knowledge base and its index-build command from step 17, the gate at step 20) | Needed for 6.13 and for the memory limit (6.3, 6.7). Step 19 adds the `/?entries=` deep link that 6.13 uses |
| **Phase 2 steps 1 to 9, and in particular steps 4 and 24** | Needed for linking (6.9): rotatable, revocable and scoped API tokens (step 4), shop roles (steps 5 and 6), the session setting `app.shop_id` (steps 2 and 7), the web settings page (step 9). **Step 24** gives `GET /api/drafts/{id}`, which the card (6.11) re-reads. **Read ADR 003 as merged before 6.9.** The names of the token functions below may differ; the behaviour must not |
| Phase 5 merged | Needed for voice notes (6.12) only. 6.12 inherits Phase 5 step 5.5's no-fill rule |
| Task G (gateway) | Merged; the manifest reads `gateway.model_name(role)` (task-g plan) |
| Docker with Compose on the build machine | Present (`/usr/local/bin/docker`, checked 5 December). PostgreSQL client tools are **not** installed on the development machine; the backups use the ones inside the database container |
| A Telegram account and a bot from BotFather | Free; the owner makes one bot per developer (two pollers on one bot token conflict, unverified) |

**Steps with no dependency on Telegram or on Phase 2 start at once:** 6.1 to 6.3 (images and Compose) only need `main`. The Compose file adds the bot service in 6.14.

**Hands to later work:** the release (a tag, its manifest, the images), the rehearsed restore, the security review ADR, the Telegram channel ADR, and the paper's reproducibility artefacts (commit, manifest, evaluation versions).

## 3. Found on the code (5 December 2026)

| # | Finding | Effect |
| --- | --- | --- |
| 1 | **`ops/compose.yaml` has the database only,** and it is `postgres:16-alpine`. Alpine's musl C library may not give `pg_trgm` a UTF-8 letter table, so Urdu-script fuzzy matching may not work (`db/README.md`: it needs a UTF-8 `LC_CTYPE`). CI uses `postgres:16` (Debian), the local cluster is built with `--no-locale` | 6.3 switches to the Debian image and checks `similarity('دودھ','دودھ') = 1`. Build plan problem 10 |
| 2 | **`apps/web/next.config.mjs` reads `QWIKLOG_API_URL` when `next build` runs;** the rewrite destination is then fixed (the Next docs for this version say the config is serialised into `server.js`) | The web image takes the API address as a build argument (6.2) |
| 3 | The web page reaches the API only through that rewrite. Whether it forwards a 10 MiB audio upload intact is **not verified** | The proxy sends `/api/*` straight to the API (6.3), so the question does not arise |
| 4 | **The API keeps state in `.local/`:** `groq-gateway.sqlite3` (quotas, audit events), `continuation.key` (follow-up signing key). Both need a volume and a backup | 6.3, 6.4 |
| 5 | `purge-audit` is not scheduled (README: "packaging in Phase 6 will schedule it") and needs the migrator DSN | 6.4 |
| 6 | `scripts/configure.py` makes `.env` with PostgreSQL passwords and a demo token only. The Compose file reads `.env` for interpolation | 6.3 extends it |
| 7 | `GET /api/ready` checks the database, the quota store and the follow-up key. It has no check of the embedding index, FFmpeg or the database locale | 6.3 (smoke script), 6.7 |
| 8 | Audit rows have **no channel** (`interpretations`, `questions`, `ledger_drafts` and `ledger_events` do not say how a person reached the service) | 6.10 |
| 9 | `session()` (`platform/db.py`) authenticates a bearer token by the SHA-256 digest through `qwiklog_authenticate` and sets `app.shop_id` and `app.token_hash`. Row policies match the credential row. `shop_credentials` is not readable by the writer or the reader | A Telegram link is a credential of its own (6.9), so every existing check applies to the bot unchanged |
| 10 | The confirm key is up to 200 characters (the API schema says 128, `ledger.confirm` allows 200); a replay with the same key and draft and revision returns the **same receipt** (`ledger/posting/__init__.py`, `confirm`) | A Telegram tap uses the key `tg:<draft id>:<revision>`, so a second tap returns the first receipt |
| 11 | The card cannot be approved while it has unresolved issues (the web page removes each issue the owner ticks in a new revision, `Capture.tsx`); blank required fields need typing | The Telegram card offers "I checked this" per issue and the spoken-value offers; anything that needs typing opens the web page (6.11) |
| 12 | **The web has no URL for a receipt.** It is one page, `app/page.tsx`, with a token. "Answers link to receipts in the web app" (task 5) needs a deep link | 6.13 adds `/?receipt=<event id>` (or Phase 4 step 19's link, if it already has one). Step 19's `/?entries=` deep link is what the bot uses for the entries behind a figure |
| 13 | The build plan's section 13 says "the host memory limit for the embedding model" is the number declared at the Ask gate (Phase 4 step 20). Nothing in the code uses an embedding model yet (Phase 4 is not built) | 6.5 and 6.7 call the index-build command that Phase 4 step 17 adds (the loader module is `ask/help_index.py`; the data folder stays `ask/help/`); written here by role, not by name |
| 14 | `research/manifest.py` exists (the frozen research manifest). The release manifest is a different file | 6.5 uses `ops/manifest.py` |

## 4. Order of work

```
Packaging (Stream A)                         Telegram (Stream B)
6.1 API image ─ 6.2 web image ─ 6.3 Compose  6.8 bot skeleton ─ 6.9 linking ─ 6.10 audit channel
        │             │              │                              │
        │             │         6.4 backup, restore                 6.11 messages and approval
        │             │         6.5 release manifest                │
        │             │         6.6 security review ◀──────────────┤ 6.12 voice notes (needs Phase 5)
        │             │         6.7 memory limit, demo host         │ 6.13 Ask through Telegram (needs Phase 4)
        └─────────────┴──────────────── 6.14 bot in Compose, the shared scenario, release rehearsal ◀─┘
```

Streams: A ledger and platform, B language and AI, C web, evaluation and research (build plan section 4). Packaging belongs to A and Telegram to B. Steps 6.9 and 6.10 add migrations in A's area, so A reviews them.

---

### 6.1 The API image (Stream A)

**Goal.** One locked, non-root image of the Python service that can run the API, the setup commands and the bot.

**Files**
- Create `ops/Dockerfile.api`, `.dockerignore` (root).
- Create `ops/smoke_image.sh`.
- Edit `.github/workflows/ci.yml`: a second job `images`, run only when `ops/**`, `services/**`, `apps/web/**`, `db/**` or the workflow change (a `paths` filter, to save private-repository minutes), that builds both images and runs `ops/smoke_image.sh`.

**Contract**
- Base: `python:3.12-slim-bookworm` pinned by digest (`FROM python:3.12-slim-bookworm@sha256:<digest>`). The digest is read with `docker buildx imagetools inspect` when the file is written and listed in the manifest (6.5); `ops/pin_images.sh` prints the current digests for the next update. **No digest is invented in this plan.**
- Build stage: `uv` copied from its image (a pinned version), `uv sync --project services/api --locked --no-dev` into `/opt/venv`. Runtime stage: that venv, `ffmpeg` from the Debian archive (needed by Phase 5; the version is recorded by the manifest), a user `qwiklog` (uid 10001), `WORKDIR /app`, state directory `/data` owned by that user (`QWIKLOG_GATEWAY_DB=/data/groq-gateway.sqlite3`, `QWIKLOG_CONTINUATION_KEY_FILE=/data/continuation.key`).
- Default command: `uvicorn qwiklog.main:app --host 0.0.0.0 --port 8000 --workers 1`. **One worker:** the help retrieval's embedding model is loaded once per worker (about 2 GB for BGE-M3, build plan section 11), and the quota store is shared anyway. The same image runs `python -m qwiklog.platform.manage ...` and `python -m qwiklog.channels.telegram`.
- `HEALTHCHECK`: `python -c "urllib.request.urlopen('http://127.0.0.1:8000/api/health')"`.
- `.dockerignore`: `.env`, `.env.*`, `.git`, `.local`, `.venv`, `node_modules`, `.next`, `docs`, `course-lectures`, `PHASE_PROMPTS`, `**/__pycache__`, `evals/replies`, `evals/voice`, `test-results`. A test asserts `.env` is excluded.
- The wheel carries its own copy of the migrations (`hatch_build.py`), so the image needs no repository checkout.

**Tests / exit check**
- `ops/smoke_image.sh`: `docker build -f ops/Dockerfile.api -t qwiklog-api:test .`; `docker run --rm qwiklog-api:test id -u` prints 10001; `docker run --rm qwiklog-api:test ffmpeg -version` succeeds; `docker run --rm qwiklog-api:test python -c "import qwiklog.main"` succeeds; `docker run --rm qwiklog-api:test sh -c 'test ! -e /app/.env'`; the image runs with `--read-only` and a `/data` volume and `/api/health` answers.
- **Exit:** `ops/smoke_image.sh` passes locally, and the CI `images` job passes.

**Dependencies.** None. Phase 5's FFmpeg need is met here.

---

### 6.2 The web image (Stream C with A)

**Goal.** A small non-root image of the dashboard, with the API address fixed at build time.

**Files**
- Create `ops/Dockerfile.web`.
- Edit `apps/web/next.config.mjs`: add `output: "standalone"`.
- Before editing, read `apps/web/node_modules/next/dist/docs/01-app/03-api-reference/05-config/01-next-config-js/output.md` and `rewrites.md` (`apps/web/AGENTS.md`).

**Contract**
- Build args: `QWIKLOG_API_URL` (default `http://api:8000`, the Compose service name). Stage 1: `node:22-bookworm-slim` pinned by digest, `npm ci --prefix apps/web`, `npm run build`. Stage 2: copy `.next/standalone`, `.next/static` and `public`, run `node server.js` as user `node` (uid 1000), `HOSTNAME=0.0.0.0`, `PORT=3000`.
- `next.config.mjs` still works unchanged for `make -C ops web` (the development default stays `http://127.0.0.1:8000`).

**Tests / exit check**
- `docker run` of the image with a stub API answers `GET /` with 200 and proxies `/api/health` to the build-time address (the smoke script starts a throwaway `python -m http.server`-style stub, or the real API image).
- `npm run build --prefix apps/web` and `npm run e2e --prefix apps/web` still pass with the new config.
- **Exit:** the smoke passes locally and in the CI `images` job.

**Dependencies.** 6.1 for the smoke (the real API image).

---

### 6.3 The Compose stack (Stream A)

**Goal.** `docker compose up` starts the database, applies migrations, runs the API and web behind an HTTPS proxy, with each container given only the variables it needs.

**Files**
- Rewrite `ops/compose.yaml` (the existing `db` service becomes one of several; the `make -C ops compose-db` and `stop-compose-db` targets keep working).
- Create `ops/Caddyfile`.
- Edit `scripts/configure.py` (more secrets), `ops/Makefile` (targets `up`, `down`, `logs`, `smoke`), `.env.example`, `README.md` (a "Run the packaged stack" section replacing nothing: the native path stays).
- Create `ops/smoke.sh`, `tests/ops/test_compose_env.py`, `tests/ops/test_ready_ack.py`.

**Contract: services**

| Service | Image | Gets only | Publishes |
| --- | --- | --- | --- |
| `db` | `postgres:16` (Debian, pinned by digest) with `LANG=en_US.utf8`, `POSTGRES_INITDB_ARGS=--locale=en_US.utf8 --encoding=UTF8` | `POSTGRES_PASSWORD`, `POSTGRES_DB` | nothing by default; `127.0.0.1:55432` only through the development override that `make -C ops compose-db` uses |
| `migrate` (one shot) | `qwiklog-api` | the migrator, writer and reader DSNs (`provision` sets the two application roles' passwords) | nothing |
| `api` | `qwiklog-api` | writer and reader DSNs, `GROQ_API_KEY`, `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED`, `QWIKLOG_THIRD_PARTY_DEV_ACK`, model and quota settings, `QWIKLOG_TRANSCRIPTION_MODE`, `/data` | nothing (internal 8000) |
| `web` | `qwiklog-web` | nothing secret | nothing (internal 3000) |
| `proxy` | `caddy:2` pinned by digest | the site address (`QWIKLOG_SITE`, default `localhost`) | `127.0.0.1:8080` (HTTP) and `127.0.0.1:8443` (HTTPS) by default |
| `bot` | `qwiklog-api` | added in 6.14: `TELEGRAM_BOT_TOKEN`, `QWIKLOG_THIRD_PARTY_DEV_ACK`, `QWIKLOG_API_URL`, `QWIKLOG_PUBLIC_WEB_URL`, its own `/data/bot` | nothing |
| `manage` (profile `tools`, not started by default) | `qwiklog-api` | the migrator DSN | nothing. For `purge-audit`, `create-shop` and the backup tools |

- `api` and `web` use `depends_on: {migrate: {condition: service_completed_successfully}, db: {condition: service_healthy}}`. Each has a `healthcheck`. `read_only: true` where the image allows it, `tmpfs: /tmp`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`.
- **Secrets are not in the Compose file or the images.** They come from `.env` (mode 0600, ignored by Git). Every service lists its `environment:` keys explicitly; none uses `env_file: .env`. The database container never sees `GROQ_API_KEY`; the web container sees no secret; the bot sees no database DSN and no model key.
- `configure.py` adds the secrets the stack needs (the Telegram token is **not** generated: it is the owner's from BotFather, added by hand) and keeps its rule "never overwrite an existing `.env`".
- `Caddyfile`: `{$QWIKLOG_SITE:localhost}` with `tls internal` for a name Caddy cannot get a public certificate for (a local internal CA; HTTPS is needed for the browser microphone, Phase 5). Routes: `/api/*` straight to `api:8000` (body limit 11 MiB so a 10 MiB clip passes), everything else to `web:3000`. Security headers (HSTS only when a public name is used).
- **Third-party acknowledgement:** the setting `QWIKLOG_THIRD_PARTY_DEV_ACK` (set by the owner in `.env`, never generated) records that shop words go to Groq and Telegram for development only (build plan section 3). `/api/ready` refuses (not ready, naming the setting) when the model mode is Groq and the setting is unset, and the bot exits with a clear message when it is unset. Compose passes it to `api` and `bot`. `test_compose_env.py` checks both services receive it; `tests/ops/test_ready_ack.py` checks readiness refuses without it and the bot exits without it. 6.5 records its value in the manifest.
- **Database locale:** the smoke script runs `SELECT similarity('دودھ','دودھ')` as the migrator and requires 1.0.
- **DSN host:** `.env` holds DSNs for the native setup (host `127.0.0.1`, port `55432`). `compose.yaml` overrides the host to `db:5432` in each service's `environment:`, so `migrate`, `api` and `manage` reach the database by its service name and the same `.env` serves both setups. `test_compose_env.py` asserts no DSN in a container names `127.0.0.1`.
- **One API worker** (6.1), and `mem_limit` on `api` is set from `QWIKLOG_HOST_MEMORY_API` (default `3g` until 6.7 fixes the number).

**Tests**
- `tests/ops/test_compose_env.py`: runs `docker compose config --format json`, and for every service asserts its environment keys are inside an allowlist in the test; `GROQ_API_KEY` appears only on `api`; no service except `migrate` and `manage` has a migrator DSN; `db` has neither a DSN nor a key; `web` has no variable matching `KEY|TOKEN|PASSWORD|DSN`; no service has `privileged`, a Docker socket mount or `network_mode: host`; published ports are all on `127.0.0.1`. Skipped when Docker is absent locally; required in the CI `images` job.
- `ops/smoke.sh` (run by `make -C ops smoke` and by CI): `docker compose up -d --wait`; `/api/health` and `/api/ready` through the proxy; `/` answers; a structured entry posted through `/api/entries` and confirmed (no model needed) and read back; the Urdu locale check above; `docker compose down -v`.

**Exit check.** On a machine with only Docker and a checkout: `python3 scripts/configure.py && docker compose --project-directory . --env-file .env -f ops/compose.yaml up -d --wait && ops/smoke.sh` passes.

**Dependencies.** 6.1, 6.2.

---

### 6.4 Backups and a rehearsed restore (Stream A)

**Goal.** A scheduled backup of everything that matters, and a restore onto a clean project that gives the same report figures.

**Files**
- Create `ops/backup.sh`, `ops/restore.sh`, `ops/rehearse_restore.sh`, `ops/backup.timer.example`, `ops/backup.service.example` (a systemd timer; a cron line is the alternative).
- Create `scripts/fingerprint.py`, `scripts/history.py`.
- Edit `ops/Makefile` (`backup`, `restore`, `rehearse`), `README.md`, `db/README.md` ("take a copy with `pg_dump`" now points at `make -C ops backup`).

**Contract: what is backed up** (to `${QWIKLOG_BACKUP_DIR:-.local/backups}/<UTC timestamp>/`, mode 0700)

| Item | How | Why |
| --- | --- | --- |
| The database | `docker compose exec -T db pg_dump -U postgres -d qwiklog -Fc` to `qwiklog.dump` | The client tools inside the server's own image match its version, so the development machine needs none. It must run as the administrator: the tables force row-level security, and a non-bypassing role would dump no rows |
| The roles | `pg_dumpall --globals-only` (`globals.sql`) is **not** used; roles are recreated by `provision` | The two application roles are made from the DSNs by `manage provision`; restoring their passwords from a dump would restore old secrets. The two `NOLOGIN` Ask roles (`qwiklog_ask_owner`, `qwiklog_ask_reader`) and the membership migration 010 needs are also created by `provision`, before the restore |
| The quota store | `python -c` inside `api` using `sqlite3.Connection.backup` to `groq-gateway.sqlite3` (a copy of a live SQLite file is not safe) | Allowances survive a restore; losing it only forgets today's usage |
| The follow-up key | copy `/data/continuation.key` | Signed follow-ups issued before the restore stay valid (they last 15 to 30 minutes, so this is a convenience) |
| The manifest | `ops/manifest.py` output for the running commit (6.5) | So a backup says which code and migrations it belongs to |
| **Not backed up:** the bot's store (it holds link tokens in the clear, 6.8), `.env`, audio (`.local/voice`) | | Relinking Telegram is cheap; secrets are not copied around; audio has its own rules (Phase 5) |

- Retention: keep the newest 14 backups, delete older ones (a fixed count, set by `QWIKLOG_BACKUP_KEEP`).
- If `gpg` is on the host and `QWIKLOG_BACKUP_PASSPHRASE_FILE` is set, the backup directory is packed and symmetrically encrypted (the backups hold every shop's books and the transcripts). Otherwise the directory's permissions are the protection and `backup.sh` says so.
- `ops/backup.sh` also runs `docker compose run --rm manage purge-audit --days 180` (the audit retention the README promised to schedule).
- **Schedule:** the host's systemd timer (daily; the example files) runs `make -C ops backup`. A single host with Docker has systemd or cron; there is no scheduler container (a container that could start containers needs the Docker socket, which the env test forbids).

**Contract: restore** (`ops/restore.sh <backup dir> [--project qwiklog-restore]`, onto a different Compose project name and different ports)
1. `python3 scripts/configure.py` in the target checkout (new passwords) unless `.env` exists.
2. Start `db` only. `docker compose run --rm manage provision` (creates the two application roles with the new passwords, and the `NOLOGIN` roles `qwiklog_ask_owner` and `qwiklog_ask_reader` with the membership 010 needs). **This runs before `pg_restore`**, because the dump's views, functions and grants name those roles.
3. `createdb`, then `pg_restore -d qwiklog` of `qwiklog.dump` into the empty database, **keeping owners** (no `--no-owner`: the Ask views must stay owned by `qwiklog_ask_owner`, or the privilege model of 010 is lost). Grants come from the dump; the roles already exist.
4. `manage migrate` (verifies every applied file's digest against `qwiklog_migrations`: a restore that does not match the code stops here).
5. Copy the SQLite store and the key into the `/data` volume; start `api`, `web`, `proxy`.
6. `scripts/fingerprint.py` against both stacks, and `pytest tests/ask/test_views_privileges.py` (Phase 4 step 6's `test_views_privileges`) against the restored database: it must pass on the restored copy as on a fresh one.

**`scripts/fingerprint.py --api URL --token T`** prints, per endpoint, the SHA-256 of the canonical JSON (sorted keys) of `GET /api/reports/profit`, `/api/reports/tenders/{cash,bank,wallet}`, `/api/reports/stock`, `/api/reports/trial-balance`, `/api/summary` and the first and last pages of `/api/events`, with generated timestamps removed. Shop tokens are stored as digests in the database, so the same token works after a restore.

**`scripts/history.py --api URL --token T --events N [--seed S]`** posts N structured entries (sales, purchases, receipts, payments, expenses, returns) through `/api/entries` and `/api/drafts/{id}/confirm` (no model), with a fixed seed, and prints the latency of each hundredth post and of each report. It is used here (a populated shop for the rehearsal) and in 6.6 (long history).

**Tests**
- `tests/ops/test_fingerprint.py`: canonicalisation ignores key order and generated timestamps; two reads of one shop agree; a changed amount changes the hash.
- `tests/ops/test_backup_scripts.py` (shell syntax, `shellcheck` if present, and a dry run against a temporary Compose project when Docker is present): `backup.sh` makes the five items; the keep-14 rule deletes only older directories; a missing `gpg` prints the permissions notice; a failed `pg_dump` exits non-zero and leaves no partial directory marked complete.
- **The rehearsal** (`ops/rehearse_restore.sh`, run by hand and in the release rehearsal, 6.14): populate with `history.py --events 300`; back up; **restore into a second project on other ports and a different volume**; compare every fingerprint line, and run `test_views_privileges` on the restored database. This is "a restore onto a clean machine" as far as one machine allows; the written procedure (below) is then followed once on a second machine or a fresh virtual machine, by someone who did not write it, and the result goes in the phase log.

**Written restore procedure.** `README.md` section "Back up and restore": numbered steps 1 to 6 above, the expected output of the fingerprint, what a failed `migrate` means, and that Telegram links must be made again.

**Exit check.** `make -C ops rehearse` prints "every fingerprint matches" and "views privileges pass" for 300 events and exits 0; the second-machine run is recorded.

**Dependencies.** 6.3. 6.5 for the manifest copy (the script skips that item and **prints a note** until 6.5 exists: a temporary fallback, registered in section 7 and removed when 6.5 merges).

---

### 6.5 The release manifest (Stream A)

**Goal.** A machine-written record of exactly what a release is made of.

**Files**
- Create `ops/manifest.py`, `ops/pin_images.sh`.
- Create `tests/ops/test_manifest.py`.
- Edit `.github/workflows/ci.yml`: the `images` job runs `ops/manifest.py --check` (builds the manifest and validates its shape; nothing is published).
- Edit `README.md` ("Release").

**Contract:** `python ops/manifest.py [--db-url ...] > manifest.json`. JSON:

```json
{
  "format": 1,
  "created": "2026-12-..T..Z",
  "commit": "<git rev-parse HEAD>", "tag": "v...|null", "dirty": false,
  "migrations": [{"file": "009_ledger_completion.sql", "sha256": "..."}],
  "migration_version": "<last file name>",
  "models": {"entry": "...", "numbers": "...", "review": "...", "clarify": "...", "ask_step": "...", "ask_reply": "...", "speech": "whisper-large-v3-turbo"},
  "speech": {"language": null, "hint_mode": "off", "model": "..."},
  "third_party_dev_ack": true,
  "prompts": [{"role": "...", "file": "...", "sha256": "..."}],
  "schemas": [{"role": "...", "name": "...", "sha256": "..."}],
  "knowledge_base": {"version": "...", "passages": 0, "index_sha256": "..."},
  "embedding_model": {"name": "BAAI/bge-m3", "revision": "...", "memory_limit": "4g"},
  "evaluation_sets": [{"set": "entry/dev", "file": "evals/entry/dev.jsonl", "sha256": "...", "scores_file": "evals/replies/...", "scores": {...}}],
  "images": {"api": "sha256:...", "web": "sha256:...", "db": "sha256:...", "proxy": "sha256:..."},
  "runtime": {"python": "3.12.x", "node": "22.x", "ffmpeg": "x.y", "postgres": "16.x", "uv": "x.y"}
}
```

- **Models:** `gateway.model_name(role)` (task G2) for every role; speech from `audio_gateway`.
- **Prompts and schemas:** from the registry that Phase 3 B1 builds (files and their hashes). The registry hashes the template instruction, before the Qwen schema suffix and the re-ask note are added (`gateway.py` appends them before it hashes the request). Phase 4 steps 12 and 14 register the Ask prompts and the tool-spec hash in the same registry, so the manifest lists them. Until the registry exists the script fails with a clear message; **it does not guess hashes from code**. Step 6.5 therefore needs Phase 3 B1.
- **Knowledge base and embedding model:** from the index metadata that the index-build command (Phase 4 step 17) writes (version, passage count, index hash, model name and revision). `--check` builds the index with a stub embedder, as CI does. The memory limit is the one declared at the gate (6.7).
- **Third-party acknowledgement:** `third_party_dev_ack` (the value of `QWIKLOG_THIRD_PARTY_DEV_ACK`, true or false) is recorded, so a release that sent shop words to Groq or Telegram says so.
- **Evaluation sets and scores:** the set files' hashes and the saved score files each Track E suite wrote (build plan section 15: "results are saved with the release manifest"): entry, graph, ask, periods, help, voice.
- **Images:** digests of the built images (`docker image inspect`) and of the pinned bases.
- A release is a Git tag. The manifest is attached to the GitHub release as an asset (`gh release create`, free plan, run by the owner), not committed (it names its own commit).

**Tests** (`test_manifest.py`): the manifest has every key above; migration digests equal `qwiklog_migrations` in a migrated test database; changing a prompt file changes its hash and the manifest's; a missing registry fails with a named error; the manifest records `third_party_dev_ack`; a dirty tree sets `dirty: true`; the output is deterministic for a fixed input (sorted keys).

**Exit check.** `python ops/manifest.py --check` passes in CI; the manifest of the release rehearsal (6.14) validates.

**Dependencies.** 6.3; Phase 3 B1; Phase 4 steps 12, 14 and 17; G2.

---

### 6.6 The security review (Stream A, with B)

**Goal.** A written review of the whole system, with tests for every claim that can be tested.

**Files**
- Create `docs/decisions/<next free ADR number>-security-review.md` (checklist, findings, fixes, accepted risks).
- Create `tests/security/test_isolation_matrix.py`, `tests/security/test_roles.py`, `tests/security/test_secrets.py`.
- Create `scripts/trivy_images.sh` (runs the free Trivy scanner container against the built images; "not verified" which database mirror it needs).

**What is reviewed and how**

| Area | Check | Test or evidence |
| --- | --- | --- |
| **Tenant isolation** | Every route that takes an ID or returns shop data, with shop B's token and shop A's IDs, returns 404 or an empty result and never A's row. Every `ask.*` view and the `qwiklog_ask_reader` role (Phase 4 step 5). The Telegram link of shop A cannot reach shop B | `test_isolation_matrix.py` walks the application's routes from `app.routes`, so a new route cannot be missed (a route with no matrix entry fails the test) |
| **Role checks** | Each capability (`shop.read`, `entry.draft`, `ledger.post`, `catalogue.write`, `model.use`, `audit.write`) against owner, viewer and no credential, on every route; a revoked or rotated token and a revoked Telegram link are refused at once | `test_roles.py` |
| **Secrets** | `.env` not in any image, not in `git ls-files`, not in logs; the Groq key only in `api`; error responses never echo a key, a DSN or a token; the gateway's SQLite log holds no shop words | `test_secrets.py` plus `test_compose_env.py` (6.3) |
| **OWASP LLM items** (the 2025 list from memory, **unverified against the lecture notes, which this plan did not read**) | LLM01 prompt injection: the injection cases of 3.4, the hostile set H01 to H05 of the Ask gate (Phase 4 step 20), and names with instructions in them; LLM02 sensitive information disclosure: what goes to Groq, Telegram and the voice archive, listed against the owner's acceptance (development only); LLM03 supply chain: locked dependencies, `pip-audit`, `npm audit`, image scan, pinned bases; LLM04 data and model poisoning: the knowledge base's passages are reviewed text, aliases need an explicit action; LLM05 improper output handling: no model output reaches the books, SQL or HTML unchecked (shape checks, label checks, the Ask SQL guard); LLM06 excessive agency: Ask has no writing tool, the bot has no power beyond its scoped link token (no catalogue or audit writing); LLM07 system prompt leakage: prompts hold no secret and no other shop's data; LLM08 vector and embedding weaknesses: the index holds passages only, never shop data; LLM09 misinformation: the marker on unchecked figures, figure cards and dates; LLM10 unbounded consumption: the per-shop, per-person and research allowances, the 6-call limit, upload size limits | The ADR maps each item to the control and its test |
| **Dependency scan** | `pip-audit`, `npm audit` (already in CI), `trivy image` on all four images | The scan output is attached to the ADR |
| **Running-balance guards and reports on a long history** (put off from Phase 1, build plan section 18) | `scripts/history.py --events 20000` on a throwaway stack; record the latency of a post and of each report at 1,000, 5,000 and 20,000 events | Decide after the numbers: no pass mark is set here. If a post exceeds about one second at 20,000 events, the guard's query is reported as a finding for stream A |
| **Backups and the restore** | Encrypted when a passphrase is set; permissions 0700 | 6.4 |
| **Telegram** | Only private chats; only the linked user; a forwarded or stale button refused; the bot token only in the bot container; link codes single-use, short-lived, at least 128 bits and rate-limited; link tokens carry a capability scope | 6.9 to 6.11 tests, and the matrix |

**Exit check.** The three test files pass (and fail when a route is added without a matrix entry); the ADR is written; the long-history numbers are in it; the image scan has no unaccepted high finding (the ADR lists any accepted one with a reason).

**Dependencies.** 6.3; 6.9 to 6.11 for the Telegram rows (those rows are added when 6.14 merges); Phase 4 for the `ask` views. The restore check of 6.4 (`test_views_privileges` on the restored database) is part of this review's evidence.

---

### 6.7 The host memory limit, and the optional demo host (Stream A)

**Goal.** Fix the number the embedding model must fit in, prove the stack answers a help question inside it, and decide whether to host a free demo.

**Files**
- Edit `ops/compose.yaml` (`mem_limit` for `api` from the declared number), `ops/smoke.sh` (a help question), `README.md`.
- Create `ops/embedding_models.sh` (downloads the model files into a `models` volume; **the image does not contain them**, so the image stays small).
- Write the decision in the security ADR's appendix or a short ADR (next free number).

**Contract**
- **The limit is the number declared at the Ask gate (Phase 4 step 20)** ("for example 4 GB", build plan section 11). Compose sets `QWIKLOG_HOST_MEMORY_API` to it and the manifest records it. Decide after step 20 states it; until then the Compose default is `3g` and the step is not exit-checked.
- If the gate chose BGE-M3 (about 2 GB of memory, about 2.3 GB of files, about 105 ms a question on a 16-core CPU; build plan section 11), the API container needs that plus the API's own use. If the number is smaller than that, **the gate must accept the measured smaller model** (e5-small with BM25: top-3 0.87 against 0.92). This plan does not pick between them.
- The index is derived from the passages and rebuilt by the index-build command that Phase 4 step 17 adds: `docker compose run --rm manage <that command>`. The command is part of the upgrade procedure.
- **Smoke:** after `up`, ask a help question with the container held at the limit (`docker inspect` shows `OOMKilled: false` and `docker stats` peak under the limit); the answer cites a passage. This needs a Groq key (a few thousand tokens), so it runs by hand in the release rehearsal and not in CI; CI checks the index builds and a retrieval returns a passage with a stub embedder (Phase 4 step 17).
- **Optional demo host.** Options, **none verified**: a team machine on the local network (HTTPS from Caddy's internal CA, a phone must trust it); a free tunnel to the team machine (gives public HTTPS, which the phone's microphone and Telegram links need; its terms and limits must be read); a free hosting tier (check: memory above the limit, sleep behaviour, ephemeral disk, whether a card is required, terms of use). **Every one must be checked against zero spend and the owner's rules; one that asks for a card on file is not accepted without the owner.** Decision rule from the build plan: host only if its terms, limits and sleep behaviour suit a demo; otherwise demo from a team machine. Recommended default: team machine plus a recorded demo.

**Exit check.** The declared number is in `ops/compose.yaml` and the manifest; the by-hand help question passes inside it; the demo decision is recorded.

**Dependencies.** 6.3; Phase 4's gate (step 20) and knowledge base (step 17).

---

### 6.8 The bot skeleton (Stream B)

**Goal.** A process that polls Telegram, never processes an update twice, and talks to the API only over HTTP.

**Files**
- Create `services/api/qwiklog/channels/__init__.py`, `channels/telegram/__init__.py`, `__main__.py`, `client.py` (the Bot API calls), `store.py` (the bot's local SQLite), `config.py`.
- Create `tests/channels/fake_telegram.py` (an in-process fake Bot API on `httpx.MockTransport`), `tests/channels/test_client.py`, `tests/channels/test_store.py`.
- Create `docs/decisions/<next free ADR number>-telegram-channel.md` (written at the end of 6.9, once the design is built).
- Edit `.env.example`, `README.md`.

**First action of the step: read** the current Telegram Bot API documentation and **the Bot Platform terms** (`https://core.telegram.org/bots/api` and Telegram's terms for bot developers; **not read in this plan**), and write the points that matter (what the bot may store, any required notices, limits on messaging) at the top of the ADR. If the terms forbid anything in this phase, stop and ask the owner.

**Contract**
- Run: `python -m qwiklog.channels.telegram`. Settings: `TELEGRAM_BOT_TOKEN` (required), `QWIKLOG_API_URL` (default `http://127.0.0.1:8000`), `QWIKLOG_PUBLIC_WEB_URL` (optional, for links), `QWIKLOG_BOT_STORE` (default `.local/telegram/bot.sqlite3`, mode 0600; in Compose `/data/bot/bot.sqlite3`). **No database DSN, no Groq key, no migrator access.** If the token is missing the process exits with a clear message.
- `client.py`: `TelegramClient(token, http)` with `get_updates(offset, timeout=30, allowed_updates=["message", "callback_query"])`, `send_message(chat_id, text, reply_markup=None)`, `edit_message_text`, `answer_callback_query(id, text=None)`, `get_file(file_id)` and `download(file_path, max_bytes)`. Text is sent **without `parse_mode`** (plain), so a product or customer name cannot inject markup. A message over 4,096 characters is split (unverified limit). A 429 reply waits its `retry_after`. A network error waits and retries with growing pauses up to 60 s; it never exits while the token is valid. `getUpdates` runs only as long polling; at start the bot deletes any webhook (a webhook and long polling exclude each other, unverified).
- `store.py` (SQLite, `BEGIN IMMEDIATE`): `offset(value)`, `processed_updates(update_id PRIMARY KEY, at)`, `links(telegram_user_id PRIMARY KEY, chat_id, token, shop_name, linked_at)` (6.9), `cards(chat_id, message_id, draft_id, revision, user_id, nonce, state)` (6.11), `modes(chat_id, mode)` (6.11), `continuations(id, chat_id, value, expires)` (6.13), `transcripts(chat_id, transcription_id, text, expires)` (6.12).
- **Delivery rule (task 4).** An update is handled at most once: its `update_id` is inserted into `processed_updates` first (a unique-key failure means "already done, skip"), then handled, and the offset moves to `update_id + 1` after the handler returns. A crash between the insert and the handler's end loses that update (the user resends); this is chosen over handling it twice. A callback is acknowledged with `answerCallbackQuery` once.
- **One process only:** the bot takes an exclusive file lock beside the store; a second process exits with "another bot is running". (Two pollers on one token give a conflict at Telegram, unverified.)
- Only **private chats** are served: any update from a group, channel or supergroup is ignored with no reply (unverified default: a bot in a group sees only commands unless privacy mode is off; the bot refuses either way).
- Unlinked users receive one fixed text: "This chat is not linked to a shop. In the web app open Settings, then Telegram, create a code and send /link CODE here." Fixed strings are English; they are code-written text, not interpretations.
- **A bot outage leaves the web unaffected** (the API never calls the bot; the bot is a separate container).

**Tests** (fake Bot API, no network): a duplicate `update_id` is handled once; a restart resumes at the stored offset; a crash after the insert does not reprocess; a 429 waits; plain text is sent with no `parse_mode`; a long message splits; a group message gets no reply; a second process cannot take the lock; missing token exits with the message; no outbound request goes anywhere except the fake (the suite-wide network guard).

**Exit check.** `pytest tests/channels` passes; `python -m qwiklog.channels.telegram` against a real bot prints "polling" and answers an unlinked message with the fixed text (by hand, no Groq).

**Dependencies.** None for the code; BotFather bot (owner).

---

### 6.9 Linking and revocation (Streams B and A; needs Phase 2 steps 1 to 9)

**Goal.** A single-use code made in the signed-in web app binds one Telegram user to one person and shop; the link can be removed in the web app, and removal stops the bot at once.

**Design decision** (recorded in the ADR). The bot is **an ordinary API client with its own credential per link.** At linking the API mints a bearer token for that person (the mechanism Phase 2 step 4 provides: hashed, rotatable, revocable, scoped) and returns it once to the bot, which stores it. **The link token carries a capability scope:** `shop.read`, `entry.draft`, `ledger.post` and `model.use`, and nothing else (no `catalogue.write`, no `audit.write`), so a stolen bot token cannot change the catalogue. Every bot request then goes through `session()` like any other, so capability checks, row-level security, the viewer rule, quotas and audit apply unchanged, and **revocation is the API refusing the token**, not bot code. Rejected: the bot with database access (a bigger blast radius, bypasses every API check); a single bot secret that may act as any linked user (one theft acts as everyone).

**Files**
- Create migration **026** `telegram_links` (build plan section 3 numbering; it merges after 025, since applied versions must be a contiguous prefix). Add its tables to the `readiness._database` probe.
- Create `services/api/qwiklog/channels/links.py` (API side), edit `services/api/qwiklog/main.py` (routes), `services/api/qwiklog/api_models.py`.
- Create `services/api/qwiklog/channels/telegram/link.py` (bot side).
- Web: create `apps/web/components/TelegramLink.tsx` and a Settings entry (Phase 2 step 9's page; until it exists, a card on the current page that uses the owner token). Read the Next.js docs first.
- Create `tests/channels/test_linking.py`, `apps/web/e2e/telegram-link.spec.mjs`.

**Contract: SQL**

```sql
CREATE TABLE public.telegram_link_codes (
  shop_id uuid NOT NULL REFERENCES public.shops(id),
  id uuid NOT NULL,
  actor_id uuid NOT NULL,
  code_hash text NOT NULL UNIQUE CHECK (code_hash ~ '^[0-9a-f]{64}$'),
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
  PRIMARY KEY (shop_id, id),
  FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id)
);
CREATE TABLE public.telegram_links (
  shop_id uuid NOT NULL REFERENCES public.shops(id),
  id uuid NOT NULL,
  actor_id uuid NOT NULL,
  telegram_user_id bigint NOT NULL,
  chat_id bigint NOT NULL,
  token_hash text NOT NULL CHECK (token_hash ~ '^[0-9a-f]{64}$'),   -- the credential (Phase 2 step 4)
  created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
  revoked_at timestamptz,
  PRIMARY KEY (shop_id, id),
  FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id)
);
CREATE UNIQUE INDEX one_active_link ON public.telegram_links (telegram_user_id) WHERE revoked_at IS NULL;
```

Row-level security as for `interpretations` (forced, policies on `qwiklog_current_shop()`). Issuing and removing the credential go through `SECURITY DEFINER` functions (`shop_credentials` is closed to the writer today). **Migration 026 adds a dedicated function that issues a link token from a code hash:** it takes the SHA-256 of the code and of the new token (the API generates the token and never sends it to the database in the clear), the Telegram user and the chat; in one transaction it checks the code is unused and unexpired, marks it used, revokes the user's earlier active link, inserts the scoped credential and the link, and returns nothing if the code is not valid. The redeem route has no session, so this function is the only way in, and it can issue only a link token, never another kind. Its name and signature are written at build time; the removal function follows Phase 2 step 4's.

**Contract: API**

| Route | Who | Behaviour |
| --- | --- | --- |
| `POST /api/telegram/link-codes` | owner session | Makes a code of at least 26 characters from the base-32 alphabet (**at least 128 bits of entropy**; sent as a link `t.me/<bot>?start=<code>` or pasted after `/link`; Telegram's start-payload limit of 64 characters is unverified), stores only its SHA-256, expires in **10 minutes**, single use. Returns `{code, expires_at}` once |
| `POST /api/telegram/redeem` `{code, telegram_user_id, chat_id}` | none (the code is the secret) | Valid, unused, unexpired: marks it used, **revokes any earlier active link of this Telegram user**, mints the credential, inserts the link, returns `{token, shop_name, role}` once. Otherwise 404 "This code is not valid." (the same answer for unknown, used and expired). **Rate limit:** 10 attempts a minute across the service, 5 failures an hour per `telegram_user_id`, and a per-IP limit (the address the API sees), in the gateway's SQLite store; over the limit gives 429. **CSRF:** Phase 2 step 3's check (D1) exempts `/api/telegram/*` redeem, because the bot sends no cookie; the other routes keep it |
| `GET /api/telegram/links` | any signed-in person | Their own links (`id`, Telegram user, created, revoked) |
| `DELETE /api/telegram/links/{id}` | the person, or an owner for any link in the shop | Sets `revoked_at` and deletes the credential in the same transaction. The next bot request with that token is 401 |

A **viewer** may not link a bot (`entry.draft` is required to create a code): a viewer has no draft, model or ask power, so the bot would have nothing to do. The bot-side rule is the API's: a viewer's token, if ever issued, would get 403 everywhere that matters.

**Bot side.** `/link CODE` calls `redeem`, stores the token in the store, and replies "Linked to <shop name>." `/unlink` calls the API's `DELETE` with the token itself (a link may revoke itself), deletes the stored token and replies. **A 401 from any API call means the link was revoked in the web app:** the bot deletes the token and tells the user once to link again.

**Tests** (`test_linking.py`, real PostgreSQL, fake Telegram): a code works once and not twice; an expired code and an unknown code give the same 404; only the hash is stored; a second link for the same Telegram user revokes the first; revoking in the web app makes the bot's next call 401 and the bot forgets the token; the rate limit trips; a viewer cannot make a code; **a link token gets 403 on `/api/products` (a catalogue write) and works on the four scoped capabilities**; the redeem route is limited per IP; a code has at least 128 bits (length and alphabet checked); shop B cannot list or revoke shop A's link; the credential is gone from `shop_credentials` after revocation. Browser test: make a code, see it with its countdown, list and remove a link (Telegram faked).

**Exit check.** `pytest tests/channels/test_linking.py` and the browser test pass. Then the ADR "Telegram channel" is written with the terms read in 6.8.

**Dependencies.** 6.8; **Phase 2: steps 1 to 7 (credentials, sessions, tokens, roles, the reader role); step 9 for the web page**.

---

### 6.10 Audit records include the channel (Stream A with B)

**Goal.** Every entry, question, draft and approval says whether it came through the web or Telegram.

**Files**
- Create migration **027** `audit_channel` (after 026). Add the new column checks to the `readiness._database` probe where it lists tables.
- Edit `services/api/qwiklog/platform/db.py` (`session` sets the channel), `ai/audit.py`, `ai/gateway.py` (`audit` and `_event` carry it), `ledger/drafts.py`, `ledger/posting/__init__.py`.
- Create `tests/system/test_channel_audit.py`.

**Contract**
- `channel text NOT NULL DEFAULT 'web' CHECK (channel IN ('web', 'telegram', 'api'))` on `interpretations`, `questions`, `ledger_drafts` (created via) and `ledger_events` (`approved_via`). Existing rows take `web`.
- **The channel is derived by the server, never sent by the client:** `session()` sets a context variable from the credential. A token that belongs to an active `telegram_links` row is `telegram`; a browser cookie session (Phase 2 step 3) is `web`; any other bearer token is `api`. (Until Phase 2 step 8 replaces browser tokens, the web page uses a bearer token and would read as `api`; **decide the labelling after step 8 merges**, with `web` for cookie sessions.) A function `qwiklog_channel(token_digest)` does the lookup, as `qwiklog_authenticate` does.
- The gateway's audit events carry `channel` (an allowed field in `gateway.audit`'s safe list).
- Receipts show it ("Approved in Telegram") through `GET /api/events/{id}` (`approved_via`).

**Tests:** a draft made and an approval done with a link token record `telegram` in the four tables and in the SQLite event; the same through the web token records the other value; a client cannot set the channel (a body or header naming it is ignored or 422); old rows read as `web`; the receipt endpoint returns `approved_via`.

**Exit check.** `pytest tests/system/test_channel_audit.py` passes; the migration applies on a copy of the shared database and in CI.

**Dependencies.** 6.9 (the table that makes a token a Telegram token).

---

### 6.11 Messages, the card and approval (Stream B)

**Goal.** Text creates drafts through the same API; the card shows with inline buttons; approval is bound to the person, shop, draft and revision; a stale, forwarded or repeated tap is safe.

**Files**
- Create `services/api/qwiklog/channels/telegram/handlers.py`, `card.py`, `modes.py`.
- Create `tests/channels/test_card.py`, `test_messages.py`, `test_approval.py`.

**Contract: how a message becomes an entry or a question.** Code may not read the words to decide, so **the bot has an explicit mode**, kept per chat in the store: `entry` (default) or `ask`. A persistent reply keyboard offers **Record entry** and **Ask a question**; `/ask <question>` asks once without changing the mode. The mode is set by the button text, an exact match of a fixed string the bot itself sent (a button label, not an interpretation).

**Entry.** Text in `entry` mode: `POST /api/drafts {text}` as the linked person. The bot shows a "working" chat action while it waits. Errors from the API (422, 429, 503) are shown with the API's own message. The draft is rendered by `card.render(draft, catalog) -> (text, keyboard)`:
- Plain text: kind, party, one line per item (quantity unit, product, price), invoice total, the payment split, the amount due, the words that were read (`Original transcript` for a voice entry), and the numbered **issues**.
- Money is formatted by code from integer paisa (`Rs 4,160.00`), quantities as the API gives them. Names come from the catalogue (`GET /api/catalog`, cached for the call).
- **Buttons** (callback data at most 64 bytes, unverified Telegram limit): `a:<draft hex>:<revision>:<nonce>` Approve (shown only when the draft has no issue and nothing is blank); `i:<draft hex>:<revision>:<n>:<nonce>` "I checked: <issue n>" (one per issue; it makes a new revision through `PUT /api/drafts/{id}` with that issue removed, exactly what the web page does); `o:...` one button per **offered value** ("Use PKR 55"; this includes every money and quantity figure of a draft made from a voice transcript, 6.12) and per **offered record** (`party_choices`, `lines[].choices`), each a `PUT` that fills that field; `x:<draft hex>:<revision>:<nonce>` Discard (Phase 2 step 24's `discarded`; until it exists the card only says "Leave it, or open the web app"); and a **link button to the web app** (`QWIKLOG_PUBLIC_WEB_URL`) for anything that needs typing. If the web URL is unset the line says "open the web app to finish".
- **Nothing is edited in free text in Telegram.** To change a field, the owner sends the sentence again or opens the web app (question 1).
- After any change the bot **edits the card message in place** with the new revision and a new nonce.

**Contract: approval binding.** The bot's `cards` table holds `(chat_id, message_id, draft_id, revision, telegram_user_id, nonce)` for each card it sent. A callback is acted on only if **all** hold: the callback's `from.id` equals the link's Telegram user; its `message.chat.id` and `message.message_id` equal the stored card; the nonce matches; the revision is the card's latest revision. Otherwise the bot answers the callback with "This card is out of date. Here is the current one." and re-renders from `GET /api/drafts/{id}` (or, if the draft is gone, says so). The API enforces the same independently: **`POST /api/drafts/{id}/confirm {version, key}`** refuses a stale `version` (409), and the link's credential cannot act for any other person or shop. A forwarded message loses its authority because the callback comes from a different `from.id` (whether Telegram forwards buttons at all is unverified).
- **Idempotency.** The key is `tg:<draft id>:<revision>` (under the 200-character limit). The second tap, a retry after a lost reply, and a redelivered callback all send the same key, so `ledger.confirm` returns **the original receipt** (finding 10); the bot says "Already posted" with that receipt's summary. A confirm that times out is retried up to three times with the same key; after that the bot says "I could not confirm whether this posted. Check Balances in the web app before entering it again" (the web page's own unresolved-approval wording).
- **Receipt reply:** kind, total, due, the receipt's number, and a web link to the receipt when the public URL is set (finding 12).

**The four draft types.** The card is built for each `draft_type` that `POST /api/drafts` returns (Phase 3 B3): `merchandise` (items, as above), `settlement` (a payment or receipt against a party), `entry` (an expense or other single entry) and `proposal` (nothing saved: the card says what was understood, offers the matching form as a web link, and has no Approve). **`/clarify`:** when a draft has a field with stored choices that needs an answer, the card shows one button per choice and calls `POST /api/drafts/{id}/clarify` with the chosen `id` (a tap makes no model call); a field that needs typing opens the web link. `test_card.py` covers all four types and a clarify tap.

**Other message types:** voice notes (6.12); everything else (photos, stickers, documents, edited messages, forwarded messages from others, contacts) gets the fixed reply "Send text or a voice note." Edited messages are ignored.

**Tests** (fake Telegram, real PostgreSQL, the Groq stub of `tests/groq_stub.py`):
- `test_card.py`: all four `draft_type`s render, and a clarify button calls `/clarify` and re-renders; a draft with issues shows them numbered and no Approve button; one with none shows Approve; offered values and record choices become buttons; Urdu names render; a 5,000-character item list splits; markup characters in a name are sent as plain text; callback data never exceeds 64 bytes (a property test over many drafts).
- `test_messages.py`: text in `entry` mode creates one draft and shows its card; in `ask` mode it calls `/api/ask` and creates no draft; the mode buttons switch the mode; `/ask q` does not change it; an API error is shown; an unlinked user is refused with no API call; a group chat is ignored; a message type with no support gets the fixed reply.
- `test_approval.py`: Approve posts once and replies with the receipt; **the same callback delivered twice posts once** (update-id dedup); **two different taps on one card post once and the second shows the first receipt**; a callback from another user is refused and posts nothing; a callback on an old revision is refused and the current card is shown; a callback from a different message is refused; the API's own stale-version 409 also stops a bot that skipped its check (the test bypasses the bot's check); after the link is revoked in the web app, Approve gets a 401 and posts nothing; **the same scenario run through the web and through Telegram on one shop gives the same ledger** (an invariants comparison on the journal).

**Exit check.** `pytest tests/channels` passes; by hand with a real bot (about three entries, about 7,500 Qwen tokens): an entry, an approval, a double tap, and a revoke.

**Dependencies.** 6.9, 6.10, 3B.

---

### 6.12 Voice notes (Stream B; needs Phase 5)

**Goal.** A Telegram voice note becomes a transcript the owner sees before a draft or question exists.

**Files**
- Edit `services/api/qwiklog/channels/telegram/handlers.py`, `client.py`; create `tests/channels/test_voice_notes.py`.

**Contract**
- A voice note (Telegram sends Ogg/Opus; unverified) is fetched with `getFile` and downloaded (the file size is checked against the 10 MiB API limit and against Telegram's own bot download limit, about 20 MB, unverified; a longer note gets "Send a voice note up to two minutes").
- The bot sends it as `POST /api/transcribe` (multipart, `purpose` = `entry` or `question` by the chat's mode) with the link's token, so audio quota, per-shop and per-person allowances, FFmpeg decoding and the `transcriptions` record (5.4) all apply.
- The bot replies with the transcript and two buttons, **Use this text** and **Cancel**; the chat is told "To change it, send the corrected text." The transcript, its `transcription_id` and an expiry (30 minutes) are kept in `transcripts`. **Nothing is created until the owner taps Use or sends corrected text:** then `POST /api/drafts {text, transcription_id}` (entry) or `POST /api/ask {question, transcription_id}` (question, Phase 5 step 5.10; `transcription_id` is on Phase 4's `AskInput`).
- **The no-fill rule is inherited** (Phase 5 step 5.5): a draft with a `transcription_id` comes back with every money and quantity figure offered, never filled, and the card (6.11) shows each as a button "Use PKR 500". The bot adds no figure and fills none itself.
- Audio is never stored by the bot: it is downloaded into memory and discarded after the API call.
- If transcription is disabled or fails, the bot shows the API's message.

**Tests:** a voice note in `entry` mode yields a transcript message and **no draft** until Use; Use creates the draft with the `transcription_id`; corrected text keeps the original transcript server-side; Cancel creates nothing; a note over the size limit is refused before download; a transcription 429 is shown with its wait; **a transcript saying "500" shows an offer button and no filled amount, and Approve is absent until the owner taps it**; a viewer-linked bot (if one existed) gets the API's 403; the voice path in `ask` mode never calls `/api/ask` before Use.

**Exit check.** `pytest tests/channels/test_voice_notes.py`; by hand with a real voice note (a handful of Whisper seconds, within Phase 5's allowance).

**Dependencies.** 6.11, Phase 5 (5.4 to 5.6; 5.10 for questions).

---

### 6.13 Ask through Telegram (Stream B; needs Phase 4)

**Goal.** The owner asks in Telegram and gets the answer with its figure cards, the marker for unchecked figures and links to the entries.

**Owner decision (4 December 2026):** Ask answers with ledger figures may go through Telegram. Sending shop figures to Telegram is accepted for development, not for production (build plan section 3). Owner only.

**Files**
- Create `services/api/qwiklog/channels/telegram/ask.py`; edit `handlers.py`.
- Edit `apps/web/app/page.tsx` (a deep link `/?receipt=<event id>` opens the receipt, if Phase 4 step 19 has not added one; read the Next docs first).
- Create `tests/channels/test_ask.py`.

**Contract**
- `POST /api/ask` as the linked owner (`model.use`): a viewer's link gets 403 and the bot says "Questions are for the shop owner."
- The reply is rendered from the API response (Phase 4 `AskInput`'s answer, section 2.4: `reply`, `reply_error`, `figures`, `status`, `marker`, `options`, `refuse_reason`, `continuation`): **the reply text exactly as the API returns it** (it is in the question's language and script and already has the figures filled by code), then one block per figure card ("what: value, dates"), and, when `reply` is null, the fixed `reply_error` text above the cards (the cards are always shown), and, for `answered_unverified`, **the `marker` text from the API, unchanged and always present**. The bot never writes a figure or edits the marker.
- Links: each figure card with entries gets a web link when `QWIKLOG_PUBLIC_WEB_URL` is set (the `/?entries=` deep link of Phase 4 step 19, or the receipt deep link), otherwise the line "Open the entries in the web app."
- `status: clarify` shows the question and the `options` as buttons (`k:<id>:<n>`). The continuation token (up to 32 KB) lives in the store's `continuations` table, not in the callback data; the tap sends `POST /api/ask {question, selection, continuation}`. **A typed reply in `ask` mode goes as `question` together with the stored continuation** (the API reads it as the follow-up), not as a separate `reply` field. A continuation expires with the API's 30 minutes.
- A refusal is shown with the API's text and its `refuse_reason` (`change_request`, `future`, `another_shop`, `cannot_know`, `unsupported`), as the API sends them; the bot adds no wording of its own about why.

**Tests** (`test_ask.py`, stubbed API results and the real API with the Ask stub of Phase 4 step 12): an `answered` result shows reply and cards with no digit added by the bot; an `answered_unverified` result shows the marker exactly (**the build plan's Telegram test**); clarification buttons resume with the stored continuation; a typed reply goes as `question` with the continuation; a null `reply` shows `reply_error` with the cards; a refusal shows its `refuse_reason`; an entries link uses `/?entries=`; a callback for an expired continuation says to ask again; a viewer gets the owner-only text; the bot's message contains no figure that is not in the API response (a check on the message against the response's values); a reply in Urdu script is sent intact.

**Exit check.** `pytest tests/channels/test_ask.py`; by hand with a real bot: "Aslam se abhi kitne paise lene hain?" (about 12,000 Ask tokens on `gpt-oss-20b`) and one `answered_unverified` question if the gate set has one.

**Dependencies.** 6.11; Phase 4 (steps 12, 13, 14, 19 and 21).

---

### 6.14 The bot in Compose, the shared scenario, and the release rehearsal (Streams A and B)

**Goal.** Close the phase: the bot is a Compose service, the web and Telegram complete one scenario against one shop, and a clean machine reaches a running stack from the README.

**Files**
- Edit `ops/compose.yaml` (the `bot` service), `tests/ops/test_compose_env.py` (bot allowlist), `README.md` (Telegram setup: BotFather, the token in `.env`, linking), `ops/Makefile`.
- Create `tests/channels/test_scenario.py`.
- Update the build plan: section 3 register (the rows below and the unchanged Telegram rows), section 19 phase log. Delete this file.

**The shared scenario** (`test_scenario.py`, structured-entry endpoints and the Groq stub; the same list is run by hand against a real bot): make a shop; link Telegram; an entry by sentence in Telegram, approve, **double-tap**; the same shop shows the entry in the web ledger with `approved_via = telegram`; an entry on the web; a question in Telegram on the resulting figure; a revoked link; the bot asks to link again; the books are the same as if every step had been done on the web.

**Release rehearsal** (by hand, once, recorded in the phase log): on a clean machine or fresh virtual machine, `git clone`, README only, `docker compose up`, create a shop, link a bot, post an entry, back up, restore into a second project, compare fingerprints, build the manifest, run the memory check, run `ops/smoke.sh`.

**Exit check.** The scenario test passes; the rehearsal is done by someone who did not write the README, and any README gap it found is fixed.

**Dependencies.** 6.3 to 6.13.

## 5. Migrations

| Name | Purpose | Tables touched | Step |
| --- | --- | --- | --- |
| 026 `telegram_links` (after 025; Phase 2's 012 to 023 and Phase 3's 024 are earlier) | Single-use link codes and the Telegram user to person and shop binding; the `SECURITY DEFINER` function that issues a link token from a code hash | creates `telegram_link_codes`, `telegram_links` (and uses Phase 2 step 4's credential rows) | 6.9 |
| 027 `audit_channel` | Record how each entry, question, draft and approval was reached | adds `channel` to `interpretations`, `questions`, `ledger_drafts`; adds `approved_via` to `ledger_events`; adds `qwiklog_channel()` | 6.10 |

Packaging adds none. Phase 5's 025 `voice_transcriptions` is listed in its own plan. The numbering 010 to 028 is in build plan section 3; applied versions must be a contiguous prefix, so migrations merge and apply in number order, and a file never applied anywhere may be renumbered. Apply each to the shared database only after it merges, and copy the data first (`make -C ops backup`, once 6.4 exists).

## 6. Live-model spend (each needs the owner's go-ahead)

Tests and CI call no model and no Telegram. Everything below is by hand, on the second account, one run a day (every live run shares the second account's research counter; the day order is in build plan section 18, and these runs come last, after voice).

| Step | What | Groq tokens | Model | Days |
| --- | --- | --- | --- | --- |
| 6.11 | A real bot: three entries, a double tap, a revoke | about 7,500 (3 × 2,500 on today's graph) | Qwen | 1 |
| 6.12 | Two voice notes | a few seconds of Whisper, plus about 5,000 for their entries | Whisper turbo, Qwen | 1 |
| 6.13 | Two questions | about 25,000 (10,000 to 12,500 each) | `gpt-oss-20b` (the gate's choice) | 1 |
| 6.7 | One help question inside the memory limit | a few thousand | the Ask models | 1 |
| 6.14 | The release rehearsal: one entry, one question, one help question | about 20,000 | as above | 1 |

All together fit one day's allowance of one model. Telegram's Bot API is free (unverified; check the terms in 6.8). Docker images, Caddy, Trivy and the embedding model download are free.

## 7. Fallbacks (build plan section 3 register)

| Change | Row |
| --- | --- |
| **Added: none.** | The bot has no substitute for the API or the model: an API or model failure is shown to the user with the API's message, and nothing is posted |
| **Kept:** a restore stops at `migrate` if a migration digest differs | A clear refusal, not a substitute |
| **Added (a limit, not a substitute path):** an update that crashed mid-handling is not retried | 6.8: at-most-once delivery, chosen so a draft or approval is never doubled. The user resends. Register it as: *Trigger:* the bot dies after taking an update and before finishing it. *What happens:* that update is lost; no draft or posting results from it. *Why:* a repeat would risk a second action. *Where:* `channels/telegram/store.py` |
| **Added (setting):** `QWIKLOG_PUBLIC_WEB_URL` unset: the bot gives no web link and says to open the web app | A missing optional setting, shown in the message; listed in the README, not a changed behaviour |
| **Kept for packaging:** the Compose default `mem_limit` of `3g` until the gate declares a number | Replaced in 6.7 |
| **Added (temporary):** backup without the manifest copy until 6.5 | *Trigger:* `backup.sh` runs before `ops/manifest.py` exists. *What happens:* the manifest item is skipped and the script prints a note. *Why:* 6.4 comes before 6.5 in the build order. Removed when 6.5 merges |
| **Added:** readiness refuses Groq mode without `QWIKLOG_THIRD_PARTY_DEV_ACK`, and the bot refuses to start without it | A clear refusal, not a substitute (6.3) |

## 8. Risks, and what is decided after an earlier result

| Risk or open decision | Decide after |
| --- | --- |
| **Telegram terms and Bot API facts are unverified** (limits, forwarded buttons, 409 on two pollers, webhook conflict, file limits) | 6.8 reads them; any conflict goes to the owner |
| The channel label for a browser session (`web` or `api`) depends on whether Phase 2 step 8 has cookie sessions | After step 8 merges (6.10) |
| The token-issue functions of Phase 2 step 4 may differ from the names used here | After reading ADR 003 as merged (6.9) |
| Receipt links need a URL the phone can reach (a local-only stack cannot be opened from a phone) | 6.7's demo decision; until then, text without links |
| The embedding model's memory may exceed a free host | The number declared at Phase 4 step 20; 6.7 |
| Long-history post latency may be high | 6.6's measurement; a finding for stream A, no pass mark set |
| The `ask` views and Phase 2's changes (steps 10 to 23) alter the isolation tests | 6.6 re-runs the matrix after each |
| CI minutes: the image jobs run only when `ops/`, `services/`, `apps/web/`, `db/` change | Review after the first month's use |
| The bot's store holds link tokens in the clear | Owner-only file mode 0600, one container, not backed up; a stolen token is revoked in the web app. Accepted in the ADR |
| A free demo host may require a card or sleep | 6.7's checklist |

## 9. Acceptance (from build plan section 13) and how each is checked

| Acceptance | Check |
| --- | --- |
| The web and Telegram flows complete the same scenario against one shop. A duplicated callback posts once, and revocation stops the bot | 6.14 `test_scenario.py`; 6.11 `test_approval.py` |
| A clean machine goes from `git clone` to a running stack with `docker compose up` and the README alone | 6.14 rehearsal |
| A restore from the latest backup reproduces the same report figures | 6.4 `make -C ops rehearse` and the second-machine run |
| The packaged stack answers a help question with the embedding model inside its memory limit | 6.7 |
| A Telegram test shows the marker for `answered_unverified` | 6.13 `test_ask.py` |

## 10. Questions for the owner

1. **Telegram edits.** The Telegram card lets the owner tick "I checked this" per issue, tap an offered value or record, approve or discard, and open the web app for anything that needs typing. It does not edit free text. Recommend: yes. Free-text editing in chat would need a second interpretation path.
2. **Entry or question.** A message is an entry or a question by an explicit mode (two buttons and `/ask`), never by reading the words (that would be code interpreting language, and a model router costs a call and risks writing from a question). Recommend yes.
3. **A bot per person link, with its own token,** as an ordinary API client with no database or model key (section 6.9). Recommend yes. It makes revocation the API's refusal and every existing check apply.
4. **Scheduling backups from the host's systemd timer or cron,** not from a container (a container that starts containers needs the Docker socket). Recommend yes.
5. **Which demo, if any?** Recommend a team machine plus a recorded demo; no hosted demo unless a free host passes 6.7's checks without a card on file.
6. **Who reads the Telegram Bot terms in 6.8 and signs off any limit on storing shop data there?** Recommend the owner reads them once; Groq's terms were already accepted as the owner's concern (4 December).
