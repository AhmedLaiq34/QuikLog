# Qwiklog product requirements (as built)

Qwiklog is a digital khata for a kiryana shop in Pakistan: the owner types or says a transaction in Roman Urdu, Urdu script, English or a mix, checks a draft card and approves it; the books are a double-entry ledger in PostgreSQL; the owner can ask questions about the books. Full product definition: [refined proposal](../proposals/Qwiklog_Refined_Proposal.md). Architecture: [ARCHITECTURE.md](ARCHITECTURE.md).

## Users

| User | Needs | Rights |
| --- | --- | --- |
| **Shop owner** (kiryana shopkeeper) | Record sales and purchases quickly in their own words; know who owes what (udhaar); see cash, stock and profit | Everything: entries, questions, voice, catalogue, payments, confirmations, members and invitations |
| **Viewer / helper** (family member, accountant) | Inspect the books | Read only. Model use, catalogue edits and confirmations need owner rights (migration 005) |

## Core features and acceptance criteria (as built on `main`)

| Feature | Acceptance criteria |
| --- | --- |
| **Entry from words** | A sale or purchase sentence produces a draft card through the entry graph. Nothing is posted until the owner approves a saved revision. A spelled amount is offered, never filled; zero cash is accepted only with credit or no-cash words; a sale with no price takes the catalogue price, marked as such. If a model step fails, the entry fails with an error and the words are kept |
| **Approval and posting** | Approving the same revision twice, or retrying after a lost reply, returns the same receipt and posts once. A stale approval, an oversale or an unresolved credit party prevents posting |
| **Tenders and credit** | Cash, bank, wallet and credit; a payment can be split across tenders; moving-average stock cost |
| **Receipts and supplier payments** | A preview shows which credit documents the payment settles (oldest first by default) and the new balance; confirming posts a dated receipt |
| **Other entries** | Opening balances, expenses (nine categories), stock counts, returns to or from suppliers, corrections by reversal with an optional replacement in one approval |
| **Reports** | Profit, each tender's book, stock value, trial balance, every entry; each figure opens the entries behind it. Every figure computed by SQL; no stored balance |
| **Ask** | `/api/ask` is answered by the Ask agent (ADR 006, Phase 4 step 21) and the dashboard shows its panel: answers are figures from read-only tools, filled into the reply by code, in the question's language, with cards that open the entries behind each figure; requests to change the books are refused; a viewer gets 403 before any model call. Results: [research/results/submission/](../../research/results/submission) and [paper/qwiklog_paper.tex](../../paper/qwiklog_paper.tex) |
| **Voice** | With `QWIKLOG_TRANSCRIPTION_MODE=groq`, a recorded clip (at most two minutes, 10 MiB) is transcribed and shown for review before an entry is created |
| **Accounts and shops** | API endpoints for register, login, sessions, CSRF, shops, members, invitations and API tokens (ADR 003). The dashboard still opens a shop with its token; web sign-in pages are cut until after submission |
| **Audit** | Every entry and question is recorded, failures included; the words are saved before the model is called |
| **Isolation and safety** | One shop can never read another's rows (row-level security); Free-plan Groq only, with local quotas; tests never call the model |
| **Packaging** | `docker compose up -d --wait` starts database, migrations, API, dashboard and an HTTPS proxy on one host |

## Out of scope for submission

From the [submission plan](../../NEW_PROPOSED_CUT_DOWN_PLAN.md): web sign-in pages and the rest of Phase 2, sentences for every transaction kind (3B), the voice review screen and corpus (Phase 5), Telegram, backups and release work (Phase 6 beyond 6.3).
