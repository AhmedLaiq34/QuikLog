> **Stale, marked 2 December 2026.** Written 27 November 2026; newer changes have since made it out of date. It is a stream report from the first increment, before Phase 0, the Groq gateway, the removal of offline mode and the entry graph. For the current state, see [the build plan](../../../QWIKLOG_BUILD_PLAN.md).

# Research team implementation log

## 27 November 2026 · Assignment and contracts

| Owner | Responsibility |
| --- | --- |
| Research lead (`/root/research`) | Own `services/api/qwiklog/research/` and integrate bounded generation, validation and dated answers. |
| Retrieval worker (`/root/research/retrieval`) | Resolve question terms and share the same candidates between the value and graph arms. |
| Pilot worker (`/root/research/pilot`) | Build the development harness under `research/` for 12 families, four language forms and three arms. |
| Research logger (`/root/research/logger`) | Check the evidence for team updates, maintain this log, and relay outcomes to the lead and master logger. |

The [implementation plan](../PLAN.md) assigns the question service a separately authorized read-only connection. An answered numeric question must carry dated evidence from tenant-scoped posting views. The orchestrator and research lead agreed to identify the deterministic development mode in both the interface and pilot artifacts. Golds stay outside prompts. Real model calls and independent bilingual review remain separate milestones.

### Design decisions

| Owner | Decision and verification target |
| --- | --- |
| Research lead | Derive the expected metric, grain, source view, tenant, entity and date window independently from the question. Execute canonical parameterized SQL only after the candidate passes these checks. Retrieve dated event evidence using the same predicates. |
| Research lead and platform | Give the plain arm a documented name-filter path through `report_product_terms` and `report_customer_terms`. These security-invoker views expose shop, entity ID and active name or alias. A term must resolve uniquely to the expected entity. The reader transaction has a five-second query timeout. |
| Research lead and pilot worker | Freeze the generator across arms. `prepare` produces one candidate and `run_prepared` replays it on the pilot snapshots. The offline generator compiles rules, so its output measures the software path only. |

### Pilot inventory

The research logger checked [`research/manifest.py`](../../../research/manifest.py) with Python 3. The manifest contains 12 distinct family IDs and 48 distinct utterances, one per family in English, Roman Urdu, Urdu script and code-mixed form. The three arms give 144 scheduled attempts. The expected family statuses are eight answered, two clarifications, one partial and one unsupported. These counts describe fixture coverage.

### Verification

| Owner | Check | Observed result |
| --- | --- | --- |
| Pilot worker and research logger | `.venv/bin/python -m research.pilot --mode offline` against the two synthetic snapshots in `research/fixtures.py` | All 144 attempts matched expectations on both snapshots, yielding 288 fixture interpretations and zero fixture errors. Each arm matched 48/48 attempts, and each language form matched 36/36. The expected statuses covered 96 answered, 24 clarification, 12 partial and 12 unsupported attempts. |
| Research lead and research logger | `.venv/bin/python -m pytest -q tests/research/test_query.py` | 25 tests passed. They cover SQL and binding checks, equality of candidate context, a mocked provider response and a missing-credential response. |
| Research lead | Read-only checks on the PostgreSQL 16 demo shop, with the clock fixed to 27 November | Zero bottles on hand, zero sold that day and a PKR 0.00 balance for Aslam. The plain-arm term lookup also returned zero. This check used the empty posted history. |
| Retrieval worker | `PYTHONPATH=services/api:. .venv/bin/python -m pytest -q tests/research/test_intent.py` | 37 tests passed at worker closeout. `intent.py` and `registry.py` restrict quantity to a SKU, customer debt to a debtor and date windows to the requested flow or closing date. Ambiguous aliases and fuzzy spelling require a choice. The graph arm adds role-compatible, shop-qualified paths to the same ranked values. |
| Research lead and research logger | `.venv/bin/python -m pytest -q tests/research` | Final suite passed all 69 tests, including a regression for tenant-scoped aggregates with capped event references. The logger reproduced the 69 passes with pytest caching disabled. The portable pilot uses read-only SQLite projections of the reporting views. Its [instructions](../../../research/README.md) cover fixture arithmetic, the two-snapshot comparison and provider configuration. |

The pilot worker ran `.venv/bin/pytest -q tests/research/test_pilot.py` and recorded six passes. Changes between the snapshots include yesterday’s rice sales rising from zero to three bags, Aslam Khan’s receivable rising from PKR 1,150 to PKR 2,200 and discounted tea sales increasing from PKR 590 to PKR 890.

The pilot worker supplied AI-drafted forms and fictional receipts. The deterministic development run consumed zero model calls. Independent bilingual equivalence checks, prediction adjudication and live model cost and quality measurements remain open.

### Local model transport check, 27 November 2026

The research lead ran development family `b1` once per arm through the production chat-completions adapter. The fixed Roman Urdu question was “Abhi Aslam Khan ka kitna udhaar baqi hai?” The two synthetic snapshots give Aslam Khan balances of PKR 1,150 and PKR 2,200 through 27 November. Each call supplied the same question and model settings. Scoring used the same generated response on both snapshots.

| Arm | Prompt tokens (cached) | Output tokens | Preparation and generation | Observed response |
| --- | ---: | ---: | ---: | --- |
| Plain | 809 (0) | 512 | 18.36 s | Copied schema and metric definitions until the output limit. The JSON was incomplete. |
| Value-aware | 968 (310) | 63 | 4.89 s | Returned a JSON object naming Aslam Khan, with a sale-line grain and sold-product role. It omitted the action and SQL. |
| Graph-guided | 1,269 (814) | 512 | 18.06 s | Copied the candidate list and metric registry until the output limit. The JSON was incomplete. |

All three HTTP requests returned model text and usage. The adapter rejected all three outputs as invalid candidates before executing SQL. The user saw an unsupported response with an explanation of the generation failure on all six fixture interpretations. No balance was displayed. This one-family transport check used 3,046 prompt tokens and 1,087 completion tokens with zero paid API calls. Local compute cost was unmeasured. The 144-attempt deterministic pilot above is a separate run.

The Linux x86-64 CPU server was llama.cpp build 12815, commit `2a8bf0f59`. The weights were Qwen2.5-0.5B-Instruct Q4_K_M, repository revision `9217f5db79a29953eb74d5343926648285ec7e67`, 491,400,032 bytes with SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. The binary archive SHA-256 was `026ecc42e2b8ba93c5d0508a9715f0921aea89a88df6d75eb17831af0ef250e1`. Both matched publisher metadata. [Pinned weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) · [llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b12815)

The temporary server ran with `--host 127.0.0.1 --port 39381 --alias Qwen2.5-0.5B-Instruct-Q4_K_M -c 4096 -t 6 --parallel 1`. The adapter used the loopback `/v1` URL, temperature zero and a 512-token output cap. For each arm in plain, value, graph order the lead called `prepare(question, CATALOG, AS_OF, arm, mode="model")` and then `run_prepared` on each snapshot. The server stopped after the third call. The full live pilot and independent review remain pending.
