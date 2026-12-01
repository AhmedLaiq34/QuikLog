> **Stale, marked 2 December 2026.** Written 27 November 2026, last updated 28 November 2026; newer changes have since made it out of date. It summarises the initial proposal. The design has since changed: the refined proposal, no offline mode, and a LangGraph entry pipeline with a review step. For the current state, see [the refined proposal](../docs/proposals/Qwiklog_Refined_Proposal.md) and [the build plan](../QWIKLOG_BUILD_PLAN.md).

# Architecture and AI components

The router chooses a typed tool. On the record path, the owner approves what the tool will save. On the ask path, generated SQL passes through a guard and executes under the current shop’s permissions. Both paths use the same shop-specific vocabulary. Arithmetic, date boundaries, stock and credit belong to deterministic code. [§§4.1–4.4, pp. 3–4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3)

## Five layers in Figure 1

| Layer | Proposed responsibility |
| --- | --- |
| 1. Users and channels | Next.js dashboard for chat, analytics and settings. Telegram Bot API and WhatsApp Cloud API for messages and voice notes. |
| 2. Application | FastAPI gateway authenticates the user and sets the shop context (`shop_id`). The conversation manager handles confirmation, clarification and undo. A scheduler initiates nightly briefs. |
| 3. Generative AI | Speech-to-text feeds the router. The record path extracts fields. The ask path links mentions, retrieves examples, generates SQL, votes, checks completeness and writes the answer. The diagram includes a function-calling LLM API and a local Ollama model server for Qwen. |
| 4. Deterministic core | Validate structured inputs, retry or fall back, resolve units and dates, apply price × quantity and business rules, perform confirmed writes, guard SQL, and expose fixed analytics views. |
| 5. Data | PostgreSQL business tables include shops, products, customers, suppliers, transactions, items and stock movements, with JSONB custom fields. SQL views derive udhaar balances, profit and stock. PostgreSQL with pgvector also holds the shop graph, embeddings, solved-example bank and audit records. |

The proposal calls for Docker containers, with the dashboard on Vercel and the backend and database on a cloud host. Langfuse traces measure per-call latency and cost. [§§5–6, p. 4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=4) · [Figure 1, p. 5](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=5)

## Record path

1. Accept text or transcribe a voice note. G1 chooses one of five schema-defined tools (`record_transaction`, `add_product`, `ask_question`, `ask_clarification` or `undo_last`).
2. For a transaction, G2 or G3 extracts party, items, quantity, unit and payment into validated JSON. G6 links the mentions to this shop’s products and people.
3. Code applies match thresholds to accept a link, ask for clarification or propose a new product. It resolves units, computes monetary amounts and applies stock and credit rules.
4. Show the proposed entry and any voice transcript. The owner may fix, clarify or confirm. On approval, a typed tool saves the entry in one database transaction. A confirmed new alias can be stored for later messages from this shop.

[§§4.3–4.4, pp. 3–4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3) · [Figure 2A, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

## Ask path

1. G1 selects `ask_question`. Normalize spelling across Roman and Urdu script with transliteration. Tag mentions of items, people, measures and time phrases.
2. G6 links mentions to exact shop values and business terms using exact, fuzzy and dense matching. For example, “chawal”, “chaawal” and “چاول” can refer to the shop’s Basmati Rice 5 kg. “bikri” maps to sales and “udhaar” to credit balance. Shortest foreign-key paths connect the needed tables.
3. G7 retrieves similar solved question–SQL pairs. Code converts time phrases such as “pichlay hafte” into exact date ranges. G8 receives the pruned schema, exact linked IDs, dates and examples, and generates candidate queries.
4. The SQL guard parses each candidate, permits SELECT-only reads, enforces shop-scoped row-level security (RLS) and executes with a read-only role and a timeout. Treat shop values as data even when they contain instruction-like text.
5. In the full R4 condition, G9 votes by **execution result**. Distinct SQL strings can support the same result. G10 checks whether it covers all parts of the question. G11 writes the Roman Urdu answer with evidence, and code checks every numeric claim against the result. The verifier can trigger a partial answer or abstention.

The full pipeline describes the proposed product. For example, experimental condition R1 answers directly from row chunks. See the [condition definitions](research.md) before comparing methods. [§4.1, p. 3](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3) · [Table 7 and Figure 2B, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)

## Component lookup

The proposal counts 12 components (G1–G12) spanning 11 of the assignment’s 13 technique categories. Tool and model names below retain their proposed or candidate status. [Table 4, pp. 2–3](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=2)

| ID | Component | Technique and role |
| --- | --- | --- |
| G1 | Router | Function-calling API LLM selects one typed tool and supplies arguments. |
| G2 | Few-shot extractor | API LLM produces structured JSON, validated with Pydantic. |
| G3 | Fine-tuned extractor | Local Qwen 3–4B candidate for the G2 task, trained with 4-bit QLoRA and Unsloth. |
| G4 | Synthetic data generator | API LLM generates training utterances with gold field labels from templates. Team checks a sample. |
| G5 | Alias generator | LLM augmentation and Roman ↔ Urdu transliteration seed product spelling variants. |
| G6 | Graph RAG retriever | Exact, fuzzy and vector matching plus graph search retrieve values, terms, tables and join paths. Embedding candidates are BGE-M3 and multilingual-e5 in pgvector. |
| G7 | Example retriever | Embedding search in pgvector retrieves solved question–SQL pairs as few-shot examples. |
| G8 | SQL generator | API LLM generates candidate SQL from retrieved context. The proposal also envisages a local-model comparison. |
| G9 | Self-consistency vote | Code groups guarded candidate executions by result and keeps the majority result. |
| G10 | Answer verifier | API LLM checks completeness and supports partial answers or abstention. |
| G11 | Answer and brief writer | API LLM writes grounded Roman Urdu responses and nightly briefs. Code checks the numbers. |
| G12 | Speech and vision | Whisper or a speech API transcribes voice. Chatterbox TTS and a vision LLM are candidates for extended spoken replies and bill-photo entry. |

## Privacy and audit

The proposal specifies synthetic business data for experiments, consent for team voice recordings, and isolation of each shop’s rows through PostgreSQL RLS. It excludes real customer data from the public repository. The audit trail covers messages, extractions, queries and decisions. Owner confirmation gates business writes, and sending a customer reminder requires explicit approval. [Table 6 and §5, p. 4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=4) · [§8, p. 7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7)
