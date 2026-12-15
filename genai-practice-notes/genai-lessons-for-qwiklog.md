> **Partly stale, marked 3 December 2026.** Written 30 November 2026. For Ask, its advice to keep a single structured call and to leave out vector search (sections 2 and 6) is overtaken: Ask is now a read-only tool agent with a help knowledge base searched by a local embedding model, chosen on measured evidence. See [ADR 006](../docs/decisions/006-ask-agent.md) and the [Ask pipeline report](../docs/research/ask-pipeline-report.md). The lecture summaries still stand.

# Generative AI lessons for Enterlogue

What eight course lecture decks teach that matters for building Enterlogue and for the text-to-SQL study. Written 30 November 2026 against commit `2b47224`.

## How to read this

- **Lecture** lines report what the slides or speaker notes say. Citations are `[deck s slide]`, for example `[14-2 s9]`, and refer to the files in `course-lectures/`.
- **Enterlogue** lines are interpretation and recommendation. The lectures do not mention Enterlogue and never endorse these.
- Verdicts: **NOW** (do it in the coming build work), **LATER** (worth doing once a stated condition holds), **NO** (does not fit, with the reason).
- Code statements come from reading the source. One thing was also run: an offline probe of the research harness with a stubbed model and no network (section 13.2). Nothing was run against Groq.
- Statements about outside services (Groq features, hosting, Telegram) that the lectures do not cover are marked **verify**.

## Contents

1. [The short version](#1-the-short-version)
2. [What the lectures do not cover](#2-what-the-lectures-do-not-cover)
3. [Production architecture](#3-production-architecture)
4. [Prompt engineering and model settings](#4-prompt-engineering-and-model-settings)
5. [Structured output](#5-structured-output)
6. [Agents and tools: the open design question](#6-agents-and-tools-the-open-design-question)
7. [Retrieval, name resolution and shop vocabulary](#7-retrieval-name-resolution-and-shop-vocabulary)
8. [Knowledge graphs](#8-knowledge-graphs)
9. [Voice and multimodal input](#9-voice-and-multimodal-input)
10. [Model optimisation, cost and latency](#10-model-optimisation-cost-and-latency)
11. [Evaluation and metrics for the product](#11-evaluation-and-metrics-for-the-product)
12. [Security, guardrails, observability and versioning](#12-security-guardrails-observability-and-versioning)
13. [The research paper](#13-the-research-paper)
14. [Slide claims to treat with caution](#14-slide-claims-to-treat-with-caution)
15. [Prioritised checklist](#15-prioritised-checklist)
16. [Deck map](#16-deck-map)

---

## 1. The short version

1. The lectures support the core design: model proposes, trusted code decides, human approves writes, calculations run outside the model `[16-2 s20]` `[15-1 s23]`.
2. Keep the single structured call. Add a second call only for a failure you have measured. The lectures say to prefer the simplest architecture that works `[14-2 s16]`, and the token limit makes multi-call agents tight (section 6).
3. The largest gap is measurement. There is no evaluation set of real shop sentences and no live model run. Prompt, model and architecture choices cannot be made without one `[15-2 s5]` `[15-2 s6]`.
4. Auditability has a hole: the raw model output and the question text are not kept, so a wrong draft or answer cannot always be traced to the stage that failed (section 12).
5. Token quota is shared by every shop on the host. This must be handled before a second real shop (section 10).
6. Vector databases, GraphRAG, rerankers, multimodal retrieval and fine-tuning do not fit the first release.
7. The research harness has a more serious problem than the known one-step path: the offline rule parser decides what the model is allowed to answer. Do not run the study as built (section 13).

## 2. What the lectures do not cover

Do not cite the course for any of these. Decisions here need other sources or your own measurements.

- Text-to-SQL, schema linking, SQL safety or SQL evaluation.
- Roman Urdu, transliteration or code-mixed text. The only related point is that an embedding model must cover every language in the corpus and queries, with "Urdu or mixed-language questions" as the example `[13-2 s18]`.
- Speech recognition quality (no word error rate or accent discussion).
- Dialogue design for clarification questions.
- Ablation method, significance tests, confidence intervals, power or annotator agreement. The lectures only ask for sample size and uncertainty to be reported `[15-2 s6]` `[15-2 s7]`.
- Backups, restore, database migrations in operation (only a note that migrations complicate rollback `[16-2 s26]`), and free hosting.
- Self-RAG and CRAG are named `[14-1 s22]` but no slide explains them. The decks also refer to earlier lectures on KV caching, speculative decoding, agents and MCP that are not among these eight `[16-2 s1 notes]`.

---

## 3. Production architecture

### 3.1 Production means reliable and reproducible, not large

**Lecture.** A prototype becomes production through an API, persistent storage, concurrent users, automated workflows, continuous evaluation, a real deployment environment and managed configuration. A well-packaged app on one server can be production-grade `[16-2 s4]`. Another person should be able to install, run and evaluate it from the repository alone `[16-2 s2]` `[16-2 s35]`.

**Enterlogue. NOW.** Use this as the definition of done instead of any technology list. Already present: API, persistent storage, `.env` configuration, tests. Missing: deployment, backups, CI, continuous evaluation.

### 3.2 Logical layers, not microservices

**Lecture.** The reference architecture has client, gateway (authentication, rate limits), backend orchestration (prompts, sessions, validation), then retrieval, model gateway and tool execution, with monitoring, security and CI/CD alongside. The boxes are responsibilities, and one FastAPI service may host several `[16-2 s6]`. Keep endpoints thin and delegate model orchestration to service modules `[16-2 s18]`. The application API exposes business functions; the inference API only runs the model `[16-2 s17]`.

**Enterlogue. NOW.** Keep one service. `main.py` is already mostly thin, apart from the Ask route. The one structural change worth making early is the one the code already invites: the product's Ask feature lives in the `research` package and shares code with the experiment. Separate them so product work cannot silently change research results.

### 3.3 Deployment level

**Lecture.** Three levels: one server with Docker Compose and an HTTPS reverse proxy; managed cloud services; Kubernetes. Match infrastructure to workload. The single server is a single point of failure, so it needs backups `[16-2 s25]`. Compose suits single-host deployment; `depends_on` controls start order, not readiness `[16-2 s24]`.

**Enterlogue. LATER, level one only.** Single host is also forced by the design: the model quota store is a local SQLite file that all API workers must share (`gateway.py`). Under zero spend the lectures offer no hosting answer. Options to put to the owner: run on a machine the team or shop already has, or a free cloud tier (**verify** limits, sleep behaviour and terms before relying on one). A Telegram bot can use long polling and needs no public endpoint (**verify**). Whatever the host, back up PostgreSQL and `.local/` (quota store, continuation key) and rehearse a restore.

### 3.4 Packaging

**Lecture.** A release covers application, runtime, model (weights or API reference), configuration (prompts, schemas, inference settings), data pipeline (migrations) and validation assets. Secrets and persistent data stay outside the image `[16-2 s21]`. Pin dependencies, run as a non-root user, use `.dockerignore`, scan images, inject secrets at run time `[16-2 s23]`. Ship a health check, `.env.example`, a README and recovery instructions `[16-2 s35]` `[16-2 s36]`.

**Enterlogue. NOW** for what costs nothing: keep `.env.example` current and document recovery. **LATER** for Dockerfiles for API and web (`ops/compose.yaml` today runs only PostgreSQL). Do not copy the slide's Compose file as is: it gives the database container the same `.env` as the backend `[16-2 s24]`, which would hand the model API key to the database. It also publishes the API port on all interfaces. Both contradict least privilege.

### 3.5 CI/CD with an AI evaluation step

**Lecture.** Add an AI quality and safety evaluation between tests and build, because prompts, models and knowledge bases regress without code changes `[16-2 s26]`. Roll back when needed. Canary releases are an optional enterprise extension `[16-2 s36]`.

**Enterlogue. NOW.** There is no `.github/` directory. A free CI run of backend tests (with a PostgreSQL service), web tests, build and the offline pilot is cheap (**verify** the free minutes for a private repository). Live model evaluation should not run on every push because it would spend the daily quota. Run it by hand when the prompt, schema or model changes. Canary and staging: **NO** at this size.

### 3.6 Reliability

**Lecture.** Timeouts and bounded retries for external failures; backpressure and HTTP 429 under load; idempotency keys so a retried write does not happen twice; health checks `[16-2 s27]`. Distinguish liveness from readiness `[16-2 s18 notes]`. Test what happens when the model API or database is down, and load-test `[16-2 s28]`.

**Enterlogue.** Already present: 30-second timeout, 429 with retry time, idempotent confirm, input kept when the model is unavailable, offline mode.

- **NOW.** Add a readiness check that touches the database; `/api/health` is liveness only.
- **NOW.** Do not add automatic model retries. A retry spends quota that the next real turn needs. Offer the user a retry instead (the lecture's "bounded retries" can be zero here).
- **LATER (Telegram).** Deduplicate incoming updates and button taps and send them through the same draft and confirm service.
- **LATER.** A small load test of posting and reading with several concurrent sessions. Load-testing Groq is pointless; the limits are known.

---

## 4. Prompt engineering and model settings

### 4.1 Anatomy of a good prompt

**Lecture.** State task, context, constraints, output specification and success criteria, including what to do when information is missing. The aim is less ambiguity, not more length; add detail only when evaluation shows it helps `[15-1 s11]`. Prompt and generation settings are different things `[15-1 s2]` `[15-1 s10]`.

**Enterlogue. Already done, keep it.** The entry prompt (`capture/provider.py`) has all five, including null for absent facts and an evidence boundary. Every prompt addition costs tokens against the per-minute limit, so require each one to fix a failure seen in the evaluation set.

### 4.2 Context engineering

**Lecture.** What enters the context matters more than wording once evidence is missing: select, filter, order, compress, budget tokens and reserve room for output `[15-1 s12]` `[15-2 s12]`. Writing "SYSTEM:" inside user text gives it no authority `[15-1 s10]`.

**Enterlogue. NOW as a rule.** Never send the whole catalogue. If a model must choose between records, send only a short ranked shortlist for the mention in question. Treat the per-call token budget as a design input for every new feature.

### 4.3 Few-shot examples

**Lecture.** Zero-shot may already be enough; examples are not automatically an improvement `[15-1 s14]`. Good sets are correct, diverse, consistent and include edge cases, and a written rule is often worth more than another example `[15-1 s16]`. Bad sets teach spurious rules, order matters, tokens grow, and test items leaking into examples inflate scores `[15-1 s18]`. Examples can be retrieved per input, compared against a fixed baseline and balanced across classes `[15-1 s17]`.

**Enterlogue.**
- **NOW.** The prompt has two examples: an all-credit sale in Roman Urdu and an Urdu-script purchase with a vague discount. Measure before changing. Likely gaps to probe are the ones the offline parser already fails on: "X se ... liye" purchases, customer-as-subject sentences, several items, part payment, code-mixing.
- **NOW.** Keep acceptance sentences ("Noor se 10 bottles khareedi 100 rupay each ki") and held-out test sentences out of the prompt. Once a sentence is used to tune, it is development data.
- **LATER.** Per-input example selection, only if a fixed set plateaus. Pick by script or transaction type with plain rules; an embedding retriever is not justified.

### 4.4 Reasoning techniques

**Lecture.** Chain-of-thought helped older large models; reasoning models may not benefit, and a written rationale is not a faithful view of the computation `[15-1 s20]`. For reasoning models, state goal, evidence, constraints, output and check, and verify with tools `[15-1 s22]`. Self-consistency, least-to-most and Tree of Thoughts add calls and cost and need to be shown to help `[15-1 s21]`.

**Enterlogue. NO** for chain-of-thought instructions, self-consistency and Tree of Thoughts: extraction is not multi-step reasoning, and each multiplies calls. Self-consistency voting also fails when errors are correlated, which the lecture itself notes `[15-1 s21 notes]`.

### 4.5 Do arithmetic outside the model

**Lecture.** When calculations must be exact, use tools and programmatic checks. The model may translate a request into a query; the database executes it and returns real records `[15-1 s19]` `[15-1 s23]`.

**Enterlogue. Already the core rule.** Extend it to every new feature: returns, profit, comparisons, percentages, pack conversions.

### 4.6 Model settings

**Lecture.** Temperature does not add knowledge `[15-1 s3]`. Temperature 0 does not guarantee identical outputs `[15-1 s13]`. A token limit can cut a JSON object in the middle, so check that the response finished; non-English text and numbers can use more tokens per word `[15-1 s5]`. Reasoning effort buys computation at the price of latency and may add nothing to simple extraction `[15-1 s6]`. Record the configuration with the prompt `[15-1 s9 notes]`.

**Enterlogue.** Already set: temperature 0, `reasoning_effort: low`, output cap, and rejection of any response whose finish reason is not `stop`.
- **NOW.** In the first live evaluation, count truncations on long multi-item entries. On reasoning models, reasoning tokens may count toward the output cap (**verify** for Groq's gpt-oss), which matters most for the 512-token research cap.
- **NOW.** Do not assume repeat runs give the same output. Note this in any evaluation.
- **LATER.** Compare `low` against `medium` reasoning effort only if errors remain and quota allows.
- **NO** for top-p, repetition, frequency and presence penalties. Nothing here is a free-text generation problem.

### 4.7 Measure prompt changes; automate later if at all

**Lecture.** Compare prompts on the same dataset, model and settings, storing exact prompt, model ID, settings, inputs, outputs and scores; track correctness, format validity, consistency, latency and token cost `[15-2 s5]`. DSPy can search instructions and examples but costs model calls and overfits small validation sets `[15-2 s9]`.

**Enterlogue. NOW** for the harness (section 11). **NO** for DSPy now: the search would consume days of quota and there is no dataset to search against.

---

## 5. Structured output

### 5.1 Valid is not correct

**Lecture.** Structure gives software a predictable shape; fact checking is a separate step `[15-1 s24]`. Typed models such as Pydantic make failures visible, but a schema checks only what it expresses `[15-1 s25]`. Score schema validity and field correctness separately `[15-2 s7]`.

**Enterlogue. Mostly done, with a known gap.** `provider.py` already requires every name and unit to be an exact substring of the input, checks a number against its source phrase when that phrase holds exactly one literal numeral, and forces human review. The gap: spelled numbers ("do", "teen", "dhai sau"), numbers written in Urdu digits (the pattern matches only 0-9) and phrases with several numbers are not checked.

A second gap, confirmed with a stubbed model: one failed check rejects the **whole** entry. A reply that is correct except for "noor" in place of "Noor", or "bottles" in place of "bottle", returns an error and keeps nothing. This breaks the product rule that doubt about one field must never erase the others. **NOW:** blank the failed field, add an issue for it and keep the rest.

**NOW.** Add a deterministic number-word table for Roman Urdu and Urdu and check those values too, or highlight unverified numbers on the draft card. Measure how often quantity and price are wrong first.

### 5.2 Three levels of format guarantee

**Lecture.** Prompt-only JSON, validate-and-retry, and constrained decoding, in rising reliability. Providers differ: "JSON mode" promises only valid JSON, strict schema mode constrains to a schema. Check which one you actually get. Refusals, truncation and unsupported schema features still need handling `[15-1 s26]`.

**Enterlogue. NOW.**
- The product uses strict `json_schema`. With a key, confirm that Groq honours strict mode for this model and this schema (nested generics and nullable fields are the risk). Groq has never been run against the code.
- The research arms use `json_object` (JSON mode only), a weaker guarantee than the product's. Decide whether that is intentional before any run.

### 5.3 Drafts are the right shape

**Enterlogue (no lecture claim).** Keeping unresolved fields null and blocking posting on `issues` is better than anything the lectures propose for partial results. Keep it when adding returns, expenses and settlements: each new transaction kind gets its own typed schema, one at a time. One schema covering all kinds would grow the request and eat into the token budget.

---

## 6. Agents and tools: the open design question

### 6.1 What the lectures say

- Agentic retrieval adds a controller that chooses tools and checks sufficiency. It is more flexible and harder to bound; "agentic" does not mean more reliable `[14-2 s10]`.
- Components: planner, tool selector, retriever, evidence verifier, generator, termination, working state. They need not be separate models. Reasoning is not authority: allow-listed tools, least privilege `[14-2 s11]`.
- Multi-step work is needed when step 2 depends on what step 1 returns; verify intermediate facts; a miss in step 1 silently disappears `[14-2 s12]` `[14-2 s14]`.
- A loop needs a step limit, an allow-list and validation of every tool result; it can end by abstaining `[14-2 s13]`.
- Failure modes: wrong decomposition, wrong tool, repeated calls, error propagation, early stop, latency and cost, unsafe execution. "Every loop needs a budget, every tool needs a permission, every intermediate fact needs a source" `[14-2 s15]`.
- Prefer the simplest architecture that meets the requirements; choose an agent when it shows measurable benefit; a good middle is deterministic guardrails plus a constrained choice among approved tools `[14-2 s16]` `[14-2 s15 notes]`.
- Tool calls cross a trusted boundary where application code validates arguments, checks permission, gets approval for writes, executes, records and handles failure `[16-2 s20]`.
- Route questions by need: rules, a classifier or a model may route, but anything needing an authoritative source is routed there by policy, not model confidence `[14-1 s24]`. Adaptive-RAG routes by complexity; a misroute gives too little evidence `[14-1 s25]`.
- Query rewriting is an optimisation to evaluate, not a required step. It can drift from the intent and costs calls; keep the original `[14-1 s11]`.
- LinkedIn's published agents use human-in-the-loop clarification and approval `[16-2 s33]`.

### 6.2 What it means for the proposed design

The proposed design is: rewriter, main agent with read-only tools, clarification, small reviewer model, shared logger.

| Component | Verdict | Reason |
| --- | --- | --- |
| Query rewriter before entry | **NO** | Entry depends on exact source phrases. A rewriter changes the words the draft must be checked against, adds a call and risks drift `[14-1 s11]`. |
| Rewriter or normaliser before retrieval | **NOW, in Python** | Spelling, digit and transliteration variants are deterministic lookup aids. `vocab.normalize` and `intent._canon` already do part of this. |
| Main agent with read-only database tools | **LATER, only on evidence** | Today Python does the lookup after the call. That is already a deterministic two-step plan with no model in step 2. |
| Clarification | **NOW, driven by code** | Python knows which field is unresolved. Ask about that field with choices from the catalogue; a picker costs no tokens. |
| Reviewer model | **LATER, probably never for entry** | The human is the reviewer and deterministic checks come first `[15-2 s8]`. A model judge has its own biases and inconsistency. |
| Shared logger | **NOW** | This is observability, not an agent component (section 12). |
| Role-based access | **Done** | Owner and viewer roles are enforced outside the model. |

### 6.3 Why the budget matters

Measured offline with the gateway's own calculation: an entry call reserves about 5,800 tokens and a question call about 3,000, against 8,000 per minute. The reservation counts request **bytes** plus the output cap, and is replaced by actual usage when the response returns (`gateway.py`).

So a second call in the same minute goes through only if actual tokens already used plus the next reservation stay under 8,000. A loop of three or four calls, each carrying a growing history, will often be refused. Urdu script is also charged heavily by a byte count.

**NOW.** With a key, log actual usage against reservations for a few dozen real sentences. If the byte estimate is several times too high, calibrate it with a safety margin. This single measurement decides how much architecture is affordable.

Other models on the gateway allow-list have their own quota windows in the code, so a small second step on a different model would not compete with the first (**verify** that Groq's limits are in fact per model on the account).

### 6.4 Recommendation

1. Keep one structured call per turn.
2. Do everything else in Python: normalise, resolve, rank candidates, decide what to ask.
3. If evaluation shows a class of failure that needs the model to see candidates (for example two similar products and a descriptive phrase), add **one** conditional second call: input is the original words plus a shortlist, output is one ID from that shortlist or "ask". No free tool loop, nothing writable.
4. Build an agent only if that workflow demonstrably cannot do a needed task, and compare it against the workflow on the same test set (correct drafts, calls, tokens, latency).

An honest trade-off to tell the owner: today the model **never sees the catalogue**. Any candidate list or tool result puts catalogue names, which are shop-supplied untrusted text, into the context `[15-2 s11]`, and sends more shop data to an outside service.

**Rules first, model second. LATER, measure.** The capture mode is one global switch (offline or groq). A router that uses the rule parser when it fully succeeds and the model only otherwise would save quota, in the spirit of `[14-1 s24]`. The risk is the rule parser being confidently wrong, so check its precision on the evaluation set before turning this on.

---

## 7. Retrieval, name resolution and shop vocabulary

Enterlogue has no document corpus. Its "retrieval" is finding the right product or party for a spoken name, and reading ledger rows for a question.

### 7.1 Do you need RAG at all?

**Lecture.** Putting documents in the prompt, fine-tuning and RAG suit different needs; a small, known set may not justify retrieval infrastructure `[13-1 s3]`. Exact search is practical and often preferable for small collections `[13-2 s21]`. Relational databases can serve structured records; a SQL query suits numerical records better than text retrieval `[14-2 s11 notes]`.

**Enterlogue. NO** to document RAG for shop facts. Figures come from SQL. A kiryana catalogue is small enough to search exactly in memory or in PostgreSQL.

Not applicable: chunking, overlap, contextual retrieval, PDF parsing `[13-2 s5]`-`[13-2 s9]`; vector databases, HNSW, IVF, vector storage sizing `[13-2 s20]`-`[13-2 s24]` `[14-1 s3]`-`[14-1 s6]`; lost-in-the-middle context ordering `[14-1 s16]`.

### 7.2 Lexical first, because names are identifiers

**Lecture.** Dense embeddings handle paraphrase; lexical search is more reliable for exact identifiers, codes and names `[13-2 s17]` `[14-1 s7]`. Combine them only if tested `[14-1 s12]`. Merge ranked lists by rank, not raw score, with Reciprocal Rank Fusion `[14-1 s8]`-`[14-1 s10]`. Semantic similarity is not answer-bearing relevance; domain vocabulary mismatch is a listed failure `[13-2 s19]`.

**Enterlogue. NOW.**
- Unify the two matchers. Entry uses exact name or alias (`capture/vocab.py`); questions use fuzzy ranking (`research/intent.py`). One shop-vocabulary resolver should serve both, as `refinement/language.md` already asks.
- Give entry ranked **suggestions** from fuzzy and transliteration matching. Auto-select only a unique exact match.
- Include pack size and unit in disambiguation ("95 gram wala ya 190 gram wala?").

**LATER.** PostgreSQL trigram matching (`pg_trgm`) as another candidate source, and RRF if there are several rankers. **NO for now:** dense embeddings. "doodh" and "milk" are synonyms that shop aliases handle exactly and auditably. Revisit only if measured misses are semantic. If so, a small local multilingual model is the zero-spend route, and its quality on Roman Urdu must be tested, not assumed `[13-2 s18]`. Cross-encoder reranking `[14-1 s13]`-`[14-1 s15]`: **NO**, the candidate sets are tiny and the human picks.

### 7.3 Freshness, provenance and versions

**Lecture.** Keep ID and source metadata with every record, log removals as decisions, version and deactivate old entries, and filter by access before anything reaches the model `[13-2 s4]` `[13-2 s10]` `[16-2 s19]`. A derived index is rebuildable; the source stays the system of record `[13-2 s20]`.

**Enterlogue. NOW with the catalogue work.** Aliases need source, confirmer, timestamp, active or retired state and revision, as `refinement/language.md` specifies. Retire, never delete. Products and parties cannot currently be edited or retired (no `UPDATE` grant), so this needs migrations. If any search index or cache is added, rebuild it from PostgreSQL and treat it as disposable.

### 7.4 Evidence with every answer, and saying "I do not know"

**Lecture.** Give each piece of evidence a stable ID, cite it, say when evidence is insufficient, and remember a prompt cannot guarantee correct citations `[13-2 s26]` `[14-1 s17]`. Claim a list is complete only if the underlying registry is complete `[14-2 s14]`. Reranking cannot create missing evidence `[14-1 s15]`.

**Enterlogue. Stronger than the lecture pattern already:** answers are rendered by code from executed rows, so the model cannot invent a figure or a citation. What can still go wrong is a correct figure for the **wrong question** (wrong person, measure or period).
- **NOW.** Show the interpretation next to the figure in the shopkeeper's terms: who, what measure, which dates.
- **NOW.** Evidence stops at 8 receipts. A total with 30 entries cannot be fully checked. Add paging.
- Keep refusing unsupported questions instead of answering the nearest one.

---

## 8. Knowledge graphs

### 8.1 What a graph is for

**Lecture.** Graphs make relationships explicit as typed edges; vector retrieval can find both relevant documents and still not compute their intersection `[14-2 s2]` `[14-2 s3]`. Multi-hop questions follow typed edges, which stops traversal through unrelated relations `[14-2 s5]`. A graph is not automatically more accurate `[14-2 s2 notes]`.

**Enterlogue.** The ledger already is a typed relational graph: foreign keys are the edges and SQL joins are the traversal. **NO** graph database. **NO** LLM extraction of a graph `[14-2 s4]`: the relationships are already exact in the schema, and extraction would only add errors.

### 8.2 Entity resolution and provenance

**Lecture.** A wrong merge creates false edges; a missed merge fragments the graph `[14-2 s3]`. Keep provenance on every edge and validate samples `[14-2 s4]`.

**Enterlogue. NOW. This is the most useful graph lesson.** Two records for one customer split their udhaar. One record for two Aslams combines two debts. Both are bookkeeping errors, not search errors. The catalogue work needs duplicate warnings at creation, a way to retire or merge with history kept, and role separation (customer Malik is not supplier Malik).

### 8.3 GraphRAG

**Lecture.** Microsoft GraphRAG extracts entities and relations with a model, detects communities, writes community reports and answers local or corpus-wide questions `[14-2 s6]`-`[14-2 s8]`. It costs much more to index and update. Start from a strong hybrid baseline and test graph retrieval on a clearly defined category of relational or synthesis questions `[14-2 s9]`.

**Enterlogue. NO** for GraphRAG itself: no text corpus, no thematic questions, heavy model use. **The advice on slide 9 applies directly to the research** (section 13).

---

## 9. Voice and multimodal input

**Lecture.** Audio becomes evidence through speech-to-text with timestamps `[14-2 s22]` `[15-2 s2]`. Ask for what is actually observable, mark uncertainty and never invent precise values `[15-1 s28]` `[15-1 s29]` `[15-2 s4]`. Image extraction with multimodal examples needs varied layouts and costs more `[15-2 s3]`. Multimodal retrieval (CLIP, ColPali) `[14-2 s17]`-`[14-2 s21]`.

**Enterlogue.**
- **NOW (voice phase).** Keep the shopkeeper's transcript review step. Keep transcript and edited text separate (already stored as `original_transcript`) so you can tell transcription errors from interpretation errors. FFmpeg is needed for browser recordings.
- **NOW (voice phase, no lecture source).** Evaluate with real speakers and background noise, and run each clip from both the recognised and a human transcript, as `refinement/language.md` proposes.
- **LATER.** Photo of a bill: deferred scope. If revived, the `[15-2 s4]` habit of a hand-written target JSON compared field by field is the right test.
- **NO.** CLIP, ColPali, video and audio retrieval. Enterlogue searches no media.

---

## 10. Model optimisation, cost and latency

### 10.1 Adaptation: prompting, fine-tuning, alignment

**Lecture.** The lifecycle is scope, select, adapt (prompting, fine-tuning, human feedback, evaluation), integrate `[15-2 s14]`-`[15-2 s22]`. Fine-tuning suits behaviour and format more than changing facts `[13-1 s3]`. It risks catastrophic forgetting; remedies are PEFT, multi-task training and regularisation `[16-1 s3]`-`[16-1 s7]`. PEFT trains few parameters: selective methods, LoRA, adapters, prompt tuning `[16-1 s10]`-`[16-1 s29]`. Adapters need a compatible base model and an inference stack that loads them `[16-2 s12]`.

**Enterlogue. NO for the first release.** The product runs on hosted models; assume the free tier cannot serve your own adapter (**verify**). Training would also need a reviewed Roman Urdu dataset that does not exist. **LATER**, and only if the evaluation set shows errors that prompting and rules cannot fix: the same evaluation set is the prerequisite for judging a tuned model, so building it now keeps the option open. Facts such as prices and balances must never be trained into a model. Alignment with human feedback (reward models, PPO): **NO**.

### 10.2 Serving and inference optimisation

**Lecture.** Four ways to serve: external API, managed platform, self-hosted, local. Self-hosting is not automatically cheaper or safer `[16-2 s13]` `[16-2 s14]`. Quantisation, KV and prefix caching, batching, speculative decoding and parallelism are server-side techniques `[16-2 s15]` `[16-1 s36]`. Model artefacts: weights, config, tokenizer, generation settings `[16-2 s7]`-`[16-2 s12]`.

**Enterlogue.** The choice is made: external API. All server-side optimisation is **NO** (Groq runs it). Two exceptions:
- **LATER, check.** Prefix caching: the system prompt is identical on every call. Some providers discount cached prompt tokens against limits (**verify** for Groq and this model; not from the lectures). Keep static text first and the user's words last, which the code already does.
- **LATER, maybe.** A local quantised model as an offline fallback `[16-2 s13]`. The only recorded local test (a 0.5B model) failed validation on all three outputs (`research/README.md`), so do not plan around it.

### 10.3 What to measure

**Lecture.** Report P95 latency, not only averages; count queueing; cost per request, and better, cost per **successful** task `[16-2 s16]` `[16-2 s30]`. Time to first token and inter-token latency matter for streamed output `[16-2 s16]`.

**Enterlogue. NOW.** Cost means tokens and quota, not money. Track per workflow: tokens per call, calls per successful draft or answer, 429 denials, and median and P95 latency. The gateway already records tokens and latency, so this is a query over its SQLite events. Streaming, TTFT: **NO**; the output is one small JSON object.

### 10.4 Capacity is a product limit

**Lecture.** Rate limits and token budgets at application entry; unbounded consumption is an OWASP risk `[16-2 s6]` `[16-2 s29]`.

**Enterlogue. NOW before any second real shop.** The gateway keys quota by **model only**, not by shop. One busy shop, or an experiment run, can use up everyone's 200,000 daily tokens. As illustration only: at 2,000 actual tokens per turn that is about 100 turns a day across all shops. Measure the real figure, add a per-shop allowance, keep research runs from consuming product quota on the same day, and tell the user plainly when the day's quota is gone. Offline mode and manual entry must keep working.

---

## 11. Evaluation and metrics for the product

### 11.1 Dataset and splits

**Lecture.** Inputs, reference answers, scoring rules written before seeing outputs, edge cases and failure categories. Split into development, validation and test; use test once; never tune on it. Small sets swing hard (with 8 items, one change is 12.5 points) `[15-2 s6]`. Evaluate representative cases, not hand-picked demos `[16-2 s28]`.

**Enterlogue. NOW. This is the first thing to build.**
- Real sentences in all four forms (Roman Urdu most), each with the expected draft **or** the expected clarification.
- Cover: purchase and sale, several items, part payment and udhaar, discount scope, packs and units, spelled numbers, unknown and similar products, and text that should be refused.
- A separate set for questions: measure, entity, period, or the expected clarification or refusal.
- The published acceptance fixtures are development data.
- Version it, and freeze the test part.

### 11.2 Metrics

**Lecture.** Format validity and field-level correctness are separate; use per-class precision and recall, since accuracy misleads on imbalance `[15-2 s7]`. Deterministic checks first, then reference-based scores, then model judges calibrated against humans `[15-2 s8]`. Score retrieval, generation and end-to-end separately, so failures are localised and not all "fixed" by changing the model `[14-2 s23]`. Define measurable acceptance criteria `[16-2 s28]`.

**Enterlogue. NOW.** Everything that matters here can be scored deterministically; no model judge is needed.

| Stage | Measure |
| --- | --- |
| Transcription | Errors in quantities, names and amounts |
| Interpretation | Schema-valid rate; correctness per field (kind, party, product, quantity, unit price, paid, discount) |
| Resolution | Right record found; right record in the shortlist (Recall@k); wrong record auto-selected |
| Draft | Exact match before any editing |
| Clarification | Asked when needed; did not ask when not needed |
| Harm | **Wrong value presented without a warning**, per field. This is the number to drive down. |
| After review | Fields the user changed; wrong entries that still got posted |
| Operations | Tokens, calls, latency, denials |

BLEU `[15-2 s23]`-`[15-2 s25]`: **NO**. Enterlogue produces structured records and exact figures, not translations. RAGAS-style groundedness libraries `[16-2 s28]`: **NO**, they cost model calls to estimate what Enterlogue can check exactly.

### 11.3 Free production signal you already have

**Lecture.** Continuously evaluate; feed monitoring back into prompts and models `[16-2 s5]` `[16-2 s30]`.

**Enterlogue. NOW.** `ledger_revisions` keeps every draft version, so the difference between revision 1 and the posted revision shows exactly what the shopkeeper had to correct. Report correction rate per field and interpreter mode. Two cautions: revision 1 is the payload **after** Python resolution (see 12.3), and corrected sentences used for tuning must not later appear in a test set.

---

## 12. Security, guardrails, observability and versioning

### 12.1 Prompt injection and authority

**Lecture.** Untrusted content includes user input, retrieved documents, tool results and text in media. Delimiters and instructions help but are not a security boundary; permissions and argument validation live in application code `[15-2 s11]`. Authorisation is never delegated to the model `[16-2 s29]`. Retrieved text must never change privileges `[14-2 s15]`.

**Enterlogue. Already sound.** The model has no tools and no write path, its output is schema-checked and quote-checked, a human approves, and the database enforces tenant and role. A dedicated classifier being out of scope is consistent with the lectures, which rely on architecture rather than detection.
- **NOW.** Add adversarial cases to the tests: instructions inside an utterance, inside a transcript, and inside a product or customer name. `[16-2 s28]`
- **NOW if any model step ever sees catalogue names.** Treat them as data, cap their length, and accept back only IDs that were offered.

### 12.2 OWASP risks that apply

From the table on `[16-2 s29]`:

| Risk | State in Enterlogue |
| --- | --- |
| Prompt injection | Contained by no tools and human approval |
| Sensitive data disclosure | **Gap to decide.** Shopkeeper words, customer names included, go to Groq. Check Groq's data terms and tell the user `[16-2 s14]` (**verify** terms) |
| Excessive agency | Good. Keep every future tool read-only; keep writes behind explicit approval |
| Improper output handling | Good. Strict validation; SQL is rebuilt from a registry rather than executed as written |
| Supply chain | Lock files exist. **NOW:** dependency scanning in CI |
| Unauthorised retrieval | Row-level security and a reader role |
| Resource abuse | **Gap:** no per-shop model budget (10.4) and, from reading `main.py`, size limits but no per-user request rate limit |

The slide omits OWASP's misinformation entry (LLM09). For a ledger, a confidently wrong figure is the risk that matters most; section 11 covers it.

**LATER (Telegram).** One-time linking from a signed-in web session, confirmations bound to account, shop and draft, revocation. These come from the product scope and agree with `[16-2 s20]`. The Uber identity case `[16-2 s32]` is far beyond this size; the only transferable idea is that every action should record who caused it.

### 12.3 Observability and auditability

**Lecture.** Logs, metrics and traces; monitor health, performance, AI quality and cost; do not store raw prompts and documents indiscriminately `[16-2 s30]`. Log retrieved IDs next to the answer to separate retrieval from generation failures `[13-1 s5 notes]`. Log visible decisions, tool calls, observations and answers, not hidden reasoning `[14-2 s13 notes]`. LinkedIn separates rich development tracing from privacy-conscious production telemetry `[16-2 s33]`.

**Enterlogue.** Present: trace ID per workflow, redacted audit events with model, prompt hash, tokens, latency and entity and evidence IDs. Source words are deliberately kept out of that store. Drafts keep the original words and every revision.

**NOW. Close the reconstruction gap** (from reading the code):
- The model's raw extraction (mentions and source phrases) is discarded after resolution. A wrong draft cannot be attributed to the model or to Python.
- Question text and the interpreted plan are not stored anywhere. A wrong answer cannot be reconstructed from the audit.
- Which interpreter produced a draft (mode, model, prompt hash, code version) is only recoverable, in model mode, by joining the SQLite audit on trace ID.

Store these in tenant-scoped PostgreSQL tables with row-level security (a new migration), with a stated retention period, and keep the SQLite log free of text. This serves both the "auditable" requirement and the privacy advice: the sensitive text sits behind the same access control as the books.

Prometheus, Grafana, OpenTelemetry, Langfuse, LangSmith `[16-2 s30]` `[16-2 s34]`: **NO** for now. The notes say application logs may be enough for a small project `[16-2 s30 notes]`; hosted tracing would also send shop data out.

### 12.4 Version everything that changes behaviour

**Lecture.** A release records code, model, embedding model, prompt, knowledge base, agent workflow, tool schemas, guardrail settings and evaluation dataset. Change, evaluate, compare with the previous release, then deploy `[16-2 s31]`. Pin dated model versions where possible and watch deprecations `[16-2 s31 notes]`.

**Enterlogue. NOW.** A small manifest per release: commit, model ID, prompt and schema hash (already computed), interpreter mode, migration version, evaluation set version and its scores. Groq can retire a model; the gateway's allow-list is hard-coded, so check it against the account.

---

## 13. The research paper

Question: does giving a text-to-SQL model explicit graph paths beat giving it matching values alone, mainly on Roman Urdu? Arms: plain, value-aware, graph-guided.

### 13.1 What the lectures offer

**Baselines.**
- Begin with a strong hybrid baseline, then test the graph on a **clearly defined category of questions** where relationships matter; support the choice with retrieval and answer measurements `[14-2 s9]`. Their table calls single-fact retrieval "strong and cheap" without a graph.
- Compare any dynamic selection against a simpler fixed baseline `[15-1 s17]`.

**Controls.**
- Same dataset, model and settings across variants; store exact prompt, model ID, settings, inputs, outputs and scores `[15-2 s5]`.
- Vary one factor with model and test inputs held constant `[15-1 s18 notes]`.
- Keep test items out of prompts and examples; example order can change results `[15-1 s18]`.
- Temperature 0 is not determinism `[15-1 s13]`.
- Development, validation and test; define scoring rules before seeing outputs; report sample size and uncertainty `[15-2 s6]` `[15-2 s7]`.

**Metrics.**
- Measure retrieval, generation and end-to-end separately. A right answer after failed retrieval is a hidden defect `[14-2 s23]`.
- Precision@k, Recall@k, MRR, nDCG. Choose by task; Recall@k when all evidence is needed, MRR when one item suffices. Recall needs every relevant item labelled `[14-2 s24]`-`[14-2 s26]`.
- Correctness, faithfulness, answer relevance and citation support are different things `[14-2 s27]`.
- Deterministic checks first; calibrate any judge against humans; randomise order in pairwise judging `[15-2 s8]`.

**Cautions on the method itself.** Graph construction errors and wrong entity merges propagate `[14-2 s3]` `[14-2 s9 notes]`. An agreeing or executing query proves nothing; the supervisor's point about voting is consistent with the lecture's warning on correlated errors `[15-1 s21 notes]`.

The lectures do not teach ablation design or statistics (section 2).

### 13.2 What is wrong with the study as built

The first is the known weakness. The others come from reading the code (`research/__init__.py`, `registry.py`, `sql.py`, `generation.py`, `intent.py`, `pilot.py`) and are recommendations to check, not lecture claims.

**1. Paths are one step.** Each reporting view already carries `product_id` or `party_id`. There is nothing for a path to teach.

**2. The model cannot write a multi-step query.** The accepted SQL is one `SUM` over one view with fixed predicates. Joins are rejected.

**3. The rule parser gates the model.** `prepare()` runs the offline `analyze()` first. If the rules say clarify or unsupported, that result is forced whatever the model wrote. If the rules say ready, the model's SQL must match the query built from the rules' own reading.

Offline probe, with the model replaced by a stub that **always returns the correct SQL**, catalogue containing customer Aslam:

| Roman Urdu question | plain | value | graph |
| --- | --- | --- | --- |
| Aslam ka kitna udhaar baqi hai? | ready | ready | ready |
| Aslam ke zimme abhi kitni raqam hai? | unsupported | unsupported | unsupported |
| Aslam se ab tak kitni wasooli baqi hai? | unsupported | unsupported | unsupported |
| Aslam ne mujhe kitne paise dene hain? | unsupported | unsupported | unsupported |

On held-out wording the rules do not recognise, all three arms would score zero however good the model was. The comparison would measure the rule parser, with few or no discordant pairs. `refinement/retrieval.md` warns that a shared validator may mask retrieval failures; in the current code it does.

**4. The graph arm receives the rules' answer.** Each path includes the metric name and source view chosen by the rule parser. Value and plain arms do not get these. Any graph gain could come from that hint. When the rules match no metric, the path list is empty and graph equals value (visible in the probe: no paths sent for the three unrecognised sentences).

**5. Equivalent SQL is rejected.** The check compares a token signature with one template. `refinement/evaluation.md` says to accept semantically equivalent rewrites.

**6. A live run would mostly measure quota.** `pilot.py` calls the arms back to back with no waiting, and quota denials count as failed attempts. At 8,000 tokens per minute, expect many denials. The larger held-out run (576 generations) will not fit in one day's 200,000 tokens if calls average much above 350 tokens, which they will.

**7. Smaller points.** The arms use JSON mode, not strict schema. The plan has development and test sets but no separate validation set `[15-2 s6]`. Prompt length differs by arm (about 3,700, 3,800 and 4,300 bytes in the probe), so a byte-based quota hits the graph arm harder.

### 13.3 What to do about it

**Step 1: make the harness measure the model.**
- Score each model output against gold fixtures offline. Do not let the rule parser's reading decide success or override the disposition.
- Keep only safety checks in the shared guard: parses, read-only, allowed relations, tenant bound.
- Build paths for graph from candidates and the registry without a rule-chosen metric, or give every arm the same metric hint.
- Pace calls, retry after the stated wait, and mark quota failures as not attempted rather than wrong.

**Step 2: check there is headroom before authoring 48 families.** Run plain and value on development questions and classify each error: language understanding, entity linking, measure, date, join or grain, SQL form. Add an **oracle-path** arm that receives the correct path by hand. If value-arm errors are not join or grain errors, or the oracle path does not help, a graph cannot show a gain. Write the stopping rule down before looking.

**Step 3: choose, and agree the change with the supervisor.**

| Option | What changes | Judgement |
| --- | --- | --- |
| A. Keep the graph question, make paths matter | Query base records (events, lines, journal, allocations) and add questions needing two or more steps | Only way to test the original idea. Needs a wider SQL guard, reviewed reader grants and new gold data |
| B. Role and grain notes versus value, same views | Registry metadata only | Weak: the views are already single-grain, so little can go wrong |
| C. Test what helps Roman Urdu | Plain versus value, plus a normalisation or alias ablation. Graph exploratory or dropped | Cheapest, closest to the product's real failure, likely to have headroom |

For option A, questions where a path or grain choice can really be wrong (check each against the schema and the bookkeeping rules first):
- "Aslam ki aakhri payment kis bill par lagi?" (payment, allocation, invoice).
- "Aslam ke jo udhaar bill baqi hain un mein kya cheezein thin?" (party, open document, lines, product).
- "Jin gahakon ne is hafte cheeni li, un mein se kis ka udhaar baqi hai?" (joining sale lines to balances multiplies rows, the classic inflated-total trap).

Avoid questions the books cannot answer, such as which supplier's units a customer bought: moving-average stock does not track lots.

My recommendation: do step 1 and step 2, and expect to take option C unless the oracle arm shows a clear gain on option A questions.

### 13.4 Protocol to adopt (my recommendations on top of 13.1)

- **Stage metrics.** Entity candidates: Recall@k and MRR, identical for value and graph by construction, so report once. Paths: is the correct path offered, and how many wrong ones. SQL: semantically correct on discriminating fixtures. Answer: correct and complete, silently wrong, coverage, appropriate clarification.
- **Attribution.** Cross "context contained the right candidate and path" with "answer correct", the retrieval version of the faithfulness-by-correctness grid `[14-2 s27]`.
- **Ablations**, declared before the test set is opened: no candidates (plain); shortest foreign-key path instead of role and grain aware path; oracle path (development only); with and without normalisation.
- **Statistics.** With the planned 32 paired Roman Urdu intents, one intent is 3.1 points, and a two-sided exact McNemar test cannot reach p < 0.05 with fewer than 6 discordant pairs all in one direction. Plan to report counts and an interval, and say so if inconclusive.
- **Run variation.** Repeat a small subset to see how often the same prompt gives a different result, and report it.
- **Record** per call: prompt, model ID, settings, usage, raw output, parsed SQL, scores.
- **Isolation.** Freeze the code, alias snapshot and registry for the run, in the research package separated from the product (3.2).

---

## 14. Slide claims to treat with caution

| Where | Issue |
| --- | --- |
| `[15-2 s24]`-`[15-2 s25]` | **The BLEU worked example is wrong.** The candidate is "The cat sits on the mat" but the tokens scored are those of a different sentence ("the cat is on mat"), and the reference list drops "sitting". Correct BLEU-2 for the stated sentences is about 0.60, not 0.708 |
| `[14-2 s24]` | "MMR Mean Reciprocal Rank" should read MRR |
| `[15-2 s26]` | "Often only 500-1000 examples" to fine-tune a task: given with no evidence. Do not plan data volume on it |
| `[16-1 s32]` | "4 x 109" is a lost superscript (10^9). Training memory multipliers differ across `s10`, `s32` and `s35` |
| `[16-1 s21]` | The 86% LoRA saving is for one 512 x 64 matrix at rank 8, not for a whole model |
| `[16-2 s24]` | Example Compose file shares one `.env` with backend and database (see 3.4) |
| `[16-2 s32]`, `[16-2 s33]` | Company case studies are the lecturer's simplified reading of blog posts; not checked here |
| `[14-1 s16]` | The lost-in-the-middle curve is a sketch, not data (the slide says so) |
| Many | Numbers, rankings and dashboards are labelled illustrative or synthetic by the slides themselves, including rerank scores, latency panels and "85 percent" acceptance targets `[16-2 s28 notes]`. Do not reuse them as benchmarks |
| `[14-2 s1]`, `[14-1 s22]` | Title promises prompt engineering that the deck does not contain; Self-RAG and CRAG are named but not taught |

Most other claims are carefully hedged. The grounded-generation, security and workflow-versus-agent slides are sound.

---

## 15. Prioritised checklist

### First, before changing the language design
- [ ] Get a free-tier key; confirm model names, limits, strict schema support and data terms.
- [ ] Log actual tokens against the byte-based reservation on real sentences.
- [ ] Build the entry and question evaluation sets with development, validation and frozen test parts.
- [ ] Score the current offline and model paths with the metrics in 11.2.
- [ ] Persist raw extraction, question text and plan, and interpreter version, tenant-scoped.
- [ ] Add CI: tests, build, offline pilot, dependency scan.

### During the build
- [ ] One call per turn; add a second only for a measured failure.
- [ ] One shared name resolver with ranked suggestions; never auto-select a fuzzy match.
- [ ] Alias history, duplicate warnings, retire and merge for catalogue records.
- [ ] Code-driven clarification that keeps every other field.
- [ ] Check spelled numbers deterministically, or flag them on the card.
- [ ] Each new transaction kind: own schema, own validator, own evaluation cases.
- [ ] Show who, measure and period with every answer; page the evidence.
- [ ] Report correction rate per field from draft revisions.
- [ ] Release manifest; re-evaluate on any prompt, schema or model change.
- [ ] Injection tests through text, transcript and catalogue names.

### Before real shops use it
- [ ] Per-shop model allowance and request rate limit.
- [ ] Tell users what leaves the machine.
- [ ] Backups with a rehearsed restore; readiness check; recovery notes.
- [ ] Telegram: single-use linking, bound confirmations, duplicate delivery handled, web works without the bot.
- [ ] Single-host packaging with secrets only where needed.

### Research, before any live run
- [ ] Separate the research code from the product's Ask.
- [ ] Remove the rule parser's gate and the metric hint from paths.
- [ ] Add pacing and quota-aware accounting.
- [ ] Run the headroom check and oracle-path arm; then pick option A or C with the supervisor.

### Deliberately not doing
Vector database, dense embeddings (until misses prove semantic), GraphRAG, graph database, cross-encoder reranking, multimodal retrieval, fine-tuning or RLHF, self-hosted GPU serving, chain-of-thought and self-consistency, DSPy, model judges, response streaming, Kubernetes, hosted tracing, canary releases.

---

## 16. Deck map

| Deck | Slides | Content | Used mostly in |
| --- | ---: | --- | --- |
| 13-1 | 7 | RAG introduction | 7 |
| 13-2 | 26 | Knowledge engineering, embeddings, vector search, grounded prompt. Repeats parts of 13-1 | 7 |
| 14-1 | 25 | Indexes, hybrid retrieval, reranking, RAG pipeline; slides 21-25 begin advanced and adaptive RAG | 6, 7 |
| 14-2 | 27 | Knowledge graphs, GraphRAG, agentic RAG, multimodal, RAG evaluation | 6, 8, 11, 13 |
| 15-1 | 30 | Model settings, prompting, few-shot, reasoning, structured output | 4, 5 |
| 15-2 | 33 | Slides 1-12: multimodal prompting, evaluation, injection, context. Slides 13-33: lifecycle, BLEU, fine-tuning | 9, 11, 12 |
| 16-1 | 43 | Slides 1-29 fine-tuning and PEFT (overlaps 15-2); 30-36 memory and quantisation; 37-42 repeat 16-2 slides 1-6 | 10 |
| 16-2 | 38 | Serving, integration, packaging, deployment, testing, security, LLMOps | 3, 10, 12 |
