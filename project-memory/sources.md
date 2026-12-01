> **Stale, marked 2 December 2026.** Written 27 November 2026, last updated 28 November 2026; newer changes have since made it out of date. It summarises the initial proposal. The design has since changed: the refined proposal, no offline mode, and a LangGraph entry pipeline with a review step. For the current state, see [the refined proposal](../docs/proposals/Qwiklog_Refined_Proposal.md) and [the build plan](../QWIKLOG_BUILD_PLAN.md).

# Source guide and open decisions

The primary source is the eight-page FAST-NUCES approval request, *A Voice-First Roman Urdu Generative-AI Agent for Small-Retail Bookkeeping with Graph-Guided, Reliable Question Answering over Business Data*. The project name in the document is **Qwiklog**. These notes capture the copy reviewed on 2026-11-25. Its SHA-256 digest is `df1addb442d831b2bb56dfdb5fb24522deb0b4d20af7c7cd184b4dee1e931376`. [Original PDF](../docs/proposals/Qwiklog_Initial_Proposal.pdf)

## Page map

| Page | Look here for |
| --- | --- |
| [1](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=1) | Table 1 project identity, §1 problem and market context, §2 users, start of Table 2 on alternatives |
| [2](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=2) | Remaining alternatives and differentiators, Table 3 features F1–F10, start of Table 4 components G1–G3 |
| [3](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3) | Components G4–G12, §4.1 retrieval, §4.2 fine-tuning, §4.3 five typed tools and confirmation |
| [4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=4) | Table 5 AI/code responsibilities, Table 6 data and integrations, privacy, §6 architecture and deployment outline |
| [5](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=5) | Figure 1 architecture and stores, §7.1 research gap |
| [6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6) | RQ1–RQ4, Table 7 conditions R0–R4, ablations, Figure 2 ordered record/ask/offline training paths |
| [7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7) | §7.4 evaluation, §7.5 hypotheses, contributions and venue, §8 safety, follow-on work, references [R1]–[R10] |
| [8](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=8) | References [R11]–[R20] and market/product sources [M1]–[M6] |

## Rationale cited by the proposal

The authors motivate the work with reported accuracy losses of 20–30% under synonym substitution [R3], degradation when column mentions disappear [R4], and losses averaging 14.0% and reaching 50.7% under wording or value perturbations [R5]. They cite a 6.1% drop across seven languages [R6] and a 9.0-point drop for Indian languages including Hinglish [R7]. They report that standard methods answer at most 20% of TAG benchmark queries [R11]. These figures describe prior work. Qwiklog’s own results are to be measured. [§1, p. 1](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=1) · [§7.1, p. 5](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=5)

The proposed gap combines nonstandard spelling and scripts, business database joins and aggregates, user vocabulary that persists across queries, and knowing when to abstain. The initial proposal claims a gap in published Roman Urdu / Urdu business-data benchmarks. Its market case cites SMEs as over 90% of Pakistani businesses [M1], smartphone usage at 71.6% [M2], and 204.7 million mobile subscriptions [M3]. Its ledger adoption examples cite over 100,000 Easy Khata merchants after launch [M4] and over 50,000 DigiKhata small businesses in a 2021 report [M5]. The AI bookkeeping comparisons draw on vendors’ own descriptions [M6]. These are attributed background claims from the proposal. [§§1–2, pp. 1–2](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=1) · [Market sources, p. 8](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=8)

## Literature lookup

Use the original bibliography for full author, title and venue details. The bracketed IDs here reproduce the proposal’s citation scheme. [References, pp. 7–8](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7)

| Topic | Proposal references |
| --- | --- |
| Foundational datasets and schema linking | [R1] Spider, [R2] RAT-SQL |
| Wording and schema robustness | [R3] synonym substitution, [R4] structure-grounded pretraining, [R5] Dr.Spider |
| Multilingual comparisons | [R6] MultiSpider, [R7] IndicDB |
| Examples, values and graph context | [R8] DAIL-SQL, [R9] CHESS, [R10] SchemaGraphSQL, [R18] DCG-SQL |
| Table retrieval and reliability | [R11] TAG, [R12] TrustSQL |
| Candidate selection | [R13] self-consistency, [R19] CHASE-SQL |
| Database safety | [R14] prompt-to-SQL injection research |
| Model adaptation and language tools | [R15] QLoRA, [R16] Roman Urdu ↔ Urdu transliteration, [R17] BGE-M3 |
| User feedback | [R20] NL-EDIT on correcting an individual semantic parse |

## What is still open

- **Explicitly deferred.** Set numeric success targets after a pilot. The subsequent full proposal is expected to cover costs, funding, Lean Canvas, detailed deployment and work plan. [§§7.5–8, p. 7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=7)
- **Choices to be evaluated.** The extractor, embedding model and number of SQL candidates are comparison variables. The approval request supplies candidates and an evaluation plan. [§4.2, p. 3](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=3) · [§7.3, p. 6](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)
- **Implementation details left unspecified.** Examples include exact link thresholds, tie handling when candidate results lack a majority, how to score a disclosed partial answer, and how to judge the direct textual output of R1 against gold SQL results. Future implementation or benchmark decisions can define these details and cite their rationale. [Table 5, p. 4](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=4) · [§§7.3–7.4, pp. 6–7](../docs/proposals/Qwiklog_Initial_Proposal.pdf#page=6)
