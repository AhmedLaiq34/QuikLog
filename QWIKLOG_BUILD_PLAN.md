# Qwiklog build plan

The working agenda for building Qwiklog into a complete product and writing its research paper, phase by phase. Agreed with the repository owner on 30 November 2026, starting from commit `2b47224`.

Each phase is built in its own working sessions. Start a phase by reading this file's overview sections (1 to 6) and that phase's section. Then agree the detailed task list for the phase before writing code. When a phase finishes, tick its exit checks and record it in the phase log (section 19).

---

## 1. Where we are starting from

`main` after Phase 0 and the fix pass (`4ac8c88`), plus the entry graph and its draft card, which are built and open as pull requests 17 and 18 for the owner's review (CI green, not merged). Rewritten on 2 December 2026 from the [Phase 0 handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md), the [completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md) and the [entry graph plan](docs/implementation/phases/entry-graph-and-fix-pass.md). Where this and the code differ, check the code.

- **Phase 0 is complete.** All ten tasks are merged and every exit check was run. No person has reviewed any of it.
- **The entry graph is built (Phase 3's core, ahead of schedule).** A LangGraph pipeline reads an entry (model), looks up the shop's records (code), reads spoken numbers (model), reviews the draft with a second prompt (model, always) and checks it in code. Every step is recorded (migration 007), and similar names are found with `pg_trgm` (migration 008). [ADR 004 part 1](docs/decisions/004-entry-graph.md) has the design and the measured costs. Until PR 17 merges, `main` still runs the single-call pipeline.
- **Baseline on the branch:** 510 backend tests, lint and CI pass. 20 browser tests of the new card pass against a mocked API only.
- **Working today:**
  - Typed sale and purchase drafts with review and approval, moving-average stock and cost, cash and credit, customer receipts and supplier payments, party statements and tenant isolation.
  - A value that fails its check blanks only its own field. A spoken amount is offered for a tap and never filled. When more than one record could be meant, the card offers them, with the whole catalogue in a list and a link to add a missing product.
  - `qwen/qwen3.8-27b` (a preview model) reads entries and questions through a quota gateway with per-shop, per-person and research allowances. Only the owner uses the model. There is no offline mode.
  - Ask answers four measures: stock, quantity sold, net sales and customer receivable.
- **What the graph costs, measured live on 2 December 2026:** about 2,500 tokens and 2.4 model calls an entry, against about 950 and 1.1 for the single call. On one account's Qwen allowance (200,000 tokens a day) that is about 80 entries a day, against about 210.
- **What it gained, on 15 sentences (a smoke test, not an accuracy figure):** no wrong value filled without a warning (the single call had one), no wrong record, and 2 fields left blank or not offered when they should have been, against 8.
- **Evaluation data:** 52 development sentences by one author (Track E). The saved replies for the old single call give 25 of 30 entries and 22 of 22 questions exactly right.

The lead's review of Phase 0 found these gaps by running the code with a stubbed model. They show what the code lets through, not how often the model does it.

| Gap | Shop example | State |
| --- | --- | --- |
| 1. Digits with a number word | "1 doodh 5 sau ka": if the model drops "sau", PKR 5 reached the card with no warning | **Mostly closed** by the graph: the reading, the number reader and the review all see it, and nothing spoken is filled. It still depends on the models flagging the word. The live smoke test passed |
| 2. Digits the check did not see | "rs150", "1,500" with a wrong model value | Closed by the fix pass (F2) |
| 3. Backup models cut off | Reply limits were sized for Qwen | Limits are set per model (F3). Only a plain call was checked live on `gpt-oss-20b`; its accuracy on the graph is not measured |
| 4. This section described the past | | Closed (F1) |
| 5. Names match only as saved | "dudh" did not find Milk; "chai" offered no choice of teas | **Closed for the cases tried:** the model writes search words and the database finds similar names and aliases. "dudh" found Milk and "chai" offered Red Tea 95 g and 190 g. Not yet tried on a shop with no alias, or on a name with no similar spelling (needs the clarification in Phase 3) |
| 6. **New:** a long entry is refused | An entry of more than 4 items is refused with "split it" on Qwen, because the review's reply must fit Groq's 1,000 output tokens a minute. The single call took up to 4,000 characters | **Open.** Phase 3, task 3.1 |
| 7. **New:** the cost per entry | About 2,500 tokens an entry, about 80 a day on one account | **Open.** The owner decides (section 18); Phase 3, task 3.2 |

Also still open:

- A price the model drops completely gets the marked list price.
- A wrong posting cannot be corrected until Phase 1 adds reversals.
- Word lists in code break the language rule (section 3) until Phase 3 replaces them.
- The research experiment cannot measure a model yet (Phase R0).
- Speech is untested live, Groq's terms of use are unread, a lost owner token cannot be reissued, and the two proposal PDFs are out of date.

Supporting documents:

| Document | Use |
| --- | --- |
| `docs/implementation/phases/entry-graph-and-fix-pass.md` | The approved fix pass (F1 to F3) and entry graph (G0 to G10) |
| `docs/Phase 0 Docs/` | Where Phase 0 left things. Start with the handoff |
| `genai-practice-notes/genai-lessons-for-qwiklog.md` | Course lecture lessons applied to Qwiklog, with a practice checklist |
| `refinement/bookkeeping.md` | Posting rules and the sugar reconciliation fixture. Read before any ledger work |
| `refinement/language.md` | Entry flow, alias rules and language acceptance fixtures |
| `refinement/retrieval.md`, `refinement/evaluation.md` | Research method and benchmark protocol |
| `docs/proposals/Qwiklog_Refined_Proposal.md`, `docs/proposals/Dr.Akhtar_Analysis.md` | Product scope and supervisor concerns |

Ignore milestone labels, points, percentages and deadlines in those documents. Do not read or update `docs/course/`, `docs/assessment/` or `refinement/delivery.md`.

## 2. The end state

**Product: complete, demonstrable, one step short of real users.** Everything in the refined proposal and the `refinement/` specifications works end to end:

- Shopkeepers register, sign in, create a shop and invite viewers. No demo seed is needed.
- The full ledger: opening balances, purchases and sales with several items, split tenders (cash, bank, wallet), credit, receipts and payments, sales and supplier returns, expenses, stock counts, pack conversions, and corrections by linked reversal.
- Entries and payments by typing or speaking in Roman Urdu, Urdu script, English or a mix, with clarification that keeps every other field.
- Questions and reports on stock, sales, purchases, expenses, customer and supplier balances, profit and period comparisons, each figure linked to its records.
- A Telegram channel using the same drafts and approval.
- Groq models interpret words, and nothing substitutes for them. If the models cannot be used, entry and questions fail with a clear error.
- Packaged to run on one host with Docker Compose, with backups and a rehearsed restore.

**Where we stop.** No paid hosting, scaling or production identity provider. Before real users, the owner plans to move to paid model APIs behind a privacy gateway. That is outside this plan.

**Research: a paper** on a question confirmed by the early check in Phase R0, with a frozen benchmark, a reproducible run and an honest analysis.

## 3. Constraints and rules

**Hard constraints**

- **Zero spend.** No paid APIs, hosting, storage or logging services.
- **All model inference goes through the Groq free tier**, rate-limited per model by the gateway.
- **Least privilege.** The model sees only what the authenticated shop and role allow. Posting, catalogue changes and alias learning need an explicit user action.
- **Auditable.** It must be possible to reconstruct what happened, which evidence was used and where something failed.
- **No trained prompt-injection classifier** in this plan. Input and tool-boundary controls stay.
- Sending shop sentences, including customer names, to Groq is accepted for development. It is not accepted for production.

**Engineering rules**

- **The principle stays:** the model interprets words, Python validates, PostgreSQL computes every amount, and the human approves every posting.
- **No code interprets the user's language** (owner, 1 December 2026). Reading the words, matching them to records and understanding numbers, spellings and wording belong to model steps only. Code may check the shape of a model reply, check that a quoted phrase appears in the words, check that a chosen ID was among those offered, compare two model readings, run fixed database lookups on search words the model wrote, and compute amounts. Number-word tables, spelling keys, word lists and code-based name matching are out. The Phase 0 checks in `capture/words.py`, `capture/vocab.py` and the question qualifiers break this rule; they stay until the Phase 3 pipeline matches or beats them on the evaluation sets, then they are removed. Whether a number-word table may be used **only to flag** a mismatch (never to fill a field) is the owner's decision after the number-word experiment (section 10, 3.0).
- **No fallbacks unless they make sense.** The product is built around LLMs and is not expected to work without them. Every fallback that is added, kept or found is reported to the owner and listed in the register below.
- **No offline interpretation mode** (after task 0.10). Deterministic Python stays for validation and every calculation.
- **Tests and CI never call Groq.** They use recorded or stubbed model replies. Each developer uses their own free-plan key, kept in `.env`.
- **Never edit an applied migration.** Add a higher-numbered file: 006 is the audit store, 007 and 008 belong to the entry graph, and Phase 1's ledger schema is 009. A new event kind needs its own balance validator, a review of the reporting views and reader grants, and (if it moves money out) the posting-lock and cash-availability triggers.
- **Money is integer paisa, quantities are decimal strings,** the business calendar is Asia/Karachi and IDs are UUIDs.
- **Prompts, schemas and model settings are versioned.** Any change to them is re-evaluated against the evaluation sets before it is merged (Track E).
- **Product code must not change research results.** After Phase 0 the experiment code is frozen separately. Re-run the pilot whenever shared code changes.
- **Frontend:** read the relevant guide under `apps/web/node_modules/next/dist/docs/` before writing Next.js code (`apps/web/AGENTS.md`).
- **Repository:** no loose files in the root apart from this plan, the README and standard configuration. Decisions go in `docs/decisions/`, and phase logs in `docs/implementation/phases/`. Phase 0's documents, including ADR 001, are together in `docs/Phase 0 Docs/` (owner's request, 1 December 2026).
- **Git:** commit and push only when the owner asks. Commits are authored by `i230657@isb.nu.edu.pk`, the account signed in to the GitHub CLI. **Every commit has a single author: never add a `Co-authored-by` trailer**, even if a tool suggests one (`CLAUDE.md`). Check outgoing commits before pushing. Never commit `.env`, keys, `.local/`, `course-lectures/` or `PHASE_PROMPTS/`.

### Fallback register

Every fallback or silent default that changes what the product does. Update it whenever one is added, changed or removed. Ordinary settings with defaults (quota ceilings, file paths, ports, local API address) are not listed.

The entry graph (1 to 2 December 2026) adds no substitute path: a step that fails (a model call, an invalid reply, a record that was not offered, an item the review left out) fails the entry with a clear error, and there is no fallback to the earlier single call.

Removed in Phase 0: the offline rule parser and question interpreter and their unset-mode default; the error messages suggesting manual entry; `QWIKLOG_QUERY_MODE=model` silently meaning `groq`; an offline-only rule answering the balance question without a model; the unmarked catalogue price of the offline parser; the guessable seed token; the `gpt-oss-20b` model default; and model calls running without naming a shop.

| Fallback | Where | Decision |
| --- | --- | --- |
| A 16 kHz mono WAV works without FFmpeg, and the error suggests uploading one | `audio_gateway.py` | Remove (Phase 5): FFmpeg is required |
| A wrong transcript can be re-recorded, edited or typed instead | Voice review (Phase 5) | Keep: typing is a normal input and still uses the model |
| A sale with no stated price takes the catalogue price, marked as such. Not applied when the words hold an unexplained figure, when a price was said in words, when the review heard a price the draft lacks, or when the product is only offered | `capture/guard.py`, draft card | Keep: shown before approval. Known gap: if the reading and the review both drop a price completely (no price and no stray unit), the catalogue price still fills |
| Cash words with no amount ("cash", "paisay de diye", "paid in full"): the invoice total is filled in as cash, marked as such. Not applied when any amount is spoken, disputed by the review or heard only by the review | `capture/guard.py`, `capture/words.py`, draft card | Keep: shown before approval. Added in 0.9, tightened by the entry graph |
| An amount of money with any part said in words ("pachpan", "5 sau") is not filled in. The number reader suggests it and the owner taps to use it; the review's value is offered beside it only when it differs. If the reader gives no amount, the card asks the owner to type it. If the reader call fails, the whole entry fails with an error | `capture/numbers.py`, `capture/guard.py`, draft card | Keep: nothing said in words reaches the books as money unconfirmed. Added 1 Dec 2026, widened by the entry graph |
| A quantity said in words **is filled in** when the number reader and the entry reading give the same value and the review gives no different one. Otherwise it is blank and the readings are offered | `capture/guard.py`, draft card | Keep: two readings agree and the owner approves the card. Two calls to the same model can make the same mistake, and spelled quantities are not yet measured. Added 1 Dec 2026 (entry graph) |
| The review gives no value (null, or one that cannot be a number) for a field: it counts as no objection and the reading's value stands. A review that differs from a digit amount also leaves the reading's value, with a warning naming both | `capture/guard.py` | Keep: the review only questions the reading, it never fills. Added 1 Dec 2026 (entry graph) |
| The record the review points at **is chosen** even when the said words are not exactly its name or alias ("dudh" for Milk); a warning names both. With two or more exact records, or "ask", nothing is chosen | `capture/guard.py`, draft card | Keep: shown before approval. Added 1 Dec 2026 (entry graph) |
| A number is treated as spelled when the entry reading marks it "words" **or** its quote has no digits, whatever the reading marked | `capture/guard.py` | Keep: the safer of the two. Added 1 Dec 2026 (entry graph) |
| A cash phrase in which the number reader finds no amount ("paisay de diye") is ignored, and the cash-words rule above then applies, unless the review heard an amount | `capture/guard.py` | Keep: no amount was said. Added 1 Dec 2026, replacing a word-list check |
| A word the entry reading gave as the unit, which is not a known unit and came with no price and a quantity of 1, is taken as the price suggestion if the number reader reads an amount from it | `capture/guard.py` | Kept (G10, 2 Dec 2026): seen live ("painsath" returned as the unit). The 15-sentence smoke test has no such sentence, so it did not show whether the rule is still needed. Added 1 Dec 2026 |
| A question whose period the model left out takes it from the words (aaj, abhi, now, kal) | `ask/questions.py` | Keep: the words state it. Added in 0.9 |
| A unit equal to the product's own name ("3 jam") is read as no unit | `capture/guard.py` | Keep: the quantity is shown in the product's unit. Added in 0.9 |
| A currency word the model gives as the unit of a money question ("rupay") is ignored | `ask/questions.py` | Keep: the word names money, not a product unit. Added in 0.9, registered 1 Dec 2026 |
| No unit said: quantity and price are read in the product's base unit | `capture/guard.py` | Keep: the unit is shown on the card |
| With a quantity of exactly 1, a stated amount is accepted as the unit price without "each" or "fi" | `capture/guard.py` | Keep: for one unit the total and the price are the same |
| A quote the model shortened with "..." counts as the words if its parts appear in order | `capture/guard.py` | Keep: the field is shown for review. Added in 0.9 |
| An amount said in words may be offered on the check step's say-so: if it says an amount was spoken, or that it is per unit when the quote does not say, the value is offered for a tap | `capture/guard.py` | Keep: nothing is filled. Added 1 Dec 2026 after the first live run |
| An entry of more than 4 items is refused with "split it" on the default model | `capture/graph.py` | Keep until the account's output limit changes: it is a limit, not a substitute path. Added 1 Dec 2026 |
| No stated discount means zero. Not when the review heard a discount, or the words mention one: then it is blank | `capture/guard.py` | Keep: shown before approval |
| An unreadable `Retry-After` from Groq means waiting 60 seconds | `gateway.py` | Keep |
| If browser storage is blocked, the sign-in is silently not remembered after a reload | `apps/web/app/page.tsx` | Keep until 2.1 replaces sign-in |
| If browser storage is blocked, an unresolved approval cannot be recovered after a reload. The card says to keep the tab open | `apps/web/components/Capture.tsx`, `PaymentReview.tsx` | Keep: the person is told. Added for entries in 0.3 |
| The study shrinks to 24 question families if review time or quota runs short | Research protocol (R1, R2) | Keep: declared before the test set is opened |

## 4. Team and workstreams

Three people. The phases are ordered so that three streams can work at once with few collisions.

| Stream | Main ownership | Phases |
| --- | --- | --- |
| **A. Ledger and platform** | Migrations, posting, reports, accounts, catalogue | 0 (provisioning), 1, 2, 6 (packaging) |
| **B. Language and AI** | Gateway, extraction, vocabulary, Ask interpretation, voice, Telegram | 0 (gateway and audit), 3, 4 (interpretation), 5, 6 (Telegram) |
| **C. Web, evaluation and research** | Dashboard, evaluation data, research harness and paper | 0 (CI and web fixes), Track E, R0 to R3, web work for every phase |

The research study needs three distinct roles, which map onto the three people: **author** (writes question families and gold data), **independent reviewer** (checks meaning and gold results without seeing the author's interpretation) and **adjudicator** (settles disputes). Rotate the roles across question families so nobody reviews their own work.

Voice testing needs three consenting speakers. One speaker's recordings are reserved as the held-out test speaker before any tuning (Phase 5).

## 5. How each phase is run

1. **Open.** Read sections 1 to 6 and the phase section. Check the phase's entry conditions.
2. **Plan.** Agree a task list for the phase with the owner. Record any design decision as an ADR in `docs/decisions/NNN-title.md`: context, options, decision, consequences.
3. **Build** in small, reviewable steps. Each step comes with tests. Database changes are new migrations, and their constraints get their own tests.
4. **Evaluate.** Run the backend tests, web tests, build, offline pilot and, for language or AI changes, the relevant evaluation set (Track E). Record scores in the phase log.
5. **Review.** Run a code review of the phase diff and fix real findings. Try the main workflows in the browser.
6. **Close.** Tick the exit checks, update the README and the phase log, and commit when the owner asks.

**Definition of done for every phase**

- All exit checks are met and verified by running them, not assumed.
- Tests, build and pilot pass in CI.
- No regression on the frozen evaluation sets, or a regression explained and accepted by the owner.
- Every new model call goes through the gateway, has a versioned prompt and schema, and is covered by the audit store.
- The README and phase log describe the change and how to use it.

## 6. Phase map

| Phase | Name | Depends on | Size |
| --- | --- | --- | --- |
| **0** | Foundations and safety net | none | L |
| **R0** | Research harness repair and headroom check | 0.5 | M |
| **1** | Ledger completion | 0 | L |
| **2** | Accounts, catalogue and vocabulary | 0, ledger schema from 1.1 | L |
| **3** | Language entry | 0, 1, 2.3 (lookup already built), Track E dev set | L (core built: the entry graph, PRs 17 and 18) |
| **4** | Ask and reports | 1, 2.3, 3.0 decision | L |
| **5** | Voice | 3 | M |
| **6** | Telegram, packaging and release | 3, 4 (5 for voice notes) | L |
| **R1 to R3** | Benchmark, frozen study, paper | R0 decision, 4 | L |
| **Track E** | Evaluation data | starts in Phase 0, runs throughout | ongoing |

Sizes are relative: S is a few sessions, M about a week of focused work, and L several weeks.

```
Phase 0 ──┬── Phase 1 (ledger) ──┬── Phase 2 (accounts, catalogue) ──┐
          │                      │                                   ├── Phase 3 (entry) ── Phase 5 (voice) ──┐
          ├── R0 (research check)│                                   └── Phase 4 (Ask, reports) ──────────────┼── Phase 6 (Telegram, release)
          └── Track E (evaluation data, all phases) ─────────────────────────────────────────── R1 ── R2 ── R3 (paper)
```

Phases 1 and 2 can overlap once migration 009 (the ledger schema) is in. Migration 006 is the Phase 0 audit store. Migrations 007 and 008 belong to the entry graph, a part of Phase 3 built early (section 10). They must be on `main` before 009 is applied anywhere, because migrations are applied strictly in number order, so **PR 17 merges before Phase 1 starts**. R0 runs alongside Phase 1. Phase 3's architecture research (3.0) is done.

---

## 7. Phase 0: Foundations and safety net

**Goal.** Make every later change safe, traceable and measurable, fix the defects that lose shop data or fail on the headline sentences, and remove offline mode.

**Entry conditions.** None. A Groq free-plan key is in place.

### Tasks

**0.1 Repository hygiene and CI** (Stream C)
- `.gitignore` already ignores `course-lectures/` and other local files (done 30 November 2026).
- Add `.env.example` listing every variable, with model settings commented out.
- Add GitHub Actions: backend tests with a PostgreSQL service, web tests, production build, offline pilot and a dependency vulnerability scan (`pip-audit`, `npm audit`). Check the free minutes for a private repository. CI never calls Groq. The "offline pilot" is the research harness's deterministic regression check, not a product mode; it stays until R0 replaces it with recorded replies.
- Add `ruff` and TypeScript `--noEmit` checks.

**0.2 Keep partial entries** (Stream B)
- In `capture/provider.py`, a phrase or number that fails its check blanks that field and adds an issue naming it. The rest of the entry is kept. Only an invalid schema rejects the reply.
- Compare source phrases after normalising case, Unicode and whitespace (`vocab.normalize`), not byte for byte.
- In `capture/__init__.py`, a missing unit is not a unit mismatch. Keep the quantity and price, read them in the product's base unit, and show that unit on the card. Block them only when a different unit was actually said.
- Test with recorded replies: "Noor se 10 bottles khareedi 100 rupay each ki" (keep purchase, Noor, 10 bottles and PKR 100 each, then ask which product and how much was paid), "noor" and "bottles" variants, and "Aslam ko 2 doodh becha 150 ka" (keep Aslam, milk and 2, then ask whether 150 is per bottle or the total).

**0.3 Lost approval recovery** (Streams A and C)
- No new read endpoint (decided 30 November 2026): retrying the confirm with the saved key returns the same event.
- Store a checkpoint in `sessionStorage` before confirming a merchandise draft, as `PaymentReview.tsx` already does. On reload, offer "check this approval" instead of losing the draft.
- Browser smoke test: drop the confirm response, reload, and confirm that retrying returns the same event.

**0.4 Audit store for interpretations** (Stream B)
- Migration 006: tenant-scoped, row-level-secured tables:
  - `interpretations`: workflow (entry, question, reply), draft or question ID, mode, model, prompt hash, schema hash, code version, raw model output, parsed result, issues, status and timestamps.
  - `questions`: question text, the interpreted plan, disposition, the SQL and parameters used, evidence IDs and the continuation chain.
- Store the input text even when extraction fails, so a failed entry is not lost.
- The SQLite gateway log keeps metadata only, never text.
- Set a retention period, for example 180 days for raw model output, and document it.

**0.5 Separate product Ask from the experiment** (Streams B and C)
- Create `qwiklog/reporting/` (metric registry, SQL builder and validator, answer renderer, period parser) and `qwiklog/ask/` (product questions).
- `qwiklog/research/` keeps only the experiment arms and a **frozen copy** of anything they need, so product changes cannot alter research results.
- `/api/ask` stops accepting `arm`. The experiment runs only from the pilot command or an owner-only, configuration-gated route.
- Exit: the pilot output is identical before and after the move, and all tests pass.

**0.6 Gateway hardening** (Stream B)
- Per-shop daily token allowance and per-actor request rate limit, alongside the per-model ceilings.
- A separate research budget, so an experiment run cannot use up product quota.
- Add `GET /api/ready`, which checks the database, the gateway store and the continuation key. `/api/health` stays liveness only.
- A refused call returns a clear error.

**0.7 Groq onboarding and measurement** (Stream B)
- The key goes in `.env` only, never in a commit, log or test.
- Done on 30 November 2026: the four models in use are listed on the account; the limits match `gateway.py` (text models 30 requests and 8,000 tokens a minute, 1,000 requests and 200,000 tokens a day; speech 20 and 2,000 requests, 7,200 and 28,800 audio seconds an hour and a day); strict `json_schema` works for the entry and question schemas.
- Still to check: whether usage is counted per model, the data-use terms and Data Controls page, and whether the account has separate input and output token limits (hover over tokens per minute on the Limits page).
- Run about 30 real sentences through entry and questions. Record actual tokens against the byte-based reservation, latency, truncations and schema failures. First readings: an entry reserved about 5,830 and used 690 on Qwen (1,270 on `gpt-oss-20b`); a question reserved about 2,970 and used 265 (515).
- Calibrate the reservation (actual tokens with a safety margin), so eight entries in a minute are accepted and entries up to the API's 4,000-character limit are accepted. Longer Urdu-script entries need their own measurement.
- **Model (provisional, ADR 001):** `qwen/qwen3.8-27b`, chosen after comparing it with `gpt-oss-20b`, `gpt-oss-120b` and `allam-2-7b`. It uses about 690 tokens an entry and 265 a question, so roughly 290 entries a day on one account. It is a Groq preview model that may be withdrawn. Make it the code default, and re-test the choice on the Track E validation set.
- Keep evaluation runs off the product's allowance.
- Complete `docs/Phase 0 Docs/001-groq-free-tier-measurements.md`, which is provisional. Its numbers set how many model calls per turn are affordable, which decides part of Phase 3.

**0.8 Shop provisioning without demo data** (Stream A)
- Split `manage.py seed` into `create-shop` (a shop and an owner credential, with no products, parties or opening cash) and `seed-demo` (the current fixture).
- This lasts until Phase 2 adds self-service accounts.

**0.9 Fix the live Groq path** (Stream B)
- "udhaar", "ادھار" and "on credit" mean zero cash paid. Strengthen the prompt, and add a Python check that flags a draft whose words state credit but whose payment is blank.
- A sale with no stated price shows the catalogue price, marked as coming from the catalogue.
- The prompt takes the shopkeeper's point of view. "Aslam ne 3 packet chai liye" is a sale, although all three tested models read it as a purchase.
- A quantity returned as a number word ("دس", "do", "آدھا") is converted, not rejected.
- For a cash sale with no amount, Python fills in the total. The model never calculates it.
- Questions: "abhi", "aaj" and "now" in the words must not be lost when the model returns no period. Code reads the period from the original question and asks only when the two truly conflict.
- Add each failing sentence and its recorded reply as a regression test, and to the Track E development set.

**0.10 Retire offline mode** (Stream B)
- Replace offline-mode tests with recorded or stubbed model replies. Remove `capture/offline.py`, the product's rule-based question interpreter, and the capture and question mode settings.
- The research harness keeps its own frozen copy of the rules (0.5) until R0 removes its dependence on them.
- A missing or unusable key makes entry and questions fail with a clear error. Remove error messages that suggest manual entry.
- Update the README, `.env.example` and the fallback register (section 3).

### Exit checks

- [x] CI is green on a pull request: tests, build, pilot, lint and dependency scan.
- [x] The partial-entry sentences above keep every recognised field, with recorded replies.
- [x] Live and in tests: the udhaar sale records zero cash paid, and "Aslam se abhi kitne paise lene hain?" answers without asking for the period.
- [x] No product code path uses the offline rule parser, and tests pass with outbound access to Groq blocked.
- [x] With the key removed, entry and questions fail with a clear error and nothing substitutes for the model.
- [x] The lost-approval smoke test passes, with one event.
- [x] Every entry and question, including failures, can be reconstructed from PostgreSQL: words, mode, model, prompt hash, raw output, result and evidence.
- [x] A viewer cannot spend model quota or run the experiment. A shop over its allowance gets a clear refusal.
- [x] The pilot output is unchanged after the package split.
- [x] ADR 001 is final, and eight entries in one minute are accepted.

---

## 8. Phase 1: Ledger completion

**Goal.** Every bookkeeping operation in `refinement/bookkeeping.md` posts correctly and reconciles, and a wrong entry can be corrected with history kept. This comes before the language work: wrong entries are permanent today, a real shop cannot open with the stock it already holds, and the language layer needs settled transaction types to extract.

**Entry conditions.** Phase 0 merged. Read `refinement/bookkeeping.md` in full.

### Design decisions to settle first (ADR 002)

- **Accounts.** Extend the journal account list:
  - tenders: `cash`, `bank`, `wallet`;
  - `opening_equity`, `sales_returns`, `operating_expense` (with a category), `shrinkage`, `count_gain`, `damage`, `purchase_return_variance`;
  - plus the existing `inventory`, `receivable`, `payable`, `sales` and `cogs`.
- **Event kinds.** Add `opening`, `expense`, `sales_return`, `purchase_return`, `stock_count` and `reversal`. A correction is a `reversal` event plus an ordinary replacement event, committed together.
- **Links.** Add `original_event_id`, `original_line_no` and `reason` on events and lines.
- **Opening cash.** Move `shops.opening_cash_paisa` into an `opening` event for new shops, and migrate existing shops without changing their balances.
- **Posting structure.** Refactor `ledger/posting.py` into one handler per event kind behind a common interface (validate, build lines, journal and allocations, then insert), plus one deferred database validator per kind. This stops `confirm()` from growing one branch per kind.
- **Tender availability.** Generalise the cash-availability trigger to every tender. No tender may go negative.
- **Business date.** Posting stays on the current business day. A late discovery is posted today with a `reference_date` and reason, as the spec says. Backdating is out of scope.

### Tasks

1. **Schema (migration 009):** accounts, kinds, links and per-kind validators. Review reporting views and reader grants. Constraint tests for every kind, including attempts to unbalance through raw inserts.
2. **Opening balances:** counted stock at confirmed total cost, each tender balance, and opening customer and supplier documents, offset to opening equity. Product stock without a cost needs review before posting.
3. **Tenders and split payment:** the sale or purchase draft carries `payments: [{tender, amount_paisa}]`. The payments must sum to the amount paid, and the rest is due from a named party. Receipts and supplier payments get a tender too.
4. **Expenses:** paid operating expenses with a category and tender. Unpaid expenses stay out of scope (the spec defers them).
5. **Sales returns:** linked to the original line. Returnable quantity and value are limited to what is still returnable, with cumulative rounding so several partial returns recover exactly the original totals. Credit the open invoice first, then refund through a confirmed tender. Resalable stock goes back at the original issued cost. Damaged stock is restored and written off in the same event.
6. **Supplier returns:** remove on-hand units at moving-average cost, apply the supplier credit to the open bill first, then take the rest by tender. Any difference goes to purchase-return variance.
7. **Stock counts:** counted quantity, expected quantity, reason and owner approval. A shortage goes to shrinkage at moving-average cost. A surplus goes to count gain at a confirmed value.
8. **Corrections:** preview a linked inverse of the original (amounts, lines, allocations and stock movements) plus an optional replacement, committed together under the shop lock. Refuse a second reversal of the same event. If later entries depend on it (later movements of the same product, later allocations or returns), require manual review and show the dependent entries.
9. **Reports:** profit and loss for a date range (net sales, sales returns, cost of goods sold, gross profit, expenses, shrinkage, damage, count gains, operating profit), dated party statements with a cutoff, a tender book, stock valuation, and a trial balance. Every line drills down to events.
10. **Pagination:** recent events and statements are paged instead of stopping at 20.
11. **Web:** drafts and review cards for each new kind, show "will change stock by", a corrections flow from any receipt, and report pages. Split `ShopTools.tsx` into one component per view.

### Acceptance

- **Sugar fixture** (`refinement/bookkeeping.md`), run through the HTTP API on a fresh shop: PKR 1,010 cash, 15 packets worth 1,650, customer due 50, supplier due 700, net sales 600, cost of goods sold 440, gross profit 160, operating profit 10. Opening equity of 2,000 plus profit of 10 balances.
- **Refund branch:** cash 910, 16 units worth 1,760, customer due 0. A duplicate submission returns the same receipt. Returning four more packets is refused with totals unchanged.
- **Correction branch:** cash 1,020, operating profit 20, with the original, the reversal and the replacement all visible. Replaying the confirmation changes nothing.
- **Milk return fixture.** Start with PKR 1,000 cash and no stock. Buy 10 bottles of milk at 100 from Noor on credit. Sell 2 at 150 to Aslam on credit. Receive 100 from Aslam. Pay Noor 400. Credit Aslam for one returned bottle. Record a 20 expense, paid in cash. Expect 9 bottles worth 900, cash 680, receivable 50, payable 600, net sales 150, cost of goods sold 100, gross profit 50, operating profit 30.
- **Invariant test:** randomised sequences of valid and invalid operations must always leave a zero trial balance, no negative stock or tender, journal inventory equal to stock value, and party totals equal to open documents. Every refused operation leaves no effect.

### Out of scope

Pack conversions (Phase 2), unpaid expenses, advances and store credit, taxes, expiry lots, multiple locations and currencies.

---

## 9. Phase 2: Accounts, catalogue and vocabulary

**Goal.** A shopkeeper can register, set up and maintain a shop alone, and the shop's own words are stored with history.

**Entry conditions.** Phase 0 merged. Phase 1's schema migration applied, because pack conversions touch ledger lines.

### Tasks

**2.1 Accounts and sessions** (ADR 003)
- Users with email or phone and a password (Argon2 hashing), sign-in with a server-side session in an HttpOnly cookie, sign-out, and expiry.
- Shop creation, and membership with owner and viewer roles. An owner can invite and remove viewers.
- Bearer tokens remain only for API clients and Telegram linking, can be rotated and revoked, and are stored hashed as today.
- Row-level security now keys on the session's actor and shop. Keep the token-digest binding for bearer clients.
- Rate-limit sign-in attempts. Add CSRF protection for cookie requests.
- Read-only endpoints use the reader database role. Today the summary, statement and receipt endpoints use the writer role in a read-only transaction.
- Remove the "enter your shop token" screen.

**2.2 Catalogue maintenance**
- Edit product name, sale price and aliases. A unit change is allowed only before the product has any movements.
- Retire and reactivate products and parties. Retired records disappear from pickers but stay on history.
- Warn about duplicates at creation (exact and fuzzy name matches within the same role).
- Merging duplicate parties: decide in the phase plan whether to support it with history kept, or only retire one and redirect.
- The writer role gets narrow `UPDATE` grants (specific columns, owner only), and changes are versioned in a history table.

**2.3 Shop vocabulary (aliases)**
- An `aliases` table: entity type and ID, original phrase, normalised key, source (catalogue, user confirmation or import), state (active or retired), revision, confirmer and timestamps.
- A "remember this name in my shop" action after a pick. Never learn an alias automatically or by frequency.
- Collisions between entities of the same role are stored and disable automatic selection. The same word for different roles (customer Malik and supplier Malik) is told apart by the field being filled.
- Correcting an alias retires the old revision. Posted lines keep their original IDs. The app lists affected receipts and points to the correction flow.
- **A vocabulary snapshot ID:** entry and questions resolve against the same versioned snapshot, so research can freeze one.
- **One shared lookup** in `qwiklog/vocabulary/`, replacing both `capture/vocab.py` matching and `intent._rank` (changed 1 December 2026 under the rule in section 3). `search_products(shop, terms)` and `search_parties(shop, role, terms)` take search words written by the model (for example `milk`, `doodh`, `dudh`, `دودھ`), search names and active aliases (PostgreSQL `pg_trgm`), and return a short list of about 5 to 8 records with pack size and unit in the label. The lookup never chooses: the model picks from the list or asks, and code accepts only an offered ID. Aliases are stored in every script the shop uses. Measure the short list's recall on Track E (research report, experiment 4).

**2.4 Pack conversions**
- Per-product, versioned conversions (for example 1 carton = 12 bottles, 1 pao = 250 g).
- Each posted line stores the entered quantity and unit, the conversion used, and the base quantity. Changing a conversion never rewrites history.
- Unknown packs block the draft with a question such as "Is carton mein kitni bottles thin?"

**2.5 Drafts**
- List open drafts, resume one from the server, and discard one (new status `discarded`, revisions kept).
- Drafts older than a set age are flagged as stale, not deleted.

### Acceptance

- A new user registers, creates a shop, adds products and parties, enters opening balances and posts a sale, all from the browser with no seed. A second user is invited as viewer and cannot post or spend quota.
- Editing a product's name or price leaves past receipts showing what was posted. A retired product cannot be sold but appears in old reports.
- The `refinement/language.md` alias cases: "laal patti" for two teas forces a choice, a remembered alias resolves next time, and a retired alias stops resolving while old receipts keep their product. A change in one shop never affects another.
- "2 petiyan" with 12 bottles per case posts 24 bottles, and changing the conversion afterwards leaves that line unchanged.
- An abandoned draft can be found, resumed and posted, or discarded.

---

## 10. Phase 3: Language entry

**Goal.** Typed entries in all four language forms become correct drafts for every transaction kind, with clarification that keeps everything already understood.

**Entry conditions for the remaining work.** PR 17 merged, Phase 1 merged (the other transaction kinds need its schema), and the Track E development set for entry exists. Tasks 3.1 to 3.3 need only PR 17.

### Done: the entry graph (built 1 to 2 December 2026, awaiting the owner's review)

[Plan](docs/implementation/phases/entry-graph-and-fix-pass.md), [ADR 004 part 1](docs/decisions/004-entry-graph.md). It replaced the 3.0 research recommendation in one respect: the review step sees the draft, which the research had rejected as a "model judge". The 15-sentence comparison kept it: it fixed two values the first reading got wrong, and led the guard to blank one entry kind that was right (safe, but a loss).

- A LangGraph pipeline for sale and purchase entries: **read** (model), **lookup** (code), **numbers** (model, only for spelled numbers), **review** (model, a different prompt, always runs), **guard** (code), then the draft card.
- Task 2.3's lookup (`qwiklog/vocabulary/`) was brought forward as migration 008, and step records are migration 007.
- Nothing spoken in words is filled in; the card offers the values, and offers records when more than one could be meant.
- The 3.0 architecture research is finished ([report](docs/research/entry-pipeline-report.md), [notes](docs/research/entry-pipeline-notes/), [number-word experiment](docs/research/number-words-experiment.md)). Experiment 1 showed that the model misreads most Roman Urdu number words above 20 and a second reading often repeats the mistake, so spoken amounts are offered and never filled.
- Rejected, with reasons in the report: a separate translate-first call, model-written SQL, a tool-calling agent loop, the whole catalogue in the prompt, voting across samples.

### What the build showed (measured 2 December 2026, 15 sentences)

- **Cost:** about 2,500 tokens and 2.4 calls an entry, about 80 entries a day on one account. This was estimated at 1,250 tokens.
- **Entries of more than 4 items are refused** on Qwen, because the review's reply must fit Groq's output limit of 1,000 tokens a minute.
- **Urdu-script fuzzy matching** works only on a UTF-8 database. The local cluster is C locale, so tests and the smoke test there match Urdu script exactly only.
- **Clarification is thin.** When the lookup offers records, the card shows them. When it offers nothing, the owner gets the whole catalogue in a list and a link to the catalogue page. There is no question to answer in words.

### Tasks for the rest of Phase 3

Order matters: 3.1 and 3.2 come first, because they change the shape of the graph that the other kinds build on.

1. **3.1 Long entries.** Make an entry of any reasonable length work, or refuse it with a message the owner can act on and a measured limit. Candidates, to be measured on the development set before choosing: review a long entry in chunks of up to 4 items, one call each (a chunk's own reply fits the limit, but chunks add calls and tokens); run the review on a backup model whose output limit is higher (measure its accuracy first); or ask the owner to split. The decision goes in ADR 004 part 2. Acceptance: an 8-item entry is read correctly, or is refused clearly by a documented rule.
2. **3.2 Cost per entry.** The owner decides (section 18) between keeping the review on every entry and running it only when a code check asks for it (a spelled number, an inexact or offered record, a figure the reading did not use). Whichever is chosen, measure the tokens per entry and the wrong-values-without-warning count on the development set and record both in ADR 004 part 2. Shorter prompts and a smaller review reply are the cheaper options to try first.
3. **3.3 Clarification with the catalogue.** When a word matches nothing, or the right record is unclear, the owner is asked in words and answers in words, and the answer resolves that one field without losing the rest.
   - *Shape:* code builds the question and the options from the lookup (the shop's products or parties, nearest first), for example "What do you mean by 'chai'? Red Tea 95 g, Red Tea 190 g, Kashmiri Tea, or a new item." The options are the shop's own records, taken from the session's shop, never from the model. A "new item" option opens the add-product form with the name filled in and, once saved, fills the line.
   - *Typed reply:* a short reply ("Kashmiri wali") goes to one model call that sees only the options and the reply and returns an offered ID, "new" or "ask". This is the same pattern as Ask's clarification reply. No code interprets the reply.
   - *Models do not call tools.* The owner's wish that the agent "knows the catalogue" is met by the lookup the graph already runs and by these options (decision of 1 December, section 17). A model that chooses its own lookups stays rejected: Groq cannot combine strict output with tool calls, and it costs more calls.
   - *Acceptance:* "1 chai udhaar di" in a shop with three teas, a shop with none, and a shop with one gives the right question each time, and every other field is kept.
4. **Transaction kinds.** Extract every kind from Phase 1, each with its own typed schema and validator: sale, purchase, customer receipt, supplier payment, expense, sales return, supplier return. Recognise the kind first, then extract with that kind's schema, so each request stays small.
5. **Settlement details:** split tenders, credit, discount scope (whole bill or per item, asking when unclear), the stated price basis (each, per weight or line total), and a stated bill total that differs from the computed total blocks approval.
6. **Payments by voice or text:** "Aslam ne 500 diye" becomes a receipt preview with allocations. "Ali ke khate mein paanch sau" asks whether it is a payment or a credit sale.
7. **Confirmation card:** show the business date, stock change, payments and amount due, and highlight any field the model filled that the user has not checked. (The offered records and spoken numbers are in PR 18.)
8. **Injection cases** in tests: instructions inside an entry and inside a product or customer name. Catalogue text sent to the model is length-capped and treated as data, and only offered IDs are accepted back. (The smoke catalogue holds one such product name, but no smoke sentence tests it. These cases are still to be written.)
9. **Prompt and schema registry:** prompts live in versioned files with a hash, and the release manifest records them.
10. **Remove the word lists in code** (`capture/words.py`, `capture/vocab.py`, the question qualifiers) once this pipeline matches or beats them on the evaluation sets (section 3).

### Acceptance

- Every `refinement/language.md` acceptance fixture behaves as specified with the live model.
- The Phase 0 sentences (acceptance purchase, udhaar sale, quantity without a unit) still behave as specified.
- On the Track E **validation** set, then once on the frozen **test** set (typed): at least 14 of 16 complete inputs give the exact draft before editing, all 8 ambiguous inputs are held for clarification, and no wrong quantity, amount, party or payment direction is shown without a warning. These are the spec's targets. If one is missed, publish the scores, fix on development cases and label any rerun.
- No unconfirmed or duplicate postings in the approval, cancellation, stale-card and retry checks.
- Measured calls, tokens and latency per successful draft are recorded against ADR 001's budget.

---

## 11. Phase 4: Ask and reports

**Goal.** The shopkeeper can ask everything the refined proposal promises and gets a correct figure with its records, or a clear clarification or refusal.

**Entry conditions.** Phases 1 and 2.3 merged, and ADR 004 approved.

### Tasks

1. **Metric registry v2** in `qwiklog/reporting/`: stock (quantity and value), quantity sold, net sales, sales returns, purchases, expenses by category, gross and operating profit, customer receivable, supplier payable, tender balances, and stock count differences. Each metric records its source, grain, date basis, unit and allowed groupings. The research copy stays frozen (0.5).
2. **Question shapes:** a single measure for a period or cutoff, grouped totals (top items, by customer, by expense category), period comparisons (this week against last week, with direction and difference), and multi-part questions answered per part, with unsupported parts named.
3. **Interpretation** per ADR 004: the model produces a typed plan, and code builds and validates the SQL. Supplier and customer roles are told apart ("mujhe Noor ko kitne dene hain" against "Aslam se kitne lene hain").
4. **Clarification** for measure, entity, period and role, keeping earlier constraints. Allow at most three turns, as today.
5. **Answers** show the interpretation in the shopkeeper's terms (who, what measure, which dates) next to the figure. Evidence is paged instead of capped at 8. Profit answers state that they depend on the costs and expenses entered.
6. **Reports in the dashboard:** sales, stock, credit (customers and suppliers), expenses and profit, each with drill-down to events. These share the registry with Ask, so the two can never disagree.
7. **Questions by voice** through the same transcription path once Phase 5 lands.

### Acceptance

- On the Track E question set (development, then validation, then the frozen test): correct figures, entities, units and periods, the right clarification on ambiguous questions, and refusal of unsupported ones. Report silently wrong answers separately.
- Every figure in Ask equals the same figure in the dashboard report for the same period.
- "Aslam se abhi kitne paise lene hain?" and "doodh kitna bacha hai?" answer directly, without a needless clarification.
- The sugar and milk fixtures answer correctly: "is mahine ka munafa", "Noor ko kitne dene hain", "pichlay hafte kitni cheeni biki" and "is hafte aur pichlay hafte ki sale ka farq".

---

## 12. Phase 5: Voice

**Goal.** Spoken entries and questions reach the same drafts and answers as typed ones, and transcription errors are measured, not guessed.

**Entry conditions.** Phase 3 merged. FFmpeg installed (`sudo apt install ffmpeg`), and the speakers' consent recorded.

### Tasks

1. Install FFmpeg locally and in the packaged image. Check WebM, Ogg and MP4 from Chrome, Firefox and a phone browser. Speech has never run against Groq, so start with a few real clips and check which script the transcript comes back in (Roman, Urdu or another) and whether a language setting is needed.
2. **Transcription vocabulary hints:** test passing shop names and product aliases as Whisper's `prompt` (it is sent to Groq, so it is shop data). Adopt it only if the evaluation shows fewer name errors.
3. **Review step:** show the transcript, offer re-recording or typing, and highlight numbers and names. Keep `original_transcript` separate from the edited text.
4. **Recording protocol** (`refinement/language.md`): fictional shop details, three consenting speakers, and one speaker reserved for testing before any tuning. Record quiet and mildly noisy clips. Store audio in `.local/` or an encrypted archive, never in Git, and keep the human reference transcript with each clip.
5. **Evaluation:** run every clip from both the recognised and the reference transcript to separate transcription errors from interpretation errors. Report errors in quantities, amounts, names and payment direction, how often they reach the card unflagged, and latency.
6. **Audio quota** is tracked per shop, as in 0.6.

### Acceptance

- The `refinement/language.md` voice targets are measured on the reserved speaker's held-out clips, with scores reported even if missed.
- Zero voice entries post without the transcript being shown for review.

---

## 13. Phase 6: Telegram, packaging and release

**Goal.** A linked Telegram account uses the same shop, drafts and approval as the web, and the whole system runs from one Compose file with a rehearsed restore.

**Entry conditions.** Phases 3 and 4 merged. Phase 5 merged for voice notes.

### Telegram tasks (Stream B)

1. A bot using long polling, so no public endpoint or paid hosting is needed. Check the Bot API terms.
2. **Linking:** a single-use, short-lived code generated in the signed-in web session, sent to the bot. It binds the Telegram user to one actor and shop. Unlinking and revocation are available in the web app.
3. **Messages:** text and voice notes create drafts through the same services. The draft card is shown with inline buttons. Approval is bound to the account, shop, draft and revision. A stale or forwarded button is refused.
4. **Delivery:** deduplicate on `update_id` and the callback ID. A duplicate tap returns the original receipt. A bot outage leaves the web app unaffected.
5. Ask through Telegram, with answers linking to receipts in the web app.
6. Audit records include the channel.

### Packaging and release tasks (Stream A)

1. Dockerfiles for the API and web: non-root, pinned, with `.dockerignore`. Secrets are injected at run time, and each container gets only the variables it needs. The database never sees the model key.
2. A Compose stack with the database, API, web and bot, readiness checks, an HTTPS reverse proxy configuration for a single host, and local-only ports by default.
3. **Backups:** scheduled `pg_dump` plus the `.local/` state (quota store, continuation key), with a written and **rehearsed** restore onto a clean machine.
4. **Release manifest:** commit, migration version, model IDs, prompt and schema hashes, evaluation set versions and their scores.
5. **Security review:** tenant isolation, role checks, the OWASP LLM items from the lecture notes, secret handling, and dependency scan results.
6. **Optional:** a free-tier public demo host, only if its terms, limits and sleep behaviour suit a demo. Otherwise demo from a team machine. This stops before any paid infrastructure.

### Acceptance

- The web and Telegram flows complete the same scenario against one shop. A duplicated callback posts once, and revocation stops the bot from acting.
- A clean machine goes from `git clone` to a running stack with `docker compose up` and the README alone.
- A restore from the latest backup reproduces the same report figures.

---

## 14. Research track (R0 to R3) and the paper

**Current question** (refined proposal): does giving a text-to-SQL model explicit paths linking shop words, business measures and ledger records beat giving it the matching values alone, mainly on Roman Urdu? Arms: plain, value-aware and graph-guided. The owner has agreed that R0 may change the question.

### R0: Harness repair and headroom check (alongside Phase 1)

**Problems to fix** (found by running the harness with a stubbed model):
- The offline rule parser decides what the model may answer. A correct model reply on wording the rules do not know is forced to "unsupported".
- Only the graph arm receives the rules' chosen measure and source view.
- The SQL grammar forbids joins, so paths have nothing to guide.
- Equivalent SQL is rejected, although `refinement/evaluation.md` says to accept it.
- A live run has no pacing, and quota refusals count as failures.
- The arms use JSON mode rather than strict schema mode.

**Tasks**
1. Score each model output against gold fixtures, offline. The rule parser no longer decides success. The shared guard keeps only safety: the query parses, is read-only, uses allowed relations and is bound to the tenant.
2. Equal information for every arm: either no arm gets a measure hint, or all do.
3. Pacing with retry after the stated wait. Quota refusals are logged as "not attempted", not as wrong.
4. **Headroom check on development data:** run plain and value-aware with a live model. Classify every error as language understanding, entity linking, measure, date, join or grain, or SQL form. Add an **oracle-path arm** that receives the correct path by hand.
5. **Write the stopping rule down before looking at results.** If value-aware errors are rarely join or grain errors, or the oracle path gives no clear gain, a graph cannot show a benefit.
6. **Decide with the supervisor** and record it in ADR 005:
   - **Option A (keep the graph question):** query the base ledger tables (events, lines, journal, allocations) with questions that need two or more steps, where a join or grain choice can really go wrong. Examples: "Aslam ki aakhri payment kis bill par lagi?" and "Jin gahakon ne is hafte cheeni li un mein se kis ka udhaar baqi hai?". This needs a wider SQL guard, reviewed reader grants and new gold data.
   - **Option C (what helps Roman Urdu):** plain against value-aware, plus normalisation, transliteration and alias ablations. The graph becomes exploratory or is dropped. This is cheapest and closest to the product's real failures.
   - The owner's stated preference: switch to option C if the check shows no room for a graph.

### R1: Benchmark construction (after Phase 4, because the final questions use expenses, supplier dues and comparisons)

- Splits: the existing 12 development families, a **validation** split for tuning thresholds (missing from today's plan), and 48 fresh held-out families (32 fully answerable, 8 ambiguous, 4 partial, 4 unsupported), each in four language forms.
- Gold data per family: intent specification, gold SQL, figures derived independently from the events, and at least one discriminating fixture where a wrong query gives a different answer.
- Roles: author, independent bilingual reviewer and adjudicator (section 4). Log the minutes spent.
- Freeze the code, vocabulary snapshot, metric registry, clock and prompts. Tag the commit.
- Declare the fallback (24 families) and the ablations **before** opening the test set.

### R2: Frozen run and analysis

- **Quota planning.** Research prompts have not been measured. Measure them in R0: the run takes about 576 × tokens per generation ÷ 200,000 days. At 1,000 to 1,500 tokens that is 3 to 5 days. Plan a paced multi-day run on a model the product is not using, if Groq counts usage per model. Otherwise use the 24-family fallback. Do not freeze the study on a preview model.
- Repeat a small subset to measure run-to-run variation, since temperature 0 does not guarantee identical output.
- Metrics:
  - primary: paired complete-and-correct rate on the answerable Roman Urdu intents;
  - stage metrics: candidate recall and MRR, correct path offered, semantically correct SQL;
  - silently wrong answers, coverage, appropriate clarification, and PKR error size;
  - latency and tokens.
- Statistics: an exact McNemar test with discordant counts reported, and a family-clustered bootstrap interval. State plainly when results are inconclusive. With 32 intents, p < 0.05 needs at least 6 discordant pairs, all in one direction.

### R3: The paper

- Agree the target venue and format with the supervisor early, in R0, because it sets length and style.
- **Structure:** problem and setting (kiryana bookkeeping, Roman Urdu), system (the trust boundary design, briefly), method, benchmark construction and validation, results, error analysis with bookkeeping consequences, threats to validity (synthetic shop, small sample, one model, team-authored questions) and limitations.
- **Related work:** CHESS, SchemaGraphSQL and DCG-SQL (already cited), plus a fresh literature search on Roman Urdu and code-mixed NLP, low-resource text-to-SQL and value linking. The lectures do not cover these.
- The product's entry evaluation (Phases 3 and 5) can appear as a secondary system evaluation.
- Release the benchmark, fixtures, run logs and the script that regenerates every table.

---

## 15. Track E: Evaluation data (runs from Phase 0 onwards)

Prompt, model and architecture choices cannot be made without data. This track starts in Phase 0 and grows with each phase.

**Layout:** `evals/entry/`, `evals/ask/` and `evals/voice/` (audio stays out of Git). The research benchmark stays in `research/`.

**Each case records:** the input in one of four forms (English, Roman Urdu, Urdu script, code-mixed), the catalogue snapshot ID, the expected draft or expected clarification (or the expected answer specification), and tags (transaction kind, multi-item, discount, payment, unit or pack, spelled numbers, ambiguity, injection).

**Splits:** development (free to tune on), validation (for choosing between options) and test (frozen, run once per phase that claims a result). The `refinement/language.md` acceptance fixtures and every sentence quoted in prompts are development data.

**Sources:** the team writes sentences in the way shopkeepers talk. Each sentence is reviewed by a second person for natural wording and correct expected output. **Start collecting real shopkeeper sentences now** (with consent, names changed): every published system in the research report tested on real user wording, and Phase 3's choice depends on it. Include several spellings per item (dudh, doodh, دودھ), number words from 1 to 99, sau and hazaar compounds, sawa, dedh, dhai and paune, prices per unit and as a total, sentences with no price, two-item sentences, non-transactions ("aaj kuch nahi bika") and a product named like an instruction. Score whole entries as well as fields.

**Scorer:** `python -m evals.run --suite entry --split validation`, run by hand against Groq. It reports:
- schema validity;
- correctness per field;
- exact draft match;
- whether a clarification was needed and asked;
- **wrong values shown without a warning**, the main harm measure;
- tokens, calls, latency and quota refusals.

Results are saved with the release manifest. CI scores recorded replies only. A full pass over 140 entry cases costs roughly 100,000 tokens on the chosen model, half a day's allowance, so pace runs, save every reply and re-score from the saved replies.

**Product signal:** a report of how often each field is corrected between a draft's first revision and the posted revision, by model and prompt version.

**Sizes to reach** (adjust after measuring authoring time): entry 60 development, 40 validation and 40 test cases; questions 60, 40 and 40; voice 12 development and 24 held-out clips.

---

## 16. Target repository layout

```
services/api/qwiklog/
  main.py, api_models.py, errors.py
  platform/      db sessions, accounts, shops, catalogue, provisioning
  vocabulary/    shared normaliser and resolver, aliases, snapshots
  capture/       entry interpretation (per ADR 004), transcription
  ledger/        drafts, posting/ (one handler per event kind), settlements, reports
  reporting/     metric registry, SQL builder and validator, answer renderer
  ask/           product question workflow and continuations
  ai/            gateway, audio gateway, prompt and schema registry, audit
  channels/      telegram/
  research/      frozen experiment arms only
apps/web/        dashboard (one component per view)
db/migrations/   001 onwards, append-only
evals/           entry/, ask/, voice/ cases and the scorer
research/        benchmark, fixtures, pilot and study runner, results
docs/Phase 0 Docs/  Phase 0 log, decisions, ADR 001 and completion report
docs/decisions/  ADRs from Phase 1 on
docs/research/   design research reports and their source notes
docs/implementation/phases/  one log per phase
ops/             Makefile, compose, Dockerfiles, backup scripts
```

Moves happen in the phase that needs them (`reporting/` and `ask/` in 0.5, `vocabulary/` in 2.3, `ai/` in 0.4 or 0.6), each in its own commit with no behaviour change.

## 17. Decisions already made

| Date | Decision |
| --- | --- |
| 30 Nov 2026 | Build a complete product that stops short of paid infrastructure, plus a research paper. Three people |
| 30 Nov 2026 | Ledger before language. Phase order as in section 6 |
| 30 Nov 2026 | Agent architecture is not fixed. A dedicated research session proposes it (3.0), and the owner approves it |
| 30 Nov 2026 | Research may switch from the graph question to "what helps Roman Urdu" if R0 shows no room for a graph |
| 30 Nov 2026 | Groq free tier for development. Sending shop sentences to Groq is acceptable before production |
| 30 Nov 2026 | Commits use the `i230657@isb.nu.edu.pk` account and carry a single author |
| 30 Nov 2026 | Scope: everything in the `refinement/` specifications, including split payments, packs and Telegram |
| 30 Nov 2026 | No offline interpretation mode and no manual-entry substitute. The product is not expected to work without its models. Fallbacks only where they make sense, and always listed (section 3) |
| 30 Nov 2026 | Interpretation model: `qwen/qwen3.8-27b`, provisional (ADR 001) |
| 30 Nov 2026 | Only the shop owner uses the model: a khata is the owner's book. Whether the viewer role stays is decided in Phase 2 |
| 30 Nov 2026 | The owner builds all of Phase 0. Streams are assigned afterwards |
| 1 Dec 2026 | No code interprets the user's language: model steps read words, match records and understand numbers. Code validates, looks up and computes (section 3) |
| 1 Dec 2026 | Not "translate to English, then text-to-SQL" as separate steps: the model writes an English gloss and search words in its reading, and fixed lookups run them (research report). Final architecture in ADR 004 |
| 1 Dec 2026 | LangGraph runs the entry pipeline, with a step where a second prompt reviews the draft. This work comes before Phase 1 |
| 1 Dec 2026 | The second Groq account (`GROQ_API_KEY_2`, Free plan) is for development and evaluation, with its own gateway store file |
| 1 Dec 2026 | No MCP server, and the model does not call tools: graph edges call Python functions, the model writes search words, and the shop comes from the session |
| 1 Dec 2026 | Choosing records and reviewing amounts are one model call, which always runs. Every node goes through the gateway. No LangGraph save-points in the database |
| 1 Dec 2026 | Spelled quantities, as well as amounts, go to the number reader. Spoken amounts are offered, never filled |
| 2 Dec 2026 | Owner: the agent should know the shop's catalogue and, when a word like "chai" matches nothing clearly, ask what is meant and offer the shop's own records or a new item. Built as code-made questions and options plus one model call for a typed reply (Phase 3, task 3.3). The model still does not call tools |
| 2 Dec 2026 | Owner: entries of more than 4 items being refused is a problem to solve, not accept (Phase 3, task 3.1). The whole phased plan is rebuilt from what Phase 0 and the entry graph achieved |
| 1 Dec 2026 | The fix pass merges after CI. The graph and the draft card stay open for the owner's review. The comparison includes today's single call as a baseline |

## 18. Open items

- **The graph's cost (owner to decide, 2 December 2026).** About 2,500 tokens an entry means about 80 entries a day on one account. Either keep the review on every entry (safest, today's behaviour), or run it only when a code check asks for it, which roughly halves the tokens and the calls on plain entries but gives up the second look on them. Decided with the measurements of task 3.2.
- **The 4-item limit** (task 3.1): open until a way is chosen and measured.
- **Whether PRs 17 and 18 merge:** the owner's review. Phase 1 waits for 17.
- **Groq terms of use:** not reviewed. Read them before real shop data. Teammates need their own keys.
- **Research venue and the supervisor's agreement** to any change of question: settle during R0.
- **Spoken amounts (defect found and fixed, 1 December 2026):** a price said in words could reach the card wrong with no warning. Such amounts are now offered, not filled ([results](docs/research/number-words-experiment.md)). History: [Phase 0 pipeline issues](docs/Phase%200%20Docs/Phase_0_Pipeline_Issues.md). The entry graph (PR 17) closes most of it: quantities in words are filled only when two readings agree, and "5 sau" is offered. It still relies on the models flagging that a number was said in words.
- **Backup model reply limits** (fix pass F3): set per model. A live `gpt-oss-20b` call worked on 2 December 2026 (one entry returned HTTP 400 once and passed on retry; the cause was not captured), but its accuracy on the graph is unmeasured. The second account has the same Qwen limits as the first.
- **Party merging** (2.2): support it, or retire one record and redirect.
- **A free demo host** (6): decide only if one fits the terms.

## 19. Phase log

| Phase | Started | Finished | Log | Notes |
| --- | --- | --- | --- | --- |
| 0 | 30 Nov 2026 | 1 Dec 2026 | [phase-0.md](docs/Phase%200%20Docs/phase-0.md) | All tasks and exit checks done. [Completion report](docs/Phase%200%20Docs/Phase_0_Completion_Report.md). [Handoff](docs/Phase%200%20Docs/Phase_0_Handoff.md). Review the [decisions taken](docs/Phase%200%20Docs/phase-0-decisions.md). Open: Track E review and splits. After close, 1 Dec 2026: fix pass F1 to F3 ([plan](docs/implementation/phases/entry-graph-and-fix-pass.md)): digit check, reply limits per model, section 1 rewritten. All merged. F3's live check ran on 2 Dec 2026 (it found and fixed a bug that sent the wrong API key) |
| R0 | | | | |
| 1 | | | | |
| 2 | | | | |
| 3 | | | | Early work, 1 Dec 2026: [research](docs/research/entry-pipeline-report.md), the [number-word experiment](docs/research/number-words-experiment.md) and a number-reader step for spoken amounts, built early at the owner's request, before this phase's entry conditions and ADR 004 ([history](docs/Phase%200%20Docs/Phase_0_Pipeline_Issues.md)). The [entry graph](docs/implementation/phases/entry-graph-and-fix-pass.md) (G0 to G10) was approved on 1 Dec 2026 as an early part of this phase, with migrations 007 and 008; ADR 004 part 1 is written. The graph (PR 17) and its card (PR 18) were built and smoke-tested live on 2 Dec 2026 (15 sentences: no unwarned wrong value, about 2,500 tokens an entry) and await the owner's review. Open work: tasks 3.1 to 3.3 and the rest of the task list above |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| R1 to R3 | | | | |
