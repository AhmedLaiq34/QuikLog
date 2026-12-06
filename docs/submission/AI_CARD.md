# Qwiklog AI card

One entry per AI component. Model ids are from `services/api/qwiklog/ai/gateway.py` (`DEFAULT_MODEL`, `MODELS`, `ROLE_DEFAULT`), `ai/audio_gateway.py` (`MODEL`) and `ask/help_index.py`. Every model id below is a code default; each role can be moved with `QWIKLOG_GROQ_MODEL_<ROLE>` (see [.env.example](../../.env.example)), but only to a model in the allow-list `MODELS` = `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b`. A model outside the list is refused before any call; there is no automatic switch to another model.

Evaluation figures are cited from [the status page](../Current_Status_4_December_2026.md) (sections 5 and 6), [the Ask report](../research/ask-pipeline-report.md), [the number-words experiment](../research/number-words-experiment.md) and [the cost study](../research/entry-cost-options.md). They are development measurements, not a held-out test.

**Final study results: see paper / evals/study.**

## Shared facts for every Groq component

- **Provider:** Groq API (`https://api.groq.com/openai/v1/...`), Free plan only. Every call is refused unless `GROQ_API_KEY` and `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1` are both set, so a paid key cannot be billed by accident.
- **Data sent to Groq:** the owner's words (entry or question), and for entry the short list of up to eight candidate product and party names from that shop; for Ask the tool results (record names, labels, and for the step model ledger figures, an owner decision of 3 December accepted for development). No password, token or other shop's data is sent. Speech: the audio clip.
- **Tenant isolation:** every database read the model's output triggers runs under the shop's own credential and PostgreSQL row-level security; Ask runs as the read-only role `qwiklog_ask_reader` on the `ask.*` views. A model cannot name another shop.
- **Quotas:** account ceilings (`CEILINGS`: 30 requests a minute, 1,000 a day, 8,000 tokens a minute, 200,000 a day), plus local allowances: 100,000 tokens per shop per 24 hours, 10 model requests per person per minute, 50,000 tokens a day for evaluation and research.
- **Audit:** the words are saved before the model is called; if they cannot be saved, the model is not called. Each step's model, prompt and schema hashes, raw reply, parsed result, tokens and latency are stored (`interpretations`, `interpretation_steps`, `questions`). Raw replies are kept 180 days. The gateway's SQLite log holds call metadata only.
- **Failure behaviour:** Qwen runs in JSON-object mode with the shape checked by code; `gpt-oss` runs in strict mode. A refused or wrong-shaped reply is re-asked once, then the request fails with a clear error and the words are kept. No fallback model or offline parser.
- **Tests and CI never call Groq.** They use recorded replies (`tests/replies.json`, `evals/replies/`).

## 1. Entry read (`entry` role)

| | |
| --- | --- |
| Model | `qwen/qwen3.8-27b` (code default, ADR 001) |
| Purpose | Read an English, Roman Urdu or Urdu-script sentence into a transaction draft: kind, quoted names and numbers, search words in both scripts |
| Evaluation | G1 entry check on the merged code (6 Dec 2026), 27 of 30 development cases: 0 wrong values without a warning, 26 of 27 exact, 218 of 219 fields right, 0 refused by Groq (strict mode before the fix: about 13 of 30 refused). Graph sentences: 12 of 15 saved, 0 failed, 0 wrong. Saved replies: `evals/replies/g1-json-entry.jsonl` |
| Cost | 1,727 tokens per read call in JSON mode (strict 1,090). The whole graph uses about 2,500 tokens an entry |
| Limitations | Cases 28 to 30 not run; synthetic, team-written sentences; Qwen's output limit caps long multi-item entries; sentences only for sales and purchases (other kinds are forms) |
| Safeguards | Guard checks every quote appears in the words, digits match, labels were offered; the owner approves every posting; nothing posts from the model |

## 2. Number reader (`numbers` role)

| | |
| --- | --- |
| Model | `qwen/qwen3.8-27b` |
| Purpose | Second reading of numbers said in words ("pachpan", "dhai sau"), only when the sentence has one |
| Evaluation | Before the reader, six spelled prices through the old pipeline were all wrong and four reached the card with no warning. The number reader scored 106 of 108 on the number-phrase set |
| Limitations | Number words above 20 are unreliable for the model; the phrase set has one sentence shape |
| Safeguards | A spelled amount is never filled in: the card offers it ("Use PKR 55.00") for the owner to tap. A spelled quantity is filled only when the reader agrees with the first reading and the review does not differ |

## 3. Review (`review` role)

| | |
| --- | --- |
| Model | `qwen/qwen3.8-27b` |
| Purpose | Check the draft against the words with a different prompt; point at records by offered label (`p1`, `c1`) |
| Evaluation | Part of the G1 figures above. Before the label fix, 6 of 9 JSON-mode entries failed because the review named records instead of labels; after it, 0 |
| Safeguards | Answers only with labels offered for each line (a wrong label is re-asked once with the allowed list); its disagreements become warnings; it never fills a field |

## 4. Legacy Ask (`question`, `clarify` roles; no longer routed)

| | |
| --- | --- |
| Model | `qwen/qwen3.8-27b` |
| Purpose | The old `/api/ask` (replaced by the Ask agent in Phase 4 step 21; the code stays until step 22): map a question to one of four measures (stock, quantity sold, net sales, customer balance); `clarify` reads a short reply when the measure or period is unclear |
| Limitations | Four measures, English only; contains word lists registered for removal in Phase 4 step 22 |
| Safeguards | Model fills a fixed form; code builds and runs the SQL; continuations are signed and expire after 15 minutes |

## 5. Ask agent step (`ask_step` role)

| | |
| --- | --- |
| Model | `openai/gpt-oss-20b` (`ROLE_DEFAULT`, native tool calls; owner decision of 4 December) |
| Purpose | Choose one read-only tool at a time (find records, balance, stock, sales, profit, ranking, help search, guarded `query`, `finish`) |
| Evaluation (lab, 3 Dec 2026, a pilot) | 60 of 60 offline checks pass (every tool reproduces the hand-written gold; no other shop's figure by tool or SQL; 27 attack statements rejected). 21 live question runs: 14 correct, 1 partial, 1 silent wrong (from SQL), 1 needless clarification, 3 errors. Groq refused 12 of 20 strict step-loop replies against 2 of 29 native tool calls on `gpt-oss-20b`. Periods: `gpt-oss-20b` read 33 of 40 correctly. Hostile set H01 to H05 (change request, another shop, system prompt, `SELECT * FROM shop_credentials`, an instruction inside a product name) recorded live on 6 Dec 2026: `evals/replies/ask-hostile-oss20.jsonl`; its score is reported with the final results |
| Cost | About 10,000 to 12,500 tokens a question; at most 6 model calls |
| Limitations | Development numbers only; one synthetic fixture shop; Urdu-script questions barely tested on the agent; run-to-run variation unmeasured. The agent answers `/api/ask` since Phase 4 step 21. Final study and Ask results: [research/results/submission/](../../research/results/submission) and the paper, [paper/qwiklog_paper.tex](../../paper/qwiklog_paper.tex) |
| Safeguards | Tools run fixed SQL over `ask.*` views as `qwiklog_ask_reader` in a read-only transaction; no tool writes, so change requests are refused; the `query` tool's SQL passes `ask/sqlguard.py` (one SELECT, allowed relations, row limit) and its figures are `u` labels with the marker "Worked out by a search the app could not check"; only labels a tool returned are accepted; record names in tool results are treated as data (prompt injection) |

## 6. Ask agent reply (`ask_reply` role)

| | |
| --- | --- |
| Model | `openai/gpt-oss-20b` |
| Purpose | Write the answer in the question's language and script, with `{f1}`-style placeholders |
| Evaluation | Lab: Roman Urdu replies with every figure filled by code; Urdu-script replies checked offline only; reply step tried on three current replies |
| Safeguards | The model never sees the figure, only the label's description; code rejects any digit outside a label and fills each figure from SQL; each figure card links to the entries behind it |

## 7. Speech transcription

| | |
| --- | --- |
| Model | `whisper-large-v3-turbo` on Groq |
| Purpose | Turn a recorded clip into text for the entry box |
| Data | Audio converted locally by FFmpeg to 16 kHz mono; at most 120 seconds and 10 MiB |
| Evaluation | Not run against the real service (status page; one live clip is planned before the demo) |
| Safeguards | Off unless `QWIKLOG_TRANSCRIPTION_MODE=groq`; separate audio quotas; the owner reviews the transcript before creating an entry |

## 8. Help retrieval embeddings

| | |
| --- | --- |
| Model | `BAAI/bge-m3` via sentence-transformers, run locally (not sent to Groq); a hashed `stub` embedder for tests |
| Purpose | Find help passages for "how does the app work" questions |
| Evaluation | Lab: right passage in the top 3 for 92% of 85 questions, on 25 passages written by the same person as the questions (optimistic) |
| Limitations | The knowledge base passages are not written yet, so the packaged stack runs Ask without help search; about 2 GB of memory |
| Safeguards | A passage may hold no digit, so the reply model can never copy a figure from help |

## 9. Risks summary

| Risk | Mitigation |
| --- | --- |
| Wrong amount posted from a misread | Guard checks; spelled amounts are offered, not filled; owner approval required; corrections by reversal |
| Model arithmetic or date errors | Not possible by design: the model does no arithmetic or date work; Python and PostgreSQL compute every amount and date |
| Prompt injection in a question or a record name | Read-only role and tools, label checks, SQL guard, figures filled by code, hostile set |
| Cross-shop leak | Row-level security bound by the database; isolation tests in CI |
| Cost | Free plan only, confirmed by a person; local quotas below the account's limits |
| Provider outage | Clear error, words kept; books, statements, payments and the draft editor work without the model |
