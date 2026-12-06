# Start here

Read [docs/Current_Status_4_December_2026.md](docs/Current_Status_4_December_2026.md) before doing any work: its "Start here" section says which plan and documents your task needs. The plan is [QWIKLOG_BUILD_PLAN.md](QWIKLOG_BUILD_PLAN.md); per-phase steps are in `docs/implementation/phases/`.

Until submission, [the submission plan](NEW_PROPOSED_CUT_DOWN_PLAN.md) governs and overrides the phase plans.

# Standing rules

The full list and reasons are in section 2 of the status page.

- No code interprets the user's language. Model steps read words; code checks shapes and computes.
- Do not add fallbacks by default. Report every one you add, keep or find, and record it in the fallback register (build plan, section 3).
- Zero spend. Tests and CI never call Groq. Ask your user before any live model run.
- Never edit an applied migration. Never commit or print `.env` or a key.
- Frontend work: read `apps/web/AGENTS.md` first.

# Git authorship

Every commit created or pushed from this workspace must have a single author.
Never add a `Co-authored-by:` trailer or any other co-author credit to a commit.
Before pushing, check every outgoing commit and stop if any credits a co-author.
