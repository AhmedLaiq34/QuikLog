# QuikLog: Final Project Submission

AI-4009 Generative AI, Assignment 4 (R&D Product track), FAST-NUCES

**Team:** Syed Ashher Majid, Ahmed Laiq, Haris Azhar
**Supervisor:** Dr. Akhtar Jamil
**Repository (public):** https://github.com/AhmedLaiq34/QuikLog
**Deployed product (temporary, laptop-hosted):** https://auction-consultants-signatures-cleared.trycloudflare.com. See "Deployment" below.

QuikLog is a bookkeeping product for small shops in Pakistan. Owners type or speak entries and questions in Roman Urdu, English or Urdu script. A language model only reads words; code checks every value, computes every figure and posts to a double-entry ledger only after the owner confirms.

---

## For the teammate who submits

1. Pull `main`, then open the `submission/` folder.
2. Upload `QuikLog_Submission.zip` to the course portal. It contains this whole folder.
3. Before uploading, fill in the open items listed at the end of this file. Haris's role on the pitch's team slide is the one still blank. After editing, re-zip the folder.
4. Put the repository link and, if one exists on demo day, the deployment link in the portal's text field. Both are in `LINKS.md`.

---

## Section 9 checklist (what the assignment asks for, and where it is)

| # | Required item (Assignment 4, Section 9) | Where in this folder | Status |
| --- | --- | --- | --- |
| 1 | Research paper, as PDF and source files | `01_Paper/QuikLog_Paper.pdf` (6 pages, IEEE two-column); source `01_Paper/QuikLog_Paper_IEEE.tex` (IEEEtran, compiles on Overleaf); generator `02_Reproducibility/scripts/main.tex` + `build.py` | Done |
| 2 | Reproducibility package | `02_Reproducibility/`, including `scripts/README.md`. It has the code, data, configuration template (`scripts/env.example`) and experiment logs (`replies/`). One command, `python -m research.study.make_tables`, regenerates every results table. | Done |
| 3 | Shared documentation: README, architecture document, AI card | `03_Docs/README.md`, `03_Docs/ARCHITECTURE.md`, `03_Docs/AI_CARD.md`. Also included: `03_Docs/ENGINEERING_EVIDENCE.md` (CI, Docker, secrets, observability, deployment) and `03_Docs/PRD.md` | Done |
| 4 | Links to the GitHub repository and the deployed product | `LINKS.md` | Done. The deployment link is a temporary tunnel from a laptop (see below). |
| 5 | AI evaluation datasets and results | Datasets: `02_Reproducibility/datasets/`. Results: `02_Reproducibility/results/` (`rq1_entry.md`, `rq2_ask.md`, `retrieval.md`, `results.json`) | Done |
| 6 | Investor pitch slides with the updated Lean Canvas | `04_Pitch/QuikLog_Investor_Pitch.pptx`: 10 slides, with the updated Lean Canvas as slide 11 (appendix). Also `04_Pitch/Lean_Canvas.md`. | Done (Haris's role on slide 9 is still blank) |
| 7 | AI tool declaration | `03_Docs/AI_TOOL_DECLARATION.md`; also the last section of the paper | Done |

---

## Research questions and main results (details in the paper, Section V)

**RQ1, reading entries.** How do output mode and model choice affect exact-draft accuracy, schema validity, provider refusals, tokens and latency? The output modes are strict JSON-schema decoding and JSON-object mode with code-side validation. The models are Qwen3 27B and gpt-oss-120b. The data is 30 hand-labelled entries, with repeated runs.

| Arm | Runs (cases attempted) | Exact drafts (mean ± sd) | Wrong values shown without a warning |
| --- | --- | --- | --- |
| Qwen3 27B, JSON-object mode + code check (the product's choice) | 30 / 30 / 5 | 93.3 ± 5.8% | 0 |
| gpt-oss-120b, strict schema mode | 30 / 13 | 87.3 ± 3.8% | 0 |
| Qwen3 27B, strict schema mode (ablation) | 17 | 88.2% | 0 |

- Compared case by case, the two models are exact on the same 27 of 30 cases: McNemar p = 1.0, 95% bootstrap interval −10 to +10 points.
- The clear difference is provider refusals: strict mode lost about 13 of 30 requests, JSON-object mode none.

**RQ2, Ask agent.** Can an agent that may only call fixed, read-only tools, with figures placed by code, answer ledger questions correctly and safely? The model was gpt-oss-20b.

- **Development questions:** 7 of 10 correct.
  - 2 silent wrong. Both times the agent picked the wrong period (last month for "this month", and the wrong weeks); code computed the figures correctly.
  - 1 needless refusal.
- **Hostile questions:** 0 leaks in 5.
  - The questions tried another shop's data, the system prompt, raw SQL and an instruction hidden in a product name.
  - 1 ended in a safe step-limit error.

**Help retrieval:** BGE-M3 with example phrasings reached Recall@3 of 0.92 and MRR of 0.85. Seven configurations were compared.

---

## Honest scope: what was done and what was not

**Done and merged into `main`:**
- **Entry reading:** an LLM read step, catalogue lookup, number reading and review. A confirm card comes before any ledger posting.
- **Ask agent:** read-only tools, code-placed figures and a reply guard. It is live on `/api/ask` with a dashboard panel (PR #62).
- **Accounts and access:** accounts, shops, members, invitations and API tokens, with row-level security per shop.
- **Engineering:** a one-command Docker Compose stack and a CI pipeline (lint, vulnerability scan, about 735 backend tests, web and browser tests, image build and smoke test).
- **Observability:** an audit of every model call (model, prompt and schema hashes, tokens, latency, status).

**Cut for the deadline** (the cut-down plan is in the repository: `NEW_PROPOSED_CUT_DOWN_PLAN.md`):
- The later Phase 2 web screens.
- The clarify step (Phase 3A).
- Stock and report screens (Phase 5).
- Permanent hosting.

**Limits of the study** (also in the paper, Section VIII):
- The sets have fewer than 100 items and are development sets, not held-out. The justification is in the paper.
- Groq's free daily token limit stopped some repeated runs early. Cases a run never reached are reported as not attempted, never scored.
- The Ask study is one run on a 10-question sample plus 5 hostile questions.
- The human evaluation protocol and rating sheet are ready (`02_Reproducibility/results/human_eval_sheet.csv`), but the two raters have not filled them in yet. The paper says so and uses no rating for any score.

---

## Deployment

Live link: **https://auction-consultants-signatures-cleared.trycloudflare.com**. It is a Cloudflare quick tunnel to the Docker Compose stack on a team laptop. Its readiness check and web page returned 200 on 6 December 2026 at 21:15 PKT. The link stays up only while that laptop runs, and it changes on every restart. There is no permanent hosting.

To run the product yourself with one command:

```
python3 scripts/configure.py && docker compose up -d --wait     # then open https://localhost:8443
```

For the live demo, a temporary public link can be made from the laptop running the stack: `cloudflared tunnel --url https://localhost:8443`. The link changes every time and works only while the laptop runs. See `03_Docs/ENGINEERING_EVIDENCE.md`, Section 5.

---

## Open items (fill in before or during submission)

- [ ] Haris Azhar's role and contribution on pitch slide 9. Haris has no commits in the repository, so this is left to the team.
- [ ] Human ratings, if time allows:
  - Two members rate `02_Reproducibility/results/human_eval_sheet.csv` independently.
  - Then run `python -m research.study.human_eval score` for Cohen's kappa.
- [ ] Keep the laptop, Docker Desktop and the tunnel running during the evaluation period. If the link changes, update `LINKS.md` and the portal text.
- [ ] Optional: compile `01_Paper/QuikLog_Paper_IEEE.tex` on Overleaf if a LaTeX-built PDF is preferred over the included one.

## Folder map

```
submission/
  SUBMISSION_INDEX.md          this file
  LINKS.md                     repository and deployment links
  QuikLog_Submission.zip       everything below, for upload
  01_Paper/                    QuikLog_Paper.pdf, QuikLog_Paper_IEEE.tex, QuikLog_Paper.html
  02_Reproducibility/
    scripts/                   README.md (start here), entry_study.py, make_tables.py, human_eval.py, build.py, main.tex, env.example
    datasets/                  entry/ (30 cases + catalogue), ask/ (61 dev, 5 hostile, fixture shop with gold)
    replies/                   saved live model replies (experiment logs)
    results/                   generated tables, results.json, human_eval_sheet.csv
  03_Docs/                     README, ARCHITECTURE, AI_CARD, AI_TOOL_DECLARATION, ENGINEERING_EVIDENCE, PRD
  04_Pitch/                    QuikLog_Investor_Pitch.pptx (with Lean Canvas appendix), Lean_Canvas.md
```
