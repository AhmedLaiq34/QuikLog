# RU-ShopSQL development pilot

From the repository root, run the pilot with the project virtual environment.

```bash
PYTHONPATH=services/api .venv/bin/python -m research.pilot
PYTHONPATH=services/api .venv/bin/python -m research.pilot --output /tmp/qwiklog-dev-run.jsonl
```

The default is a deterministic regression check of the harness: no model is called. It uses the experiment's own copy of the rule interpreter, which is not part of the product. The second command creates a new JSONL file with one record per attempted generation. Each record contains the arm input, generation and validation trace, bound query, displayed answers, fixture-specific expectations and differences. The command prints denominators and agreement counts by family, arm, form and answerability. It exits with a nonzero status after completing a run with discrepancies or failed attempts.

For live calls, configure a Groq Free Plan key with `GROQ_API_KEY` and set `QWIKLOG_GROQ_FREE_PLAN_CONFIRMED=1` in the pilot's environment. `QWIKLOG_GROQ_MODEL` defaults to `qwen/qwen3.8-27b`. Live calls count against the research allowance, `QWIKLOG_RESEARCH_DAILY_TOKENS` (50,000 a day unless raised), so they cannot use up a shop's quota. The three arms use the same model and local quota gateway. Run the app and pilot from the repository root or configure the same absolute `QWIKLOG_GATEWAY_DB` in both processes. Configure the local request and token ceilings for your actual organization. A full run attempts 144 generations. Quota denials count as failed attempts; inspect them before interpreting the scores. Provider token usage is included when available. [Groq limits](https://console.groq.com/docs/rate-limits)

```bash
PYTHONPATH=services/api .venv/bin/python -m research.pilot --mode model --output /tmp/qwiklog-dev-model.jsonl
```

## What the score counts

[The manifest](manifest.py) freezes 12 fictional intent families, four language variants, the Asia/Karachi business date of 27 November 2026 and half-open scoring windows. Each English, Roman Urdu, Urdu-script and code-mixed question goes to plain, value and graph conditions. Each prepared decision runs against both local, read-only SQLite projections. Production uses PostgreSQL.

[The fixtures](fixtures.py) include a discounted sale, partial payment, two similarly named customers, overlapping tea aliases, repeated SKU lines and sales on both sides of date cutoffs. Three additional sales change each numeric answer in the second snapshot. Gold SQL grouped by event must agree with the receipt arithmetic before generation begins. The answer checks cover the displayed figure, entity, unit, period, source measure, event references and dates. A zero flow without entries must disclose the empty result. Clarifications must name competing options, and a partial stock answer must explain the unknown delivery date.

The split and its variants are development material. Offline results exercise the shared rule-based interpreter with three distinct prompt constructions. Independent bilingual reconstruction, human semantic adjudication, reviewer minutes and measured live inference costs remain pending. [Evaluation protocol](../refinement/evaluation.md)

A separate local transport check ran one Roman Urdu balance question through all three arms with Qwen2.5-0.5B-Instruct Q4_K_M. The server returned three model outputs. All failed candidate validation, so the service withheld the balance in each arm. The research log includes the pinned model, token counts, timing and output details. [Local model transport check](#local-model-transport-check-27-november-2026)

## Recorded runs

The [offline development summary](results/dev-pilot-1-offline.json) records the denominators, fixture checks and per-arm counts from the initial implementation. A separate local Qwen transport check exercised one Roman Urdu family through all three arms. Each model output failed validation before a balance could be shown. [Observed candidates, settings and timings](#local-model-transport-check-27-november-2026)

## Local model transport check (27 November 2026)

The research lead ran development family `b1` once per arm through the production chat-completions adapter. The fixed Roman Urdu question was “Abhi Aslam Khan ka kitna udhaar baqi hai?” The two synthetic snapshots give Aslam Khan balances of PKR 1,150 and PKR 2,200 through 27 November. Each call supplied the same question and model settings. Scoring used the same generated response on both snapshots.

| Arm | Prompt tokens (cached) | Output tokens | Preparation and generation | Observed response |
| --- | ---: | ---: | ---: | --- |
| Plain | 809 (0) | 512 | 18.36 s | Copied schema and metric definitions until the output limit. The JSON was incomplete. |
| Value-aware | 968 (310) | 63 | 4.89 s | Returned a JSON object naming Aslam Khan, with a sale-line grain and sold-product role. It omitted the action and SQL. |
| Graph-guided | 1,269 (814) | 512 | 18.06 s | Copied the candidate list and metric registry until the output limit. The JSON was incomplete. |

All three HTTP requests returned model text and usage. The adapter rejected all three outputs as invalid candidates before executing SQL. The user saw an unsupported response with an explanation of the generation failure on all six fixture interpretations. No balance was displayed. This one-family transport check used 3,046 prompt tokens and 1,087 completion tokens with zero paid API calls. Local compute cost was unmeasured. The 144-attempt deterministic pilot above is a separate run.

The Linux x86-64 CPU server was llama.cpp build 12815, commit `2a8bf0f59`. The weights were Qwen2.5-0.5B-Instruct Q4_K_M, repository revision `9217f5db79a29953eb74d5343926648285ec7e67`, 491,400,032 bytes with SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. The binary archive SHA-256 was `026ecc42e2b8ba93c5d0508a9715f0921aea89a88df6d75eb17831af0ef250e1`. Both matched publisher metadata. [Pinned weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) · [llama.cpp build](https://github.com/ggml-org/llama.cpp/releases/tag/b12815)

The temporary server ran with `--host 127.0.0.1 --port 39381 --alias Qwen2.5-0.5B-Instruct-Q4_K_M -c 4096 -t 6 --parallel 1`. The adapter used the loopback `/v1` URL, temperature zero and a 512-token output cap. For each arm in plain, value, graph order the lead called `prepare(question, CATALOG, AS_OF, arm, mode="model")` and then `run_prepared` on each snapshot. The server stopped after the third call. The full live pilot and independent review remain pending.
