# Plan: the help knowledge base for Ask

**For:** a new Sonnet lead session that writes the knowledge base with a team of subagents (owner, 3 December 2026).
**Design it serves:** [ADR 006](../../decisions/006-ask-agent.md) and the [Ask pipeline report](../../research/ask-pipeline-report.md).
**Written:** 3 December 2026, by the Ask design session.

The knowledge base is a set of short help passages that let Ask explain, from the shopkeeper's side, how Enterlogue works and how its figures are worked out. Ask finds the right passages for a question and the model explains from them. It never replaces a figure: amounts always come from the books.

## 1. What goes in, and what stays out

**In:** what a shopkeeper sees and does, and why a figure is what it is.

| Area | Topics (at least) |
| --- | --- |
| Figures | profit and its lines; why profit is low or negative; net and gross sales; returns and how they count; discounts across a bill; average cost; stock value; a customer's balance; what is owed to a supplier; cash, bank and wallet and their books; expense categories |
| Corrections | reversal and replacement; a reversal counts on the day it is made; a correction with later entries depending on it; damaged and resalable returns; a supplier return with or without credit |
| Entries | typing or saying an entry; the draft card; amounts said in words are offered, not filled; approval, and that a second press posts nothing; opening balances; stock counts; adding items, customers and other names |
| Asking | what Ask can and cannot answer; that it only reads; periods (weeks start Monday, Pakistan time, an entry belongs to the day it was approved); where each figure comes from and how to open its entries |
| Roles and errors | owner and viewer; why an entry was refused (not enough cash or stock); what to do when the language service is busy or its daily allowance is used |

**Out, always:** prompts, model names, schemas, table or view names, SQL, tokens and quotas as numbers, keys, security controls, other shops, anything in `refinement/delivery.md`, `docs/course/` or `docs/assessment/`, and anything the product does not do yet. A passage never states a shop's own figure.

## 2. The passage format

One file per passage under `services/api/qwiklog/ask/help/` (JSON Lines in one file is also fine; pick one and keep it). The folder is the data; the code that loads and indexes it is the module `qwiklog/ask/help_index.py` ([Phase 4](phase-4-ask.md) step 17):

```json
{"id": "profit", "title": "How profit is worked out", "version": 1,
 "text": "Profit for a period is your net sales, less ... (60 to 140 words, English, plain, second person)",
 "asks": ["munafa kaise nikalta hai", "منافع کیسے نکالا جاتا ہے", "how is profit calculated"],
 "sources": ["docs/Phase 1 Docs/002-ledger.md", "qwiklog/ledger/reports.py:profit"],
 "checks": ["expense_categories_count"],
 "reviewed_by": null}
```

- **One idea per passage**, 60 to 140 words, so one passage answers one kind of question and the reply step can quote it.
- **No digit in a passage** (`title` and `text`). Write numbers as words ("nine", "first", "Monday"), because the reply model must never be able to copy a digit into an answer, and Ask's reply guard rejects every digit outside a label. Phase 4's loader refuses a passage with a digit, and so does the index-build command.
- **English text.** The reply step writes in the shopkeeper's language from it (the lab's reply step wrote Roman Urdu from English figure descriptions; writing from English passages, and Urdu-script replies at scale, are not yet measured).
- **`asks`: 4 to 8 phrasings** of questions it answers: at least two Roman Urdu (with common spellings), one Urdu script, one English. The lab showed these are what make Roman Urdu questions find the passage (top-3 hit rate on Roman Urdu: 0.48 without, 0.88 with, BGE-M3; see the report, X1). Write them as shopkeepers talk, not as copies of the title.
- **`sources`:** the documents and code the passage's facts come from. Every factual sentence must be traceable to one.
- **`checks`:** names of automated checks (section 4) that hold the passage to the code.
- **`version`:** raised on every change; the index records it.

## 3. How to write it (lead and subagents)

1. **Inventory (lead).** List the topics in section 1 against the code and `refinement/bookkeeping.md`; add any user-visible behaviour missing here. Expect 40 to 70 passages.
2. **Draft (subagents, one area each).** Read the sources, write the passages and their `asks`. A subagent must not invent behaviour: if the code and a document disagree, it writes what the code does and reports the disagreement.
3. **Cross-check (a different subagent per area).** Check every sentence against its sources; check that no "out" item slipped in; check reading level (a shopkeeper with no accounting training).
4. **Question set (a third subagent, without seeing the passages' `asks`).** Write 3 questions per passage (Roman Urdu, Urdu script, English) and 15 questions no passage answers. This becomes `evals/ask/help.jsonl` (development split) for the retrieval evaluation. The author of the questions must not be the author of the `asks`, so the lab's optimism (one author for both) is not repeated.
5. **Owner review.** The owner (or a teammate) reads every passage once and sets `reviewed_by`. Nothing unreviewed ships.

## 4. Keeping it true when the application changes

- **Fact checks in the test suite** (no model): for each `checks` name a small test compares the passage's stated fact with the code, for example the shop's starting expense categories against the code that seeds them (categories are per shop from Phase 2), Monday week start against the period code, "a reversal counts on the day it is made" against the reversal posting. A failing check fails CI.
- **Source watch:** a test lists every passage whose `sources` files changed since the passage's last `version` bump (compare a hash stored in the index). It fails until the passage is reviewed and its version raised.
- **No digit check:** a test fails on any passage whose `title` or `text` holds a digit (any Unicode number character, as Ask's reply guard counts them).
- **Index rebuild:** the search index is derived from the passages and rebuilt by one command, `python -m qwiklog.ask.help_index build` (built in Phase 4 step 17; Phase 6 steps 6.5 and 6.7 call it); the passages are the system of record [13-2 s20]. **CI uses the stub embedder** (`--embedder stub`); the real model, `BAAI/bge-m3`, is run by hand.
- **Release manifest:** the knowledge-base version and the embedding model are recorded with the prompts and schemas, and re-evaluated on change (build plan section 3; [16-2 s31]).

## 5. Exit checks

- Every topic in section 1 has a passage, or a recorded reason why not.
- Every passage has sources, 4 to 8 `asks` in the three forms, and `reviewed_by` set.
- The fact checks, the no-digit check and the source watch run in CI and pass (with the stub embedder).
- `evals/ask/help.jsonl` exists with the separately written questions.
- No passage contains an "out" item or a digit (a reviewer's checklist pass, recorded; the digit by the test).
