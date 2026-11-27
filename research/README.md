# RU-ShopSQL development pilot

From the repository root, run the pilot with the project virtual environment.

```bash
PYTHONPATH=services/api .venv/bin/python -m research.pilot
PYTHONPATH=services/api .venv/bin/python -m research.pilot --output /tmp/qwiklog-dev-run.jsonl
```

The default uses the deterministic question service. The second command creates a new JSONL file with one record per attempted generation. Each record contains the arm input, generation and validation trace, bound query, displayed answers, fixture-specific expectations and differences. The command prints denominators and agreement counts by family, arm, form and answerability. It exits with a nonzero status after completing a run with discrepancies or failed attempts.

For live calls, configure `QWIKLOG_QUERY_MODEL` and `QWIKLOG_QUERY_API_KEY` in the environment, then run the following command. `QWIKLOG_QUERY_BASE_URL` optionally selects a compatible provider. A full live run requests 144 single candidates. The provider supplies observed token counts. For straight input/output pricing, set both `QWIKLOG_QUERY_INPUT_USD_PER_MILLION` and `QWIKLOG_QUERY_OUTPUT_USD_PER_MILLION` to the chosen model's rates. Estimates cover attempts with both token counts. Missing prices leave costs unmeasured.

```bash
PYTHONPATH=services/api .venv/bin/python -m research.pilot --mode model --output /tmp/qwiklog-dev-model.jsonl
```

## What the score counts

[The manifest](manifest.py) freezes 12 fictional intent families, four language variants, the Asia/Karachi business date of 27 November 2026 and half-open scoring windows. Each English, Roman Urdu, Urdu-script and code-mixed question goes to plain, value and graph conditions. Each prepared decision runs against both local, read-only SQLite projections. Production uses PostgreSQL.

[The fixtures](fixtures.py) include a discounted sale, partial payment, two similarly named customers, overlapping tea aliases, repeated SKU lines and sales on both sides of date cutoffs. Three additional sales change each numeric answer in the second snapshot. Gold SQL grouped by event must agree with the receipt arithmetic before generation begins. The answer checks cover the displayed figure, entity, unit, period, source measure, event references and dates. A zero flow without entries must disclose the empty result. Clarifications must name competing options, and a partial stock answer must explain the unknown delivery date.

The split and its variants are development material. Offline results exercise the shared rule-based interpreter with three distinct prompt constructions. Independent bilingual reconstruction, human semantic adjudication, reviewer minutes and measured live inference costs remain pending. [Evaluation protocol](../refinement/evaluation.md)

A separate local transport check ran one Roman Urdu balance question through all three arms with Qwen2.5-0.5B-Instruct Q4_K_M. The server returned three model outputs. All failed candidate validation, so the service withheld the balance in each arm. The research log includes the pinned model, token counts, timing and output details. [Local model transport check](../docs/implementation/teams/research.md#local-model-transport-check-27-november-2026)

## Recorded runs

The [offline development summary](results/dev-pilot-1-offline.json) records the denominators, fixture checks and per-arm counts from the initial implementation. A separate local Qwen transport check exercised one Roman Urdu family through all three arms. Each model output failed validation before a balance could be shown. [Observed candidates, settings and timings](../docs/implementation/teams/research.md#local-model-transport-check-27-november-2026)
