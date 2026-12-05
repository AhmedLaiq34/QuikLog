# Ask lab (tracked copy)

This is the Ask design lab of 3 December 2026, copied on 4 December 2026 from the git-ignored `.local/ask-lab/` so the repository is self-contained for anyone who clones it. `README.md` is the original lab README, unchanged.

It is evidence and a prototype, not product code. Build plan section 11 task 4.0 ports it into `evals/ask/`.

## Set up

Give the lab its own virtual environment inside this folder (nothing global): CPU-only torch, sentence-transformers, rank-bm25, sqlglot, plus psycopg and httpx. The scripts find files relative to themselves (`HERE`), so they work from `evals/ask/lab/`. The original README, docstrings and comments say `.local/ask-lab/` and `../../.env`; read those as `evals/ask/lab/` and the repository's `.env` (`../../../.env` from here). `seed.py` and `gold.py` also need the local Postgres cluster (`QWIKLOG_MIGRATOR_DSN`) and the app in `services/api`; `seed.py` writes `shop.json` (it holds a local lab shop token, so it is not tracked).

Offline, no model calls: `.venv/bin/python checks.py` and `.venv/bin/python score.py -v` (re-scores the saved replies in `runs/`).

## Live runs

The lab calls Groq only when `ASKLAB_MODE=live ASKLAB_LIVE=yes` are both set (and `GROQ_API_KEY_2` is in the environment). Without them nothing is sent. Live runs need the owner's go-ahead (free tier only).

## Left out

`.venv/`, `.uv-cache/`, `.hf-cache/` (embedding models), `__pycache__/`, `seed-gateway.sqlite3`, all `*.log` files (including `install.log`), and `shop.json` (credential). `runs/` was copied in full apart from its logs.
