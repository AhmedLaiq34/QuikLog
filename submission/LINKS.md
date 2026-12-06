# QuikLog links

- **GitHub repository (public):** https://github.com/AhmedLaiq34/QuikLog
  - Collaborators: AhmedLaiq34, SyedAshherMajid, Harris-05. The repository is public, so the instructor can read it without an invite.
- **Deployed product:** https://auction-consultants-signatures-cleared.trycloudflare.com
  - This is a temporary Cloudflare quick tunnel hosted on a team laptop. It was live on 6 December 2026, 21:15 PKT. It works only while that laptop and the stack keep running, and the URL changes on every restart. If it is down, ask the team for the current link, or run the product locally as below.
  - To run it locally: `python3 scripts/configure.py && docker compose up -d --wait`, then open https://localhost:8443
- **Research paper source in the repository:** `paper/main.tex` (IEEEtran) and `paper/build.py`
- **Reproducibility package in the repository:** `research/study/README.md`
- **Evaluation datasets in the repository:**
  - `evals/entry/dev.jsonl`
  - `evals/ask/dev.jsonl` and `evals/ask/hostile.jsonl`
  - `evals/ask/fixture/`
- **Saved model replies (experiment logs):** `evals/replies/study/`
- **CI pipeline:** https://github.com/AhmedLaiq34/QuikLog/actions
