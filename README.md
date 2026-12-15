# Enterlogue

Enterlogue is a kiryana shop ledger with a Next.js dashboard, a FastAPI service and PostgreSQL. An owner can turn an English, Roman Urdu or Urdu entry into a draft, correct its fields, confirm a purchase or sale, and ask a question about the posted records. Each balance answer links to the receipts used to compute it.

The ledger covers cash, bank, wallet and credit purchases and sales (a payment can be split across tenders), multi-line review, invoice discounts and moving-average inventory valuation. Customer receipts and supplier payments settle credit documents. The owner can also open the books with stock, tender balances and old debts, record expenses, return goods to or from a supplier, count stock, and correct any entry by reversing it, with a replacement if wanted. Reports show profit, each tender's book, stock value, a trial balance and every entry, and each figure opens the entries behind it. Party statements show every receipt, payment, return and the remaining amount on each credit document.

**A language model is required.** Groq reads the words of an entry or a question. There is no offline mode and nothing substitutes for it: without a usable key, entry and questions fail with a clear error. The books, statements, payments and the draft editor work without one. Python validates what the model read, PostgreSQL computes every amount, and a person approves every posting.

**Working on the project?** Start with [the current status page](docs/Current_Status_4_December_2026.md), for people and their AI agents.

## Submission documents

FAST-NUCES AI-4009 Generative AI, Assignment 4 (R&D Product track).

| Document | Holds |
| --- | --- |
| [Architecture](docs/submission/ARCHITECTURE.md) | Diagram, components, data model, and which parts use AI and which are deterministic code |
| [AI card](docs/submission/AI_CARD.md) | Each AI component: model, purpose, data sent, evaluation, limitations, safeguards |
| [AI tool declaration](docs/submission/AI_TOOL_DECLARATION.md) | AI tools used to build the project, and the models the product uses at run time |
| [Product requirements](docs/submission/PRD.md) | Users, features and acceptance criteria as built |

**Deployment:** <public link — see docs/submission/ENGINEERING_EVIDENCE.md>

**Quick start:** `python3 scripts/configure.py && docker compose up -d --wait`, then open <https://localhost:8443> ([details](#run-the-packaged-stack-docker)). Tests: `make -C ops test` and `npm test --prefix apps/web` ([details](#verification-and-research)).

**Configuration.** Every setting Enterlogue reads is listed, commented, in [.env.example](.env.example). `scripts/configure.py` (or `make -C ops setup`) writes `.env` with the database DSNs, passwords and a demo shop token; you add `GROQ_API_KEY` and `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1` yourself ([Model setup](#model-setup)). Optional settings choose a model per role, set quotas and allowances, turn on speech (`QWIKLOG_TRANSCRIPTION_MODE=groq`) and help search (`QWIKLOG_ASK_HELP_INDEX`), and configure sign-in. Never commit `.env`.

**Current status (6 December 2026).** Built and merged: the ledger (Phase 1), the entry graph, the model gateway for every role (Task G), the Ask agent's views, tools, SQL guard, agent loop, reply, scorer, help hook, measures and panel (Phase 4 steps 1 to 15 and 17 to 19), the Ask agent answering `POST /api/ask` with its panel mounted in the dashboard (Phase 4 step 21), account and shop endpoints (Phase 2 steps 1 to 6), the review checks and token reporting (3A steps A1 and A2), the packaged Compose stack (Phase 6, 6.1 to 6.3) and the research study. Study results: [research/results/submission/](research/results/submission); paper: [paper/qwiklog_paper.tex](paper/qwiklog_paper.tex). Engineering evidence (CI, Compose, secrets, observability): [docs/submission/ENGINEERING_EVIDENCE.md](docs/submission/ENGINEERING_EVIDENCE.md). The old Ask code (`ask/questions.py`, `reporting/`) is no longer routed; its removal (Phase 4 step 22) is not done. Web sign-in pages, sentences for every transaction kind, the voice review screen, Telegram and backups are cut until after submission.

## Run the shop

Use Python 3.12, uv, Node.js 22.13+ and npm. Run these commands from the repository root. Setup uses the API lockfile in `services/api/` and installs Python packages in the root `.venv/`. Add your Groq key to `.env` after `setup` (see [Model setup](#model-setup)).

```bash
make -C ops setup
make -C ops local-db       # Linux x86-64, downloads pinned PostgreSQL binaries on first use
make -C ops init-db
make -C ops api
```

On other platforms, or to use Docker on Linux, run `make -C ops compose-db` in place of `make -C ops local-db`. Both options use port 55432 on loopback. For an existing PostgreSQL 16+ installation, configure a dedicated database and roles using the [database guide](db/README.md).

In a second terminal, run `make -C ops web`. Open [the shop dashboard](http://127.0.0.1:3000/app) and enter the token printed by `make -s -C ops shop-token` in your local terminal. The [local API reference](http://127.0.0.1:8000/docs) lists the routes. Credentials and database files stay outside Git.

`init-db` seeds a fictional demo shop, opened with that token. It starts with PKR 1,000 cash, zero stock, one milk product, customer Aslam and supplier Noor. Re-running setup, migrations or the seed preserves posted entries. The native database stores its files under `.local/pgdata`. Use `make -C ops stop-local-db` and `make -C ops local-db` to stop and restart it. Compose stores data in its named volume and can be stopped with `make -C ops stop-compose-db`.

To create a real shop with no demo records, run `make -C ops create-shop SHOP_NAME="Ali General Store"`. It has no products, parties or opening balances (the owner enters those on the **Other entries** page), and its owner token is printed once. Only the token's digest is stored, so a lost token cannot be shown again. This lasts until self-service accounts arrive.

## Run the packaged stack (Docker)

A clean machine needs only Git, Docker with Compose v2, and Python 3 (for the one setup script). Nothing else is installed on the host. From a fresh clone:

```bash
git clone https://github.com/AhmedLaiq34/QuikLog.git && cd QuikLog
python3 scripts/configure.py        # writes .env (mode 0600) with fresh database passwords and a demo token
docker compose up -d --wait         # builds both images the first time (several minutes), then starts everything
docker compose run --rm manage seed-demo                                  # optional: the fictional demo shop
docker compose run --rm manage create-shop --shop-name "Ali General Store" # a real shop; prints its token once
```

Open <https://localhost:8443> for the landing page; the shop app is at `/app`. The certificate comes from Caddy's own local authority, so the browser warns until you trust it; to trust it, copy the root certificate out with `docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt .` and add it to your system or browser store. The demo shop's token is `QWIKLOG_DEMO_TOKEN` in `.env` (`make -s -C ops shop-token`). To read entries and questions, add the Groq settings to `.env` as in [Model setup](#model-setup) and run `docker compose up -d` again.

| Service | What it is | Receives |
| --- | --- | --- |
| `db` | PostgreSQL 16 (Debian image, UTF-8 `en_US.utf8` locale for Urdu-script matching), volume `pgdata` | its administrator password only |
| `migrate` | Runs once per `up`: `provision`, then `migrate` | the three database DSNs |
| `api` | The FastAPI service, one worker, as uid 10001, read-only root file system; the quota store and follow-up key on volume `api-data` | the writer and reader DSNs, the Groq key and model, quota and sign-in settings set in `.env` |
| `web` | The dashboard (Next.js standalone server) as uid 1000 | nothing secret |
| `proxy` | Caddy: HTTPS on 8443 (HTTP 8080 redirects), `/api/*` to the API, the rest to the dashboard | the site name and ports |
| `manage` | Setup commands, only with `docker compose run` (profile `tools`) | the three DSNs and the demo token |
| `bot` | Placeholder for the Telegram bot (not built yet; profile `telegram`, never started by `up`) | nothing |

- **Nothing is exposed beyond this machine by default.** Only the proxy publishes ports, on 127.0.0.1. To show the stack on a local network, set `QWIKLOG_BIND_ADDRESS=0.0.0.0` and `QWIKLOG_SITE` to the host's name in `.env`; a phone must then trust the local certificate. For a public name that points at the host, set `QWIKLOG_TLS` to an email address and Caddy fetches a public certificate. Hosting it publicly is not part of this setup.
- **Secrets stay in `.env`**, which Git and the image build both ignore. Each service lists the variables it receives in `compose.yaml`; none reads the whole file. The database container never sees the model key, and the dashboard sees no secret.
- **Ports and names:** `QWIKLOG_HTTPS_PORT` (8443), `QWIKLOG_HTTP_PORT` (8080), `QWIKLOG_SITE` (localhost). The API's memory limit is `QWIKLOG_HOST_MEMORY_API` (3g until the help search's embedding model is sized).
- **An existing checkout:** `python3 scripts/configure.py` never rewrites an existing `.env`; it only appends `QWIKLOG_WRITER_PASSWORD` and `QWIKLOG_READER_PASSWORD`, which the stack needs, taken from the DSNs already there. The stack's database is its own volume and does not touch the native database on port 55432.
- **Check it:** `ops/smoke.sh` (or `make -C ops smoke`) checks health and readiness through the proxy, the dashboard, a structured entry posted and read back, the Urdu-script locale, non-root users and that no secret is where it should not be. CI builds the images and runs it whenever packaging files change.
- **Stop or remove:** `docker compose down` stops the stack and keeps the data; `docker compose down -v` deletes the volumes and with them every shop's books.
- **Help search:** the knowledge base's passages are not written yet, so the packaged stack runs Ask without help search and does not pass `QWIKLOG_ASK_HELP_INDEX` (a path in `.env` names a file on the host, not in the container).

## Reconcile a purchase and a credit sale

| In the dashboard | What to check |
| --- | --- |
| Choose **New entry**. Enter `Bought 10 bottles of milk from Noor at PKR 100 each` and create a draft. | The draft shows PKR 1,000 total, asks how much cash was paid and asks you to check the reading against your words. The books still show zero stock. |
| Enter 1000 in **Cash paid (PKR)**, tick each warning, save the revision and approve it. | The receipt shows ten bottles purchased. Cash is zero and inventory is worth PKR 1,000. |
| Start a new entry with `Aslam ko do botal doodh udhaar diye.` Check the two bottles, the price of PKR 150 marked as the catalogue price and zero cash. Tick the warning, save, approve, then retry the confirmation. | Both confirmations return the same event. Stock is eight bottles worth PKR 800. Net sales are PKR 300, cost of goods sold is PKR 200 and Aslam owes PKR 300. |
| In **Ask Enterlogue**, ask `aaj Aslam ka kitna udhaar baqi hai?` or `How many bottles of milk were sold today?` | The answer includes the business date, amount or quantity, and a link to the posted sale. Open that link to inspect the source wording, prices and payment. |

The figures assume the fresh seeded shop. Additional products, aliases and customer or supplier accounts can be created under **Catalogue**. Each receipt retains the confirmed draft version. A stale approval, an oversale or an unresolved credit party prevents posting.

**If an approval reply is lost.** The dashboard saves the draft in the tab before sending the approval, as it does for payments. The card is locked until the outcome is known, so the entry cannot be changed or entered again. **Retry confirmation**, or **Check this approval** after a reload, sends the same key and gets the same receipt: it posts once. The saved draft lives in that browser tab, so closing the tab discards it. Check **Balances** before entering it again.

## Receive a customer payment or pay a supplier

After the two-bottle sale above, open **Statements** and choose Aslam. Enter PKR 100 as cash received and preview it. The preview identifies the credit sale and shows how the payment will reduce his balance from PKR 300 to PKR 200. Confirm the revision, then open the dated payment receipt from the statement. Asking the same udhaar question now returns PKR 200, with links to both the sale and the receipt.

For a supplier with an open credit purchase, choose their statement and enter the cash amount paid. Review how much will go against each bill. For either role, the default applies cash to the oldest outstanding documents first. Selecting one document limits the payment to its outstanding amount. If another posting changes the reviewed party balance or allocation, refresh the preview before confirming.

To reproduce the two-party example on a fresh shop, enter `Bought 10 bottles of milk from Noor at PKR 100 each on credit`, confirm the same credit sale to Aslam, receive PKR 100 from Aslam and pay Noor PKR 400. The ledger ends with PKR 700 cash, PKR 200 receivable and PKR 600 payable. The eight bottles still carry PKR 800 of inventory value.

For an existing checkout, run `make -C ops init-db` and restart the API after updating the code. Migration 004 makes earlier credit sales and purchases available for settlement. Receipts and payments are entered through the structured statement form, and the owner chooses whether they went through cash, bank or a wallet.

**Before applying migration 009 to a database that holds real entries, take a copy with `pg_dump`.** It turns each shop's `opening_cash_paisa` into an opening entry and then drops that column, so going back means restoring the copy. Balances, statements and the trial balance are unchanged by it. See the [database guide](db/README.md#upgrade-for-the-completed-ledger).

## Open the books, record expenses, count stock, return goods, correct an entry

- **Other entries** has three forms. *Opening balances* takes counted stock with its total cost, the balance of each tender, or one customer's or supplier's old debt. A shop can open only once for each product and tender; later differences are a stock count or a correction. *Expense* takes one of nine categories (rent, utilities, wages, transport, cleaning, packaging, repairs, fees, other; "other" needs a note) and how it was paid. *Stock count* takes the counted quantity for each product and a reason; a shortage is written off at the moving-average cost, and for a surplus the owner types its value (the card offers the average and never fills it in).
- On any receipt, **Return items** takes goods back from a customer (resalable or damaged) or sends them back to a supplier. The card shows the part that reduces what is still owed and the part that is refunded or received through a tender. Several partial returns recover the invoice exactly. A supplier return line with a credit of zero is booked as a loss: the card warns, and approval needs a reason.
- On any receipt, **Correct this entry** posts a reversal with a reason, and can open a replacement in the usual card. One approval posts both. An entry cannot be reversed while a later entry still depends on it (it moved the same product, or settled or returned against the same document); the card lists those entries so they can be corrected first, newest first. A reversal counts in reports on the day it is posted, not on the day of the entry it reverses.
- **Reports** shows profit, the tender books, stock value, the trial balance and all entries. Profit depends on the costs and expenses that were entered.

## Model setup

Use a key from a Groq **Free** organization. Put it in the untracked root environment file with these two lines, and restart the API. The dashboard needs only its shop token.

```dotenv
GROQ_API_KEY=your-key
QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1
```

The model choice, its measured limits and its risks are recorded in [ADR 001](docs/Phase%200%20Docs/001-groq-free-tier-measurements.md). `qwen/qwen3.8-27b` is the code default, so the model line is optional. Each model role can run on its own model: `QWIKLOG_GROQ_MODEL_ENTRY`, `_NUMBERS`, `_REVIEW`, `_QUESTION`, `_RESEARCH` and `_CLARIFY`. Unset means `QWIKLOG_GROQ_MODEL`. Ask's two roles, `QWIKLOG_GROQ_MODEL_ASK_STEP` and `QWIKLOG_GROQ_MODEL_ASK_REPLY`, default to `openai/gpt-oss-20b` instead, so the global setting does not move them. A model outside the allowed list is refused before any call; there is no automatic switch to another model. Do not set `QWIKLOG_GROQ_MODEL_RESEARCH` while the frozen research experiment runs.

**Why the free-plan confirmation is needed.** The project spends no money. Enterlogue refuses every Groq call unless it has both `GROQ_API_KEY` and `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1`. The code cannot tell from a key whether the account is free or pay-as-you-go, so a person checks and records it. Without this, a key from a paid account would be billed for every typed entry and question.

Before adding the line, open the [Groq console](https://console.groq.com) and check your plan. A console that offers **Upgrade to Dev Plan** is on the Free plan.

The line only records that check. It does not change anything at Groq, and nothing re-checks it. If the account is ever upgraded, remove the line.

Each team member sets these in their own `.env`. Never commit `.env` or share a key in chat.

The fallbacks and silent defaults in the code are listed in the [build plan](QWIKLOG_BUILD_PLAN.md), section 3.

## How entries and questions are read

An entry passes through five steps (a LangGraph pipeline, `capture/graph.py`):

1. **Read** (model): the transaction, each quoted name and number, and search words in Roman and Urdu script.
2. **Lookup** (code): up to eight of the shop's products and parties like those words.
3. **Numbers** (model, only when a number is said in words): a second reading of just those numbers.
4. **Review** (model, a different prompt): checks the draft against the words and points at records by label.
5. **Guard** (code): quotes, digits, offered labels, agreement between the readings and arithmetic. It makes the draft card.

An entry makes two model calls, or three with a spelled number. If any step fails, the entry fails with an error and the words are kept; nothing substitutes for a step. Each step is recorded. When more than one record could be meant, the card offers them instead of choosing.

Code also checks what the words say, and the card shows what it filled in:

- **Credit.** "udhaar", "ادھار" or "on credit" with no amount read raises a warning. Zero cash is accepted only with credit or no-cash words.
- **Cash.** The model never adds up. For "cash" or "paid in full" with no amount, Python fills in the invoice total and the card says so.
- **Amounts said in words.** A price, payment or discount with any part spelled ("pachpan", "5 sau", "ڈیڑھ سو") is never filled in. The number reader reads it and the card offers it ("Use PKR 55.00") for the owner to tap, with the review's value too when it differs.
- **Quantities said in words** ("do", "pachees kilo") are filled in only when the number reader agrees with the first reading and the review does not differ.
- **Review disagreements.** A different digit amount, a total used as a price, a different transaction type or an amount the draft lacks is named in a warning. The review never fills a field.
- **Price.** A sale with no stated price takes the catalogue price, marked as such. If the words may hold a figure the draft does not use (a number, a spelled amount or a currency word), or the review heard a price, the price is left blank instead.
- **Digital payments.** Easypaisa, JazzCash, bank, card and cheque money is not cash. When the words name one, only an amount the words call cash is recorded, nothing is filled in, and a warning asks for the cash amount.
- **Discount.** A mentioned discount with no amount read is left blank, never zero.

Ask Enterlogue interprets a question into a supported measure, then reads the figure and its receipts from PostgreSQL. Choosing an offered customer or product resumes the question without another model call. If the measure or time period is unclear, the shopkeeper can type a short reply, which uses one call. Both use a signed continuation that expires after 15 minutes. The dashboard keeps the typed words when quota or the provider is unavailable.

To enable speech, set `QWIKLOG_TRANSCRIPTION_MODE=groq` and restart the API. Recorded browser audio uses local FFmpeg to convert the clip to mono PCM before Groq transcription. A 16 kHz mono PCM WAV works directly. Keep clips within 10 MiB and two minutes. Audio budgets use `QWIKLOG_GROQ_AUDIO_RPM`, `QWIKLOG_GROQ_AUDIO_RPD`, `QWIKLOG_GROQ_AUDIO_ASH` and `QWIKLOG_GROQ_AUDIO_ASD`. Review the transcript before creating an entry.

Every model call uses the local gateway. Set `QWIKLOG_GROQ_RPM`, `QWIKLOG_GROQ_RPD`, `QWIKLOG_GROQ_TPM`, `QWIKLOG_GROQ_TPD` and `QWIKLOG_GROQ_OTPM` (output tokens a minute, which Groq limits on the default model) at or below the organization’s actual limits. 

Beneath the account's limits, the gateway keeps its own allowances:

| Setting | Default | Limits |
| --- | ---: | --- |
| `QWIKLOG_SHOP_DAILY_TOKENS` | 100,000 | Tokens one shop may use in 24 hours |
| `QWIKLOG_ACTOR_RPM` | 10 | Model requests one person may send in a minute |
| `QWIKLOG_RESEARCH_DAILY_TOKENS` | 50,000 | Tokens experiment and evaluation runs may use in 24 hours, so they cannot use up the shops' quota |
| `QWIKLOG_BUDGET` | `product` | Set to `research` to charge a process's calls to that allowance |

`GET /api/health` says the process is up. `GET /api/ready` says it can serve: database (migrated), quota store and follow-up key. It does not check the model key, because the books can be read without one.

All API and experiment workers share `QWIKLOG_GATEWAY_DB` (default `.local/groq-gateway.sqlite3`). API workers also share `QWIKLOG_CONTINUATION_KEY_FILE` (default `.local/continuation.key`). Keep these files private. SQLite stores model-call reservations, cooldowns and redacted audit events.

Migration 005 gives each shop actor an owner or viewer role. Run `make -C ops init-db` then restart the API after upgrading. Existing actors retain owner rights. A viewer may inspect the shop’s books. Everything that uses the model (entries, questions and voice), adding catalogue records, and confirming payments or invoices require owner permission. Administrators manage these roles in `shop_actors`.

`/api/ask` serves only the shop's own questions. The research experiment runs from the command line, never through the API. See the [research guide](research/README.md).

## Tracing an entry or answer

Every entry and question is recorded in PostgreSQL, including failures, so a wrong draft or answer can be traced. The words are saved before the model is called. If they cannot be saved, the model is not called.

| Table | Holds |
| --- | --- |
| `interpretations` | The words, mode, model, prompt and schema hashes, code version, the first reading's raw reply, the draft the code made, the draft's warnings, status and error |
| `interpretation_steps` | One row per step of an entry: its input, model, hashes, raw reply, parsed result, tokens, latency, status and error |
| `questions` | The question, any reply or chosen record, the interpreted plan, disposition, answer, SQL, parameters, evidence IDs and the earlier turn it continues |

Only the shop's own credential can read its rows, and a completed record cannot be changed by the application. With the migrator DSN:

```sql
SELECT created_at, status, model, input_text, raw_output, parsed, issues, error
FROM interpretations WHERE draft_id = 'the draft id';
```

**Retention.** Raw model replies, and the inputs of each step, are kept for 180 days. The words and results stay. Clear older raw replies with `.venv/bin/python -m qwiklog.platform.manage purge-audit` (with the migrator DSN). Nothing runs it automatically yet; packaging in Phase 6 will schedule it. The gateway's SQLite log holds call metadata only, never shop words.

## Verification and research

Start the database first. None of these call Groq or spend quota.

```bash
make -C ops test            # backend, PostgreSQL and workflow tests
make -C ops lint
make -C ops e2e             # browser tests
npm test --prefix apps/web
npm run build --prefix apps/web
npm run typecheck --prefix apps/web
.venv/bin/python -m research.pilot
```

**Backend tests** create temporary databases or unique test shops. A suite-wide rule removes the Groq key and model settings that `.env` supplies, and fails any test that opens a connection outside this machine. Without database settings the PostgreSQL tests are skipped locally; in CI they must run.

**Browser tests** use Playwright. Run `npx playwright install chromium` once from `apps/web`, or set `CHROME_BIN` to an installed Chrome. They start the real API on a temporary database with Groq replaced by the replies in `tests/replies.json`, and a dashboard build on port 3765. That build points at the test API, so run `npm run build` again before using `next start`.

**Evaluation.** `.venv/bin/python -m evals.run --suite entry` re-scores the saved live replies without calling Groq. The [evaluation guide](evals/README.md) explains live runs, which spend quota.

**CI** (`.github/workflows/ci.yml`) runs all of the above on every pull request, plus dependency vulnerability scans and two guards: applied migrations are never changed, and no commit credits a co-author.

The pilot scores 12 development families in four language forms across three retrieval conditions, replaying each decision on two synthetic snapshots. It can also write per-attempt traces. The [pilot protocol and commands](research/README.md) distinguish the deterministic regression check from model inference.

## Repository map

| Path | Ownership |
| --- | --- |
| [ops](ops) | Local development commands and Docker Compose configuration |
| [services/api](services/api) | Python project manifest, dependency lockfile and API package |
| [apps/web](apps/web) | Dashboard, entry review, audio capture, receipt inspection and questions |
| [services/api/qwiklog](services/api/qwiklog) | FastAPI routes and the platform, capture, ledger, ask, reporting and research packages. `research` is the frozen experiment and shares no code with the product |
| [db/migrations](db/migrations) | Ordered database schema, tenant policies, ledger constraints and reporting views |
| [research](research) | Frozen development questions, synthetic fixtures, reference results and pilot runner |
| [tests](tests) | Module tests and the public HTTP purchase-to-evidence workflow |
| [evals](evals) | Entry and question cases, saved model replies and the scorer |
| [docs/submission](docs/submission) | Submission documents: architecture, AI card, AI tool declaration, product requirements |
| [docs/proposals](docs/proposals) | Initial and refined proposals, plus supervisor feedback |
| [docs/course/assignment-3](docs/course/assignment-3) | Official assignment brief and evaluation rubric |
| [docs/assessment](docs/assessment) | Milestone readiness guide and narrated project overview |
| [docs/Phase 1 Docs](docs/Phase%201%20Docs/Phase_1_Handoff.md) | Ledger completion: handoff, completion report, ADR 002, decisions and open issues |
| [QWIKLOG_BUILD_PLAN.md](QWIKLOG_BUILD_PLAN.md#1-where-we-are) | Build plan: where the project is, team ownership, acceptance criteria and later release work |

The [refined proposal](docs/proposals/Qwiklog_Refined_Proposal.md) defines the full product. Later milestones include natural-language capture of the new entry kinds, owner-made expense categories, Telegram linking and the held-out research study. The [phase log](QWIKLOG_BUILD_PLAN.md#19-phase-log) records what has been built and verified.
